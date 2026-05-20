from datetime import datetime
from typing import Any, Literal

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


class SQLExample(BaseModel):
    question: str
    expected_sql: str


class Text2SQLDatabaseConfig(BaseModel):
    dialect: Literal["postgres", "mysql", "sqlite", "mssql", "bigquery", "snowflake"] | None = None
    allowed_schemas: list[str] = Field(default_factory=list)
    allowed_tables: list[str] = Field(default_factory=list)
    forbidden_tables: list[str] = Field(default_factory=list)


class Text2SQLSecurityConfig(BaseModel):
    select_only: bool = True
    pii_policy: Literal["deny", "mask", "allow", "needs_review"] | None = None
    max_rows: int = 100
    allowed_sql_operations: list[str] = Field(default_factory=lambda: ["SELECT"])
    forbidden_sql_operations: list[str] = Field(
        default_factory=lambda: ["INSERT", "UPDATE", "DELETE", "DROP", "ALTER"]
    )


class Text2SQLConfig(BaseModel):
    department: str | None = None
    database: Text2SQLDatabaseConfig = Field(default_factory=Text2SQLDatabaseConfig)
    business_glossary: dict[str, str] = Field(default_factory=dict)
    security: Text2SQLSecurityConfig = Field(default_factory=Text2SQLSecurityConfig)
    examples: list[SQLExample] = Field(default_factory=list)


class RetrievalConfig(BaseModel):
    vector_search: bool = True
    keyword_search: bool = True
    reranker: bool = False
    top_k: int = 10


class KnowledgeBaseConfig(BaseModel):
    sources: list[str] = Field(default_factory=list)
    allowed_sources: list[str] = Field(default_factory=list)
    forbidden_sources: list[str] = Field(default_factory=list)
    retrieval_mode: Literal["keyword", "semantic", "hybrid"] | None = None
    retrieval: RetrievalConfig = Field(default_factory=RetrievalConfig)
    chunking: dict[str, Any] = Field(default_factory=dict)
    metadata_filters: dict[str, Any] = Field(default_factory=dict)
    citation_policy: Literal["required", "optional", "none"] | None = None
    fallback_policy: str | None = None
    evaluation_questions: list[str] = Field(default_factory=list)


class ModelConfig(BaseModel):
    provider: Literal["ollama"] = "ollama"
    model_name: str = "qwen3.5:2b"
    base_url: str = "http://localhost:11434"
    temperature: float = 0.2


class ReadinessReport(BaseModel):
    score: float = 0.0
    blocking_missing: list[str] = Field(default_factory=list)
    recommended_missing: list[str] = Field(default_factory=list)


class DecisionLogEntry(BaseModel):
    field: str
    value: Any
    source_message: str | None = None
    reason: str
    timestamp: str = Field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")


class AgentSpec(BaseModel):
    agent_type: Literal["text2sql", "knowledge_base"] = "text2sql"
    agent_name: str | None = None
    agent_description: str | None = None
    target_user: str | None = None
    main_goal: str | None = None
    system_prompt: str | None = None
    llm_config: ModelConfig = Field(default_factory=ModelConfig)
    text2sql_config: Text2SQLConfig | None = None
    knowledge_base_config: KnowledgeBaseConfig | None = None
    tools: list[ToolSpec] = Field(default_factory=list)
    memory_policy: MemoryPolicy = Field(default_factory=MemoryPolicy)
    guardrails: list[GuardrailSpec] = Field(default_factory=list)
    response_format: Literal["free_text", "markdown", "json"] = "markdown"
    test_cases: list[TestCase] = Field(default_factory=list)
    status: Literal["draft", "ready", "archived"] = "draft"
    agent_id: str | None = None
    readiness: ReadinessReport = Field(default_factory=ReadinessReport)
    decision_log: list[DecisionLogEntry] = Field(default_factory=list)
    skipped_fields: list[str] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def migrate_legacy_model_config(cls, data: object) -> object:
        if isinstance(data, dict) and "model_config" in data and "llm_config" not in data:
            data = dict(data)
            data["llm_config"] = data.pop("model_config")
        if isinstance(data, dict) and data.get("agent_type") in {None, "generic"}:
            data = dict(data)
            data["agent_type"] = "text2sql"
        return data

    @model_validator(mode="after")
    def ensure_typed_config(self) -> "AgentSpec":
        if self.agent_type == "text2sql" and self.text2sql_config is None:
            self.text2sql_config = Text2SQLConfig()
        if self.agent_type == "knowledge_base" and self.knowledge_base_config is None:
            self.knowledge_base_config = KnowledgeBaseConfig()
        return self
