# uv закреплён тем же бинарником, что и на хосте: lock-файл от локального uv
# гарантированно разрешится образом сборки.
FROM ghcr.io/astral-sh/uv:0.13.7 AS uv

FROM python:3.12-slim AS builder

COPY --from=uv /uv /uvx /usr/local/bin/

WORKDIR /app

# Зависимости копируются отдельным слоем: lock не менялся — слой берётся из кэша,
# даже когда исходники ниже поменялись.
COPY pyproject.toml uv.lock ./
# venv сразу в /opt/venv: shebang в bin/* зашивает абсолютный путь,
# и перенос /app/.venv в финальный образ ломал бы все entrypoint'ы.
ENV UV_PROJECT_ENVIRONMENT=/opt/venv
# --no-dev: pytest и coverage нужны только в тестовом образе.
RUN uv sync --frozen --no-dev

FROM python:3.12-slim AS final

# Шрифт с кириллицей для заглушки генератора картинок (IMAGE_PROVIDER=stub)
RUN apt-get update && \
    apt-get install -y --no-install-recommends fonts-dejavu-core && \
    rm -rf /var/lib/apt/lists/*

COPY --from=builder /opt/venv /opt/venv

ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

COPY . .

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
