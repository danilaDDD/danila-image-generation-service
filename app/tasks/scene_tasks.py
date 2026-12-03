from app.celery import celery_app
from app.models.models import SceneStatus
from app.tasks.common import BaseTask


# Одна задача и на создание сцены, и на последующие реплики
@celery_app.task(base = BaseTask, bind = True)
def process_scene(self: BaseTask, scene_uuid: str) -> None:
    self.process_scene_service.process_scene(scene_uuid)






