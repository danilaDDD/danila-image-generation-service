from langchain_core.language_models import BaseChatModel
from langchain_gigachat import GigaChat
from langchain_ollama import ChatOllama

from settings.settings import Settings


def get_scene_llm(settings: Settings) -> BaseChatModel:
    if settings.LLM_PROVIDER == "gigachat":
        return GigaChat(
            credentials = settings.GIGACHAT_CREDENTIALS.get_secret_value(),
            scope = settings.GIGACHAT_SCOPE,
            model = settings.GIGACHAT_MODEL,
            ca_bundle_file = settings.GIGACHAT_CA_BUNDLE_FILE or None,
            verify_ssl_certs = settings.GIGACHAT_VERIFY_SSL_CERTS,
            temperature = settings.LLM_TEMPERATURE,
        )

    if settings.LLM_PROVIDER == "ollama":
        return ChatOllama(
            base_url = settings.OLLAMA_BASE_URL,
            model = settings.OLLAMA_MODEL,
            temperature = settings.LLM_TEMPERATURE,
        )

    raise ValueError(f"Неизвестный LLM_PROVIDER: {settings.LLM_PROVIDER!r}")

