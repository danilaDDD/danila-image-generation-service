import pytest

from app.models.models import Scene, SceneImage, SceneState, SceneStatus
from app.repositories.async_repository import AsyncSceneRepository
from app.repositories.sync_repository import SyncSceneRepository

pytestmark = pytest.mark.db


def make_scene() -> Scene:
    return Scene(
        user_id = 123456789,
        scene_state = SceneState(subject = "a red fox", details = ["fog"]),
        images = [SceneImage(user_text = "лиса в тумане")],
    )


class TestAsyncSceneRepository:
    @pytest.fixture(scope="function", autouse=True)
    def setup(self, async_scene_repository: AsyncSceneRepository) -> None:
        self.repository = async_scene_repository

    async def test_save(self):
        scene = make_scene()

        saved = await self.repository.save(scene)

        assert saved.id == scene.id
        assert saved.user_id == scene.user_id
        assert saved.status is SceneStatus.PENDING
        assert saved.seed == scene.seed
        assert saved.scene_state == scene.scene_state
        assert saved.images[0].user_text == "лиса в тумане"
        # Временные метки проставляет сервер Mongo при сохранении.
        assert saved.created_at is not None
        assert saved.updated_at is not None

    async def test_save_get_delete(self):
        scene = make_scene()

        saved = await self.repository.save(scene)

        found = await self.repository.get_by_id(scene.id)
        assert found == saved

        assert await self.repository.delete_by_id(scene.id) is True
        assert await self.repository.get_by_id(scene.id) is None


class TestSyncSceneRepository:
    @pytest.fixture(scope="function", autouse=True)
    def setup(self, sync_scene_repository: SyncSceneRepository) -> None:
        self.repository = sync_scene_repository

    def test_save(self):
        scene = make_scene()

        saved = self.repository.save(scene)

        assert saved.id == scene.id
        assert saved.user_id == scene.user_id
        assert saved.status is SceneStatus.PENDING
        assert saved.seed == scene.seed
        assert saved.scene_state == scene.scene_state
        assert saved.images[0].user_text == "лиса в тумане"
        assert saved.created_at is not None
        assert saved.updated_at is not None

    def test_save_get_delete(self):
        scene = make_scene()

        saved = self.repository.save(scene)

        found = self.repository.get_by_id(scene.id)
        assert found == saved

        assert self.repository.delete_by_id(scene.id) is True
        assert self.repository.get_by_id(scene.id) is None
