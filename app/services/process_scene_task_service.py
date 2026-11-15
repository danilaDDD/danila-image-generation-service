import binascii
import logging
import uuid
from dataclasses import asdict

import httpx
import ollama
from gigachat.exceptions import AuthenticationError, GigaChatException, RateLimitError
from langchain_core.exceptions import OutputParserException
from PIL import UnidentifiedImageError
from pydantic import ValidationError

from app.db.session_manager import SyncSessionManager
from app.models.models import Scene, SceneState, SceneStatus
from app.ai.image import ImageRejectedError
from app.repositories.sync_repository import SyncSceneRepository
from app.services.image_service import GeneratedImage, ImageService
from app.services.llm_service import LLMSceneModifyService
from app.services.prompt_renderer import render_prompt

logger = logging.getLogger(__name__)

# Статусы, в которых сцена принадлежит воркеру. Из любого из них можно уйти в FAILED:
# в момент исключения неизвестно, успел ли сохраниться переход на GENERATING_IMAGE.
WORKING_STATUSES = (SceneStatus.GENERATING_SCENE, SceneStatus.GENERATING_IMAGE)

# Ошибки, которые ожидаемы при работе с внешними сервисами и не означают баг в коде.
# ConnectionError — так клиент Ollama сообщает, что сервер не запущен;
# httpx.HTTPError — сетевые сбои и таймауты обоих SDK, они оба на httpx.
TRANSPORT_ERRORS = (GigaChatException, ollama.ResponseError, ConnectionError, httpx.HTTPError)

# LLM ответила, но не тем: не вызвала инструмент, вернула невалидный JSON
# или значения, не проходящие схему SceneState.
LLM_OUTPUT_ERRORS = (OutputParserException, ValidationError)

# Генератор вернул не картинку (Image.open / битый base64)
# или не удалось записать файл (OSError: нет места, нет прав на STORAGE_DIR).
IMAGE_OUTPUT_ERRORS = (UnidentifiedImageError, binascii.Error, OSError)

# Текст в error видит пользователь в Telegram: без стектрейсов и внутренних деталей,
# подробности уходят в лог.
GENERIC_ERROR = "Внутренняя ошибка при генерации, попробуйте ещё раз"


class SceneProcessingError(Exception):
    """Ожидаемый сбой шага: сообщение уже готово для пользователя, сцена → FAILED."""


class ProcessSceneTaskService:
    def __init__(self, sync_session_manager: SyncSessionManager,
                 llm_scene_service: LLMSceneModifyService,
                 image_generation_service: ImageService):
        self.sync_session_manager = sync_session_manager
        self.llm_scene_service = llm_scene_service
        self.image_generation_service = image_generation_service

    def process_scene(self, scene_uuid: str) -> None:
        scene_id = uuid.UUID(scene_uuid)

        with self.sync_session_manager.start() as session:
            scenes = session.scenes
            scene = scenes.get_by_id(scene_id)

            if scene is None:
                # Сцену удалили, пока задача стояла в очереди — это не ошибка.
                logger.warning("Сцена %s не найдена", scene_id)
                return

            # Задача берёт только сцену в PENDING. Любой другой статус — повторная
            # доставка той же задачи или опоздавший дубль: работу уже делают или сделали.
            scene.status = SceneStatus.GENERATING_SCENE
            if not scenes.save_if_status(scene, expected = [SceneStatus.PENDING]):
                logger.info("Сцена %s уже не в PENDING, задача пропущена", scene_id)
                return

            try:
                self._run(scene, scenes)
            except ImageRejectedError as exc:
                # Отказ модерации — нормальный исход, а не сбой: в лог как info.
                logger.info("Генератор отклонил сцену %s: %s", scene_id, exc)
                self._finish(scenes, scene, SceneStatus.REJECTED,
                             str(exc) or "Запрос отклонён модерацией")
            except SceneProcessingError as exc:
                logger.warning("Сцена %s: %s", scene_id, exc, exc_info = exc.__cause__)
                self._finish(scenes, scene, SceneStatus.FAILED, str(exc))
            except Exception:
                # Неожиданная ошибка — скорее всего баг. Сцену всё равно закрываем,
                # иначе она навсегда зависнет в GENERATING_* и новую реплику не принять.
                # Исключение пробрасываем, чтобы Celery записал трейсбек в logs/celery.log.
                logger.exception("Сцена %s: неожиданная ошибка", scene_id)
                self._finish(scenes, scene, SceneStatus.FAILED, GENERIC_ERROR)
                raise

    def _run(self, scene: Scene, scenes: SyncSceneRepository) -> None:
        image = scene.images[-1]

        new_state = self._modify_scene_state(scene, image.user_text)
        prompt, negative = render_prompt(new_state)
        if not prompt:
            raise SceneProcessingError("Не удалось понять, что нарисовать — опишите сцену подробнее")

        # Одним апдейтом с переходом статуса: отдельный save() до смены статуса
        # открыл бы окно, в котором состояние уже новое, а статус ещё старый.
        scene.scene_state = new_state
        scene.comment = prompt
        scene.images[-1] = image = image.model_copy(update = {
            "prompt": prompt, "negative": negative, "seed": scene.seed,
        })
        scene.status = SceneStatus.GENERATING_IMAGE
        if not scenes.save_if_status(scene, expected = [SceneStatus.GENERATING_SCENE]):
            return

        generated = self._generate_image(prompt, negative, scene.seed)

        # Файл уже на диске — теперь запись в БД (ТЗ, 9: сначала файл, потом документ).
        # Если переход не прошёл, файл остаётся сиротой: это дешевле, чем документ,
        # указывающий в пустоту.
        scene.images[-1] = image.model_copy(update = asdict(generated))
        scene.image_url = generated.url
        scene.status = SceneStatus.DONE
        scenes.save_if_status(scene, expected = [SceneStatus.GENERATING_IMAGE])

    def _modify_scene_state(self, scene: Scene, user_text: str) -> SceneState:
        try:
            new_state = self.llm_scene_service.modify(
                user_prompt = user_text,
                scene_state = scene.scene_state,
            )
        except (AuthenticationError, ollama.ResponseError) as exc:
            # Неверный ключ GigaChat или не скачанная модель Ollama — ошибка конфигурации,
            # пользователь тут ничего не исправит, но знать, что дело не в нём, должен.
            raise SceneProcessingError("Сервис описания сцены временно недоступен") from exc
        except RateLimitError as exc:
            raise SceneProcessingError("Слишком много запросов, попробуйте через минуту") from exc
        except TRANSPORT_ERRORS as exc:
            raise SceneProcessingError("Сервис описания сцены не ответил, попробуйте ещё раз") from exc
        except LLM_OUTPUT_ERRORS as exc:
            raise SceneProcessingError("Не удалось разобрать описание сцены, переформулируйте") from exc

        # PydanticToolsParser возвращает None, если модель ответила текстом
        # и не вызвала инструмент структурного вывода.
        if new_state is None:
            raise SceneProcessingError("Не удалось разобрать описание сцены, переформулируйте")

        return new_state

    def _generate_image(self, prompt: str, negative: str, seed: int) -> GeneratedImage:
        try:
            return self.image_generation_service.generate(prompt, negative, seed)
        except ImageRejectedError:
            raise
        except AuthenticationError as exc:
            raise SceneProcessingError("Сервис генерации изображений временно недоступен") from exc
        except RateLimitError as exc:
            raise SceneProcessingError("Слишком много запросов, попробуйте через минуту") from exc
        except TRANSPORT_ERRORS as exc:
            raise SceneProcessingError("Сервис генерации изображений не ответил, попробуйте ещё раз") from exc
        except IMAGE_OUTPUT_ERRORS as exc:
            raise SceneProcessingError("Не удалось сохранить изображение, попробуйте ещё раз") from exc

    def _finish(self, scenes: SyncSceneRepository, scene: Scene,
                status: SceneStatus, error: str) -> None:
        scene.status = status
        scene.error = error
        # Ошибки БД здесь не ловим: если Mongo недоступна, записать FAILED всё равно
        # не выйдет, и честнее отдать исключение Celery, чем проглотить его.
        scenes.save_if_status(scene, expected = WORKING_STATUSES)
