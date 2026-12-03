from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import JSONResponse

from app.exceptions import DocumentNotFoundError, SceneBusyError
from app.schemas.requests import AddSceneImageRequest, CreateSceneRequest
from app.schemas.responses import SceneDetailResponse, SceneResponse
from app.services.scene_service import SceneService, get_scene_service

router = APIRouter(prefix = "/scenes", tags = ["scenes"])

# Текст в error видит пользователь в Telegram — без внутренних деталей (ТЗ, 7.3).
CONFLICT_ERROR_MESSAGE = "Предыдущая генерация ещё выполняется"


@router.post(
    "/",
    status_code = status.HTTP_201_CREATED,
    response_model = SceneResponse,
)
async def create_scene(
        request: CreateSceneRequest,
        http_request: Request,
        scene_service: SceneService = Depends(get_scene_service)) -> SceneResponse:
    """Создаёт сцену с первой репликой и ставит её генерацию в очередь."""
    return await scene_service.create_scene(request, base_url = str(http_request.base_url))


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
async def add_scene_image(
        scene_uuid: UUID,
        request: AddSceneImageRequest,
        http_request: Request,
        scene_service: SceneService = Depends(get_scene_service)) -> SceneResponse | JSONResponse:
    """Добавляет реплику к сцене в терминальном статусе и ставит генерацию в очередь."""
    base_url = str(http_request.base_url)
    try:
        return await scene_service.add_scene_image(scene_uuid, request, base_url = base_url)
    except DocumentNotFoundError:
        raise HTTPException(status_code = status.HTTP_404_NOT_FOUND,
                            detail = "Сцена не найдена") from None
    except SceneBusyError as exc:
        return JSONResponse(
            status_code = status.HTTP_409_CONFLICT,
            content = SceneResponse.from_scene(
                exc.scene, base_url = base_url,
                error = CONFLICT_ERROR_MESSAGE).model_dump(mode = "json"),
        )


@router.get(
    "/{scene_uuid}/",
    response_model = SceneDetailResponse,
    responses = {status.HTTP_404_NOT_FOUND: {"description": "Сцена не найдена"}},
)
async def get_scene(
        scene_uuid: UUID,
        http_request: Request,
        scene_service: SceneService = Depends(get_scene_service)) -> SceneDetailResponse:
    """Возвращает текущее состояние сцены; бот опрашивает его до терминального статуса."""
    try:
        return await scene_service.get_scene(scene_uuid, base_url = str(http_request.base_url))
    except DocumentNotFoundError:
        raise HTTPException(status_code = status.HTTP_404_NOT_FOUND,
                            detail = "Сцена не найдена") from None
