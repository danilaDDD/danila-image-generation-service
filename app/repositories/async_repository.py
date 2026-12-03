from typing import Collection

from app.models.models import Scene, SceneStatus
from app.repositories.base import BaseAsyncRepository, build_timestamped_update


class AsyncSceneRepository(BaseAsyncRepository[Scene]):
    collection_name: str = "scenes"
    model: type[Scene] = Scene

    async def save_if_status(self, scene: Scene, expected: Collection[SceneStatus]) -> bool:
        """Сохраняет сцену, только если в БД она всё ещё в одном из ожидаемых статусов.

        Это и есть условный переход из ТЗ (7.1): новый статус уже выставлен на модели,
        а фильтр проверяет старый. False — состояние ушло из-под ног (параллельный
        запрос успел раньше), и вызывающий должен ответить конфликтом, а не затирать
        чужую работу.

        Документ пишется целиком и через ту же модель, что и в save(): сырые
        словари в репозиторий не передаются. Перезаписать images[] при этом не
        страшно — API добавляет реплики только в терминальном статусе, а воркер
        этим путём не ходит.
        """
        document = scene.to_document()
        document_id = document.pop("_id")

        result = await self.collection.update_one(
            {"_id": document_id, "status": {"$in": [str(status) for status in expected]}},
            build_timestamped_update(document),
        )

        return result.matched_count == 1
