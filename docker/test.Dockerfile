# uv закреплён тем же бинарником, что и на хосте: lock-файл от локального uv
# гарантированно разрешится образом сборки.
FROM ghcr.io/astral-sh/uv:0.13.7 AS uv

FROM python:3.12-slim AS builder

COPY --from=uv /uv /uvx /usr/local/bin/

WORKDIR /app

COPY pyproject.toml uv.lock ./
# Dev-группа нужна: sh/run_test.sh гоняет pytest.
RUN uv sync --frozen

FROM python:3.12-slim AS final

COPY --from=builder /app/.venv /opt/venv

ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

COPY . .

CMD ["sh", "-c", "./sh/run_test.sh"]
