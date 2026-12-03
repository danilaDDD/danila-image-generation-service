import os
from urllib.parse import quote_plus

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from settings.path import get_env_file_path


class Settings(BaseSettings):
    ENV: str = Field(default="dev")
    DEBUG: bool = Field(default=False)

    MONGO_HOST: str = Field(default="localhost")
    MONGO_PORT: int = Field(default=27018)
    MONGO_DB_NAME: str = Field(default="image_generation")
    MONGO_USER: str = Field(default="")
    MONGO_PASSWORD: str = Field(default="")
    MONGO_AUTH_SOURCE: str = Field(default="admin")

    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_URL: str = "redis://localhost:6379/1"

    # Провайдер LLM выбирается через env (ТЗ, 3.5): на проде gigachat,
    # локально ollama — поэтому по умолчанию ollama, чтобы dev не требовал ключей.
    LLM_PROVIDER: str = Field(default="ollama")
    # Задача — извлечение параметров сцены, а не творчество: низкая температура.
    LLM_TEMPERATURE: float = Field(default=0.2)

    OLLAMA_BASE_URL: str = Field(default="http://localhost:11434")
    OLLAMA_MODEL: str = Field(default="qwen2.5:3b")

    # SecretStr — чтобы ключ не утёк в логи при печати настроек.
    GIGACHAT_CREDENTIALS: SecretStr = Field(default=SecretStr(""))
    GIGACHAT_SCOPE: str = Field(default="GIGACHAT_API_PERS")
    GIGACHAT_MODEL: str = Field(default="GigaChat")
    # API GigaChat подписан сертификатом Минцифры, которого нет в стандартных
    # хранилищах. Правильный путь — указать его файл, а не отключать проверку.
    GIGACHAT_CA_BUNDLE_FILE: str = Field(default="")
    GIGACHAT_VERIFY_SSL_CERTS: bool = Field(default=True)

    # Генератор картинок: на проде gigachat (text2image), локально stub —
    # Ollama картинки не рисует, а dev и тесты не должны требовать ключей.
    IMAGE_PROVIDER: str = Field(default="stub")
    # Отдельно от GIGACHAT_MODEL: структурный вывод и рисование могут
    # потребовать разных моделей.
    GIGACHAT_IMAGE_MODEL: str = Field(default="GigaChat")

    # Локальный FLUX (open weights, без сети и ключей) — третий вариант IMAGE_PROVIDER.
    # По умолчанию schnell: Apache 2.0, без gated-лицензии, ~12 ГБ VRAM в bf16.
    # FLUX.1 [dev] заметно качественнее, но веса gated: нужен FLUX_HF_TOKEN и
    # принятая на странице модели лицензия (non-commercial), тогда же ставят
    # FLUX_NUM_INFERENCE_STEPS=28 и FLUX_GUIDANCE_SCALE=3.5.
    FLUX_MODEL: str = Field(default="black-forest-labs/FLUX.1-schnell")
    FLUX_NUM_INFERENCE_STEPS: int = Field(default=4)
    FLUX_GUIDANCE_SCALE: float = Field(default=1.0)
    FLUX_HF_TOKEN: SecretStr = Field(default=SecretStr(""))

    # Базовая директория картинок. В БД пишется только путь относительно неё,
    # чтобы переезд на другой сервер не требовал update_many по всем сценам.
    STORAGE_DIR: str = Field(default="media")
    # Префикс URL, под которым отдаётся STORAGE_DIR. В dev — /media: совпадает
    # с каталогом на диске, поэтому картинки открывает любой статический сервер
    # из корня проекта (python -m http.server). На проде nginx раздаёт их под
    # /files — задаётся через env.
    FILES_URL_PREFIX: str = Field(default="/media")

    def get_mongo_url(self) -> str:
        if not self.MONGO_USER:
            return f"mongodb://{self.MONGO_HOST}:{self.MONGO_PORT}/"

        credentials = f"{quote_plus(self.MONGO_USER)}:{quote_plus(self.MONGO_PASSWORD)}"

        return (f"mongodb://{credentials}@{self.MONGO_HOST}:{self.MONGO_PORT}/"
                f"?authSource={self.MONGO_AUTH_SOURCE}")

    model_config = SettingsConfigDict(
        env_file_encoding = 'utf-8',
        extra = 'ignore',
    )


def load_settings() -> Settings:
    env = os.getenv('ENV', 'dev')
    env_path = get_env_file_path(env=env)

    return Settings(_env_file=env_path)