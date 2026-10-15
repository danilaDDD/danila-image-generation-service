import random
from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field

from app.models.base import AuditedDocument
from app.utils.datetime_utils import utcnow

# Верхняя граница seed: 32-битное знаковое целое. Генераторы картинок принимают
# seed разной разрядности, и знаковый int32 — общий знаменатель, который не
# переполнится ни у одного из них.
MAX_SEED = 2**31 - 1


class SceneStatus(StrEnum):
    PENDING = "PENDING"
    GENERATING_SCENE = "GENERATING_SCENE"
    GENERATING_IMAGE = "GENERATING_IMAGE"
    DONE = "DONE"
    FAILED = "FAILED"
    REJECTED = "REJECTED"

    @property
    def is_terminal(self) -> bool:
        # Новую реплику принимаем в любом терминальном статусе, а не только в DONE:
        # иначе после FAILED/REJECTED сцена становится мёртвой (вариант (а) из ТЗ, 6.2).
        return self in TERMINAL_STATUSES


TERMINAL_STATUSES = frozenset({SceneStatus.DONE, SceneStatus.FAILED, SceneStatus.REJECTED})


class SceneState(BaseModel):
    """Структурное описание сцены, которое LLM переписывает целиком на каждой реплике.

    Схема намеренно плоская: только str и list[str], пустая строка вместо None,
    без Optional/Union и вложенных моделей. GigaChat не переваривает
    anyOf/oneOf/allOf в JSON-схеме structured output, а любой Optional
    превращается именно в anyOf.
    """

    subject: str = ""
    setting: str = ""
    style: str = ""
    lighting: str = ""
    palette: str = ""
    composition: str = ""
    details: list[str] = []
    negative: list[str] = []


class SceneImage(BaseModel):
    """Одна итерация диалога: реплика пользователя и то, что из неё получилось.

    Элемент кладётся в images[] сразу при запросе с одним только user_text,
    остальные поля дописывает воркер. Поэтому всё, кроме user_text, имеет
    значения по умолчанию: история реплик сохраняется даже при неудачной генерации.

    Сюда, в отличие от SceneState, LLM не смотрит, так что Optional допустим.
    """

    user_text: str
    prompt: str = ""
    negative: str = ""
    seed: int | None = None

    # url — для клиента, storage_path — относительный путь от базовой директории
    # хранилища из env. Абсолютный путь в БД не пишем: переезд на другой сервер
    # превратился бы в массовый update_many.
    url: str | None = None
    storage_path: str | None = None

    # Только file_id: file_path из Telegram живёт около часа, file_id — бессрочный.
    telegram_file_id: str | None = None

    sha256: str | None = None
    width: int | None = None
    height: int | None = None
    size_bytes: int | None = None

    at: datetime = Field(default_factory = utcnow)


class Scene(AuditedDocument):
    """Сцена = один диалог = один документ коллекции scenes."""

    user_id: int
    status: SceneStatus = SceneStatus.PENDING

    # Фиксируется при создании и не меняется: img2img у Kandinsky нет, и визуальную
    # преемственность между шагами даёт только общий seed при полном перерендере промпта.
    seed: int = Field(default_factory = lambda: random.randint(0, MAX_SEED))

    scene_state: SceneState = Field(default_factory = SceneState)
    images: list[SceneImage] = []

    # Проекция последнего успешного элемента images, чтобы клиент не разбирал массив.
    # Источник правды — сам массив.
    image_url: str | None = None

    # Только отрендеренный промпт последней генерации: для отладки и чтобы показать
    # пользователю, «что бот понял». Другого назначения у поля нет.
    comment: str = ""

    # Обнуляется при каждой новой реплике, иначе старая ошибка висела бы рядом
    # с успешной картинкой.
    error: str = ""
