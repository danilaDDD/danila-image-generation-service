from app.models.models import Scene
from app.repositories.base import BaseAsyncRepository


class AsyncSceneRepository(BaseAsyncRepository[Scene]):
    collection_name: str = "scenes"
    model: type[Scene] = Scene

