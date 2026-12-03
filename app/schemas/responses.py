from datetime import datetime
from typing import Self
from uuid import UUID

from pydantic import AnyHttpUrl, BaseModel

from app.models.models import Scene, SceneState, SceneStatus


class SceneResponse(BaseModel):
    """Ответ создания сцены, добавления реплики и 409.

    Поля uuid, status, image_url, error обязательны во всех ответах (ТЗ, 6):
    бот по ним решает, что показать пользователю, не разбирая разные форматы.
    """

    uuid: UUID
    status: SceneStatus
    # AnyHttpUrl даёт в OpenAPI format: uri — Swagger UI рисует значение
    # кликабельной ссылкой. В БД url хранится относительным, абсолютный
    # собирается здесь из base_url запроса.
    image_url: AnyHttpUrl | None
    error: str

    @classmethod
    def from_scene(cls, scene: Scene, base_url: str = "", **overrides) -> Self:
        # overrides нужны для 409: статус и image_url берутся из сцены, а error —
        # сообщение о конфликте, которого в документе нет.
        image_url = scene.image_url
        if image_url and base_url:
            image_url = f"{base_url.rstrip('/')}/{image_url.lstrip('/')}"

        fields = {
            "uuid": scene.id,
            "status": scene.status,
            "image_url": image_url,
            "error": scene.error,
        }

        return cls(**(fields | overrides))


class SceneDetailResponse(SceneResponse):
    """Ответ чтения сцены, который бот опрашивает до терминального статуса."""

    # Отрендеренный промпт последней генерации — «что бот понял».
    comment: str
    # Текущие параметры сцены, чтобы бот мог их показать.
    scene_state: SceneState
    # По нему бот замечает зависшую задачу.
    updated_at: datetime | None

    @classmethod
    def from_scene(cls, scene: Scene, **overrides) -> Self:
        fields = {
            "comment": scene.comment,
            "scene_state": scene.scene_state,
            "updated_at": scene.updated_at,
        }

        return super().from_scene(scene, **(fields | overrides))
