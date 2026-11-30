# Ручной прогон REST-флоу (2026-11-27)

Стек в Docker (`docker compose up -d app worker`): app, worker, Mongo 7, Redis 7, Ollama 0.12.6.
Провайдеры: `LLM_PROVIDER=ollama` (`qwen2.5:3b`), `IMAGE_PROVIDER=stub`.
FLUX не прогонялся: на машине нет NVIDIA GPU (только Intel UHD) и 7.5 ГБ RAM — требуется ~12 ГБ VRAM.

## Сценарий

Сцена `1423140e-46f7-4103-a713-44cde012f66b`, `user_id=1`.

1. `POST /scenes/` — «Кот в скафандре летит над Марсом, стиль фантастической живописи» → 201, `PENDING`.
2. Опрос `GET /scenes/{uuid}/` → `GENERATING_SCENE` → через ~16 мин (LLM на CPU) → `DONE`.
   Состояние после первой генерации — `scene_after_first.json`, картинка — `image_1_first.jpg`.
3. `POST /scenes/{uuid}/images` — «Сделай фон темнее и добавь больше звёзд» → 202, `image_url`
   остался от последней успешной картинки (как в ТЗ).
4. Повторный POST во время генерации → 409, тело `SceneResponse` со статусом `GENERATING_SCENE`
   и `error` = «Предыдущая генерация ещё выполняется».
5. До `DONE` дошла за ~3.5 мин (модель уже в памяти). Финальное состояние — `scene_final.json`,
   картинка — `image_2_after_reply.jpg`.

Все проверки прошли: статусный автомат, 201/202/409, запись файла, `image_url` — проекция
последнего успешного элемента `images[]`.

## Найденные проблемы

1. **LLM кладёт усиления в `negative`.** На реплику «Сделай фон темнее и добавь больше звёзд»
   qwen2.5:3b записала «тёмный фон» и «большое количество звёзд» в `negative` вместо
   `lighting`/`details` (см. `scene_final.json`). Отрендеренный промпт не изменился
   (`comment` совпадает с первым), поэтому вторая картинка байт-в-байт равна первой
   (md5 `821d42fb16ae7ba88781bcb947e23166`): промпт тот же, а `seed` — константа сцены
   (`scene.seed`, app/services/process_scene_task_service.py:107). Кандидаты на исправление:
   усилить системный промпт (`app/ai/prompts.py`), модель крупнее, защита полей по ТЗ 7.2
   (последняя эту ошибку не ловит).
2. **Оба Dockerfile были нерабочие** (исправлено в этой сессии, не закоммичено на момент
   прогона): venv собирался в `/app/.venv` и копировался в `/opt/venv`, но shebang в
   `bin/*` зашивает абсолютный путь → `exec /opt/venv/bin/uvicorn: no such file or directory`.
   Фикс: `ENV UV_PROJECT_ENVIRONMENT=/opt/venv` в builder-стадии.

## Изменения окружения (conf/.env.dev, gitignored)

- `IMAGE_PROVIDER=flux` → `stub` (вернуть `flux` на GPU-машине);
- хосты переведены на compose-сеть: `MONGO_HOST=app_db`, `CELERY_BROKER_URL=redis://redis:6379/0`,
  `CELERY_RESULT_URL=redis://redis:6379/1`;
- `MONGO_USER`/`MONGO_PASSWORD` очищены — контейнерная Mongo без аутентификации,
  с кредами pymongo получал `Authentication failed` (500 на `POST /scenes/`).

## Команды для повторения

```bash
docker compose up -d app worker
docker compose exec ollama ollama pull qwen2.5:3b   # один раз

curl -s -X POST http://127.0.0.1:8002/scenes/ \
  -H 'Content-Type: application/json' \
  -d '{"user_id": 1, "text": "Кот в скафандре летит над Марсом"}'
curl -s http://127.0.0.1:8002/scenes/<uuid>/        # опрашивать до DONE/FAILED/REJECTED
curl -s -X POST http://127.0.0.1:8002/scenes/<uuid>/images \
  -H 'Content-Type: application/json' -d '{"text": "Сделай фон темнее"}'
```

## Файлы

- `image_1_first.jpg` — заглушка после первой реплики (промпт напечатан на картинке);
- `image_2_after_reply.jpg` — после второй реплики (идентична первой, см. проблему 1);
- `scene_after_first.json` — ответ `GET /scenes/{uuid}/` после первой генерации;
- `scene_final.json` — состояние сцены после второй реплики;
- `worker.log`, `app.log` — логи контейнеров за сессию.
