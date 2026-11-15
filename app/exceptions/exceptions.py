from app.models.models import Scene


class DocumentNotFoundError(Exception):
    pass


class SceneBusyError(Exception):
    """Сцена в недопустимом для новой реплики статусе (не терминальном).

    Несёт актуальное состояние сцены: контроллер собирает из него ответ 409
    тем же набором полей, что и успех — бот различает их только по коду.
    """

    def __init__(self, scene: Scene):
        self.scene = scene
        super().__init__(
            f"Сцена {scene.id} в статусе {scene.status}: новую реплику не принять")
