from langchain_core.language_models import BaseChatModel
from langchain_core.prompts import ChatPromptTemplate

from app.models.models import Scene, SceneState
from app.ai.prompts import SCENE_USER_PROMPT


class LLMSceneModifyService:
    def __init__(self, system_prompt: str, model: BaseChatModel):

        prompt_template = ChatPromptTemplate.from_messages([
            ("system", system_prompt),
            ("human", SCENE_USER_PROMPT),
        ])
        self.chain = prompt_template | model.with_structured_output(SceneState)

    def modify(self, user_prompt: str, scene_state: SceneState) -> SceneState:
        return self.chain.invoke({
            "user_text": user_prompt,
            "scene_state": scene_state.model_dump_json(),
        })


