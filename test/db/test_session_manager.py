import pytest

from app.db.session_manager import AsyncSessionManager, SyncSessionManager
from app.models.models import Scene, SceneImage, SceneState
from app.repositories.async_repository import AsyncSceneRepository
from app.repositories.sync_repository import SyncSceneRepository

pytestmark = pytest.mark.db


def make_scene() -> Scene:
    return Scene(
        user_id = 123456789,
        scene_state = SceneState(subject = "a red fox", details = ["fog"]),
        images = [SceneImage(user_text = "лиса в тумане")],
    )


class TestAsyncSessionManager:
    @pytest.fixture(scope="function", autouse=True)
    def setup(self, test_database_factory, async_scene_repository: AsyncSceneRepository) -> None:
        self.session_manager = AsyncSessionManager(test_database_factory)
        self.repository = async_scene_repository

    async def test_save(self):
        scene = make_scene()

        async with self.session_manager.start() as session:
            saved = await session.scenes.save(scene)

        # Проверяем мимо менеджера: сцена действительно легла в базу.
        assert await self.repository.get_by_id(scene.id) == saved

    async def test_get_saved_by_repository(self):
        scene = make_scene()
        saved = await self.repository.save(scene)

        async with self.session_manager.start() as session:
            found = await session.scenes.get_by_id(scene.id)

        assert found == saved


class TestSyncSessionManager:
    @pytest.fixture(scope="function", autouse=True)
    def setup(self, test_sync_database_factory, sync_scene_repository: SyncSceneRepository) -> None:
        self.session_manager = SyncSessionManager(test_sync_database_factory)
        self.repository = sync_scene_repository

    def test_save(self):
        scene = make_scene()

        with self.session_manager.start() as session:
            saved = session.scenes.save(scene)

        assert self.repository.get_by_id(scene.id) == saved

    def test_get_saved_by_repository(self):
        scene = make_scene()
        saved = self.repository.save(scene)

        with self.session_manager.start() as session:
            found = session.scenes.get_by_id(scene.id)

        assert found == saved
