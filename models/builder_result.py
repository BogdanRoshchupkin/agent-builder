from typing import Any, Literal

from pydantic import BaseModel, Field

from .agent_spec import AgentSpec, ReadinessReport


class BuilderAgentResult(BaseModel):
    assistant_message: str
    updated_spec: AgentSpec
    missing_fields: list[str]
    readiness_score: float
    readiness: ReadinessReport = Field(default_factory=ReadinessReport)
    spec_patch: dict[str, Any] = Field(default_factory=dict)
    builder_mode: Literal["heuristic", "llm_structured", "llm_structured_fallback"] = "heuristic"
    builder_error: str | None = None
    pending_field: str | None = None
    next_action: Literal["ask_questions", "generate_config", "ready"]
