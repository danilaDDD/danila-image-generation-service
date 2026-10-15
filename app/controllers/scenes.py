from uuid import UUID

from fastapi import APIRouter, HTTPException, status

from app.schemas.requests import AddSceneImageRequest, CreateSceneRequest
from app.schemas.responses import SceneDetailResponse, SceneResponse

router = APIRouter(prefix = "/scenes", tags = ["scenes"])


# Пока заглушки: сервиса сцен ещё нет. Сигнатуры, коды ответов и модели уже
# окончательные, чтобы OpenAPI-схема и бот могли опираться на них заранее.
def not_implemented() -> HTTPException:
    return HTTPException(status_code = status.HTTP_501_NOT_IMPLEMENTED,
                         detail = "Эндпоинт ещё не реализован")


@router.post(
    "/",
    status_code = status.HTTP_201_CREATED,
    response_model = SceneResponse,
)
async def create_scene(request: CreateSceneRequest) -> SceneResponse:
    """Создаёт сцену с первой репликой и ставит её генерацию в очередь."""
    raise not_implemented()


@router.post(
    "/{scene_uuid}/images",
    status_code = status.HTTP_202_ACCEPTED,
    response_model = SceneResponse,
    responses = {
        status.HTTP_404_NOT_FOUND: {"description": "Сцена не найдена"},
        # Тело 409 — тот же SceneResponse с текущим статусом сцены, а не detail:
        # бот обрабатывает все ответы по одному набору полей.
        status.HTTP_409_CONFLICT: {
            "model": SceneResponse,
            "description": "Предыдущая генерация ещё выполняется",
        },
    },
)
async def add_scene_image(scene_uuid: UUID, request: AddSceneImageRequest) -> SceneResponse:
    """Добавляет реплику к сцене в терминальном статусе и ставит генерацию в очередь."""
    raise not_implemented()


@router.get(
    "/{scene_uuid}/",
    response_model = SceneDetailResponse,
    responses = {status.HTTP_404_NOT_FOUND: {"description": "Сцена не найдена"}},
)
async def get_scene(scene_uuid: UUID) -> SceneDetailResponse:
    """Возвращает текущее состояние сцены; бот опрашивает его до терминального статуса."""
    raise not_implemented()
