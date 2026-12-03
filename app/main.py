from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.controllers.scenes import router as scenes_router
from app.lifespan import lifespan
from app.logging import initialize_logger
from app.middlewares.logging_middleware import LoggingMiddleware
from settings.settings import load_settings


# Приложение владеет клиентом Mongo целиком: создаёт на старте, кладёт
# в app.state и закрывает на остановке. Клиент один на процесс, пул соединений
# внутри него драйвер держит сам.


app = FastAPI(
    title = "Image Generation Service",
    lifespan = lifespan,
)

app.add_middleware(LoggingMiddleware)

initialize_logger(app)

app.include_router(scenes_router)

# В dev и тестах статику раздаёт само приложение, чтобы image_url из ответа
# открывался без nginx (кликабельная ссылка в Swagger). На проде файлы раздаёт
# nginx мимо приложения (ТЗ, 8), поэтому там mount не поднимается.
settings = load_settings()
if settings.ENV != "prod":
    app.mount(settings.FILES_URL_PREFIX,
              StaticFiles(directory = settings.STORAGE_DIR), name = "media")


# Главная страница сервису не нужна — отправляем на Swagger UI.
# В схему OpenAPI не включаем: это не часть API.
@app.get("/", include_in_schema = False)
async def root() -> RedirectResponse:
    return RedirectResponse(url = app.docs_url)
