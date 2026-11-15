from typing import Collection

from app.models.models import Scene, SceneStatus
from app.repositories.base import BaseSyncRepository, build_timestamped_update


class SyncSceneRepository(BaseSyncRepository[Scene]):
    collection_name: str = "scenes"
    model: type[Scene] = Scene

    def save_if_status(self, scene: Scene, expected: Collection[SceneStatus]) -> bool:
        """Сохраняет сцену, только если в БД она всё ещё в одном из ожидаемых статусов.

        Это и есть условный переход из ТЗ (7.1): новый статус уже выставлен на модели,
        а фильтр проверяет старый. False — состояние ушло из-под ног (сцену сдвинула
        повторная доставка задачи или её удалили), и вызывающий должен тихо выйти.

        Документ пишется целиком и через ту же модель, что и в save(): сырые
        словари в репозиторий не передаются. Перезаписать images[] при этом не
        страшно — API добавляет реплики только в терминальном статусе, а сюда
        приходят лишь рабочие.
        """
        document = scene.to_document()
        document_id = document.pop("_id")

        result = self.collection.update_one(
            {"_id": document_id, "status": {"$in": [str(status) for status in expected]}},
            build_timestamped_update(document),
        )

        return result.matched_count == 1
