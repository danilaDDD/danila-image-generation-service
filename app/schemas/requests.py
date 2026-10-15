from pydantic import BaseModel, ConfigDict, Field

# Верхняя граница — длина сообщения в Telegram: длиннее реплика от бота прийти не может,
# а без ограничения в LLM можно было бы отправить сколь угодно большой текст.
MAX_TEXT_LENGTH = 4096


class SceneTextRequest(BaseModel):
    # Пробелы по краям обрезаются до проверки длины: реплика из одних пробелов
    # превращается в пустую строку и отклоняется min_length.
    model_config = ConfigDict(str_strip_whitespace = True)

    text: str = Field(min_length = 1, max_length = MAX_TEXT_LENGTH)


class CreateSceneRequest(SceneTextRequest):
    user_id: int


class AddSceneImageRequest(SceneTextRequest):
    pass
