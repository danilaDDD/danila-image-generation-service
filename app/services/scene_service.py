from uuid import UUID

from fastapi import Depends

from app.db.session_manager import AsyncSessionManager, get_async_session_manager
from app.exceptions import DocumentNotFoundError, SceneBusyError
from app.models.models import TERMINAL_STATUSES, Scene, SceneImage, SceneStatus
from app.repositories.async_repository import AsyncSceneRepository
from app.schemas.requests import AddSceneImageRequest, CreateSceneRequest
from app.schemas.responses import SceneDetailResponse, SceneResponse


class SceneService:
    def __init__(self, async_session_manager: AsyncSessionManager, process_scene_task):
        self.async_session_manager = async_session_manager
        self.process_scene_task = process_scene_task

    async def create_scene(self, request: CreateSceneRequest, base_url: str = "") -> SceneResponse:
        scene = Scene(
            user_id = request.user_id,
            images = [SceneImage(user_text = request.text)],
        )

        async with self.async_session_manager.start() as session_manager:
            saved_scene = await session_manager.scenes.save(scene)

        self.process_scene_task.delay(str(saved_scene.id))

        return SceneResponse.from_scene(saved_scene, base_url = base_url)

    async def add_scene_image(
            self, scene_uuid: UUID, request: AddSceneImageRequest,
            base_url: str = "") -> SceneResponse:
        async with self.async_session_manager.start() as session_manager:
            scenes = session_manager.scenes
            scene = await self._get_scene_or_raise(scenes, scene_uuid)

            if not scene.status.is_terminal:
                raise SceneBusyError(scene)

            # ТЗ, 6.2: error чистится при новой реплике, в images кладётся элемент
            # с одним user_text, статус → PENDING. image_url намеренно не трогаем:
            # клиент показывает предыдущую картинку, пока не готова новая.
            scene.images.append(SceneImage(user_text = request.text))
            scene.error = ""
            scene.status = SceneStatus.PENDING

            # Условный апдейт закрывает гонку двух параллельных запросов:
            # прошёл — реплика принята, не прошёл — состояние ушло из-под ног.
            if not await scenes.save_if_status(scene, expected = TERMINAL_STATUSES):
                scene = await scenes.get_by_id(scene_uuid)
                if scene is None:
                    raise DocumentNotFoundError(f"Сцена {scene_uuid} не найдена")
                raise SceneBusyError(scene)

        self.process_scene_task.delay(str(scene.id))

        return SceneResponse.from_scene(scene, base_url = base_url)

    async def get_scene(self, scene_uuid: UUID, base_url: str = "") -> SceneDetailResponse:
        async with self.async_session_manager.start() as session_manager:
            scene = await self._get_scene_or_raise(session_manager.scenes, scene_uuid)

        return SceneDetailResponse.from_scene(scene, base_url = base_url)

    @staticmethod
    async def _get_scene_or_raise(scenes: AsyncSceneRepository, scene_uuid: UUID) -> Scene:
        scene = await scenes.get_by_id(scene_uuid)
        if scene is None:
            raise DocumentNotFoundError(f"Сцена {scene_uuid} не найдена")

        return scene


def get_scene_service(
        async_session_manager: AsyncSessionManager = Depends(
            get_async_session_manager, use_cache = True)) -> SceneService:
    # Импорт внутри фабрики: модуль задач тянет за собой Celery-приложение,
    # а API нужен только объект задачи для delay().
    from app.tasks.scene_tasks import process_scene

    return SceneService(async_session_manager, process_scene)
