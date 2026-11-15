from app.models.models import SceneState


# Чистая функция без LLM (ТЗ, 3.4): одно и то же состояние всегда даёт один и тот же
# промпт, поэтому её можно проверять обычными unit-тестами без моков.
# Порядок полей — от главного к второстепенному: генераторы сильнее учитывают начало промпта.
def render_prompt(state: SceneState) -> tuple[str, str]:
    parts = [
        state.subject,
        state.setting,
        *state.details,
        state.style,
        state.lighting,
        state.palette,
        state.composition,
    ]

    prompt = ", ".join(part.strip() for part in parts if part.strip())
    negative = ", ".join(item.strip() for item in state.negative if item.strip())

    return prompt, negative
