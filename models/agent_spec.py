from typing import Literal

from pydantic import BaseModel, Field, model_validator

from .tool_spec import ToolSpec


class MemoryPolicy(BaseModel):
    enabled: bool = False
    type: Literal["none", "conversation", "summary", "vector"] = "none"
    description: str | None = None


class GuardrailSpec(BaseModel):
    name: str
    rule: str
    severity: Literal["low", "medium", "high"] = "medium"


class TestCase(BaseModel):
    name: str
    user_input: str
    expected_behavior: str


class ModelConfig(BaseModel):
    provider: Literal["ollama"] = "ollama"
    model_name: str = "kimi-k2.6:cloud"
    base_url: str = "http://localhost:11434"
    temperature: float = 0.2


class AgentSpec(BaseModel):
    agent_name: str | None = None
    agent_description: str | None = None
    target_user: str | None = None
    main_goal: str | None = None
    system_prompt: str | None = None
    llm_config: ModelConfig = Field(default_factory=ModelConfig)
    tools: list[ToolSpec] = Field(default_factory=list)
    memory_policy: MemoryPolicy = Field(default_factory=MemoryPolicy)
    guardrails: list[GuardrailSpec] = Field(default_factory=list)
    response_format: Literal["free_text", "markdown", "json"] = "markdown"
    test_cases: list[TestCase] = Field(default_factory=list)
    status: Literal["draft", "ready", "archived"] = "draft"
    agent_id: str | None = None

    @model_validator(mode="before")
    @classmethod
    def migrate_legacy_model_config(cls, data: object) -> object:
        if isinstance(data, dict) and "model_config" in data and "llm_config" not in data:
            data = dict(data)
            data["llm_config"] = data.pop("model_config")
        return data
