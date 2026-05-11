from typing import Literal

from pydantic import BaseModel

from .agent_spec import AgentSpec


class BuilderAgentResult(BaseModel):
    assistant_message: str
    updated_spec: AgentSpec
    missing_fields: list[str]
    readiness_score: float
    next_action: Literal["ask_questions", "generate_config", "ready"]
