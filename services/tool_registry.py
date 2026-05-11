from __future__ import annotations

import json
from pathlib import Path

from models import ToolSpec

REGISTRY_PATH = Path("data/tools/registry.json")


def ensure_registry() -> None:
    REGISTRY_PATH.parent.mkdir(parents=True, exist_ok=True)
    if REGISTRY_PATH.exists():
        return
    REGISTRY_PATH.write_text("[]", encoding="utf-8")


def load_tools() -> list[ToolSpec]:
    ensure_registry()
    raw = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    return [ToolSpec.model_validate(item) for item in raw]


def save_tools(tools: list[ToolSpec]) -> None:
    ensure_registry()
    REGISTRY_PATH.write_text(
        json.dumps([tool.model_dump() for tool in tools], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def get_enabled_tools() -> list[ToolSpec]:
    return [tool for tool in load_tools() if tool.enabled]


def recommend_tools(user_text: str, current_spec_description: str = "") -> list[str]:
    text = f"{user_text} {current_spec_description}".lower()
    recommendations: list[str] = []
    keyword_map = {
        "search_documents": ["документ", "регламент", "policy", "doc", "knowledge", "поиск"],
        "calculator": ["расч", "formula", "арифм", "math", "числ"],
        "get_current_date": ["дата", "сегодня", "today", "deadline", "срок"],
        "extract_json": ["json", "структур", "schema", "формат"],
        "summarize_text": ["summary", "суммар", "кратк", "резюм"],
        "sql_query_mock": ["sql", "таблиц", "база", "database", "query"],
        "web_search_mock": ["web", "интернет", "site", "browser", "поиск в сети"],
    }
    for tool_name, keywords in keyword_map.items():
        if any(keyword in text for keyword in keywords):
            recommendations.append(tool_name)
    if not recommendations:
        recommendations = ["search_documents", "summarize_text"]
    return recommendations
