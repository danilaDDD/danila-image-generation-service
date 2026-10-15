from app.models.models import Scene
from app.repositories.base import BaseSyncRepository


class SyncSceneRepository(BaseSyncRepository[Scene]):
    collection_name: str = "scenes"
    model: type[Scene] = Scene


