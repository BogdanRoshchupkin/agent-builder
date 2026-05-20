from typing import Any

from pydantic import BaseModel, Field


class ToolSpec(BaseModel):
    name: str
    description: str
    input_schema: dict[str, Any] = Field(default_factory=dict)
    enabled: bool = True
    mock_result: str | None = None
    version: str = "1.0"
    config: dict[str, Any] = Field(default_factory=dict)
