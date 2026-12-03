# Image Generation Service

HTTP API диалоговой генерации изображений для Telegram-бота (бот — отдельный сервис). Пользователь отправляет текстовую реплику → получает картинку → следующей репликой уточняет её («сделай теплее», «добавь туман»), и так далее в пределах одной сцены.

Пет-проект для портфолио: работа с LLM и LangChain, асинхронный Python-бэкенд, очередь задач. Спецификация — в [docs/TZ.md](docs/TZ.md).

## Как это работает

История диалога не склеивается в растущий промпт. Вместо этого у каждой сцены есть структурированное состояние `SceneState` (объект, стиль, свет, палитра, детали…), а LLM работает как reducer: `(состояние, реплика пользователя) → новое состояние`. Контекст диалога фиксированного размера независимо от его длины.

Пайплайн одной итерации:

1. `POST /scenes/` — API сохраняет сцену в MongoDB и ставит в Celery задачу `process_scene`.
2. Воркер вызывает LLM (GigaChat на проде / Ollama локально), которая переписывает `SceneState` целиком по реплике.
3. Из состояния чистая функция `render_prompt(state)` — без LLM — собирает промпт и негатив.
4. Генератор (GigaChat text2image / локальный FLUX / stub) рисует картинку; файл пишется на диск, метаданные — в БД.
5. Сцена переходит в терминальный статус (`DONE` / `FAILED` / `REJECTED`), клиент опрашивает `GET /scenes/{uuid}/` до него.

Уточняющая реплика — тот же цикл: `POST /scenes/{uuid}/images` запускает задачу повторно, состояние эволюционирует, картинка перегенерируется.

## Стек

Python 3.12 · FastAPI · MongoDB (async pymongo) · Celery + Redis · LangChain (GigaChat / Ollama) · GigaChat text2image / FLUX · Docker Compose.

## Запуск

```bash
uv sync --python /usr/bin/python3.12      # окружение из uv.lock
docker compose up -d                      # API на 127.0.0.1:8002, worker, mongo, redis, ollama
docker compose exec ollama ollama pull qwen2.5:3b   # скачать LLM один раз
```

Swagger UI — на `http://127.0.0.1:8002/`. Тесты: `pytest` (нужен `conf/.env.test`, шаблон — `conf/.env.test.example`).
