from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

from models import AgentSpec

MEMORY_DB_PATH = Path("data/session_memory.sqlite")
TEMPLATES_DIR = Path("data/templates")
MVP_EXCLUDED_FIELDS = {"tools", "memory_policy", "guardrails", "test_cases"}


def ensure_memory_store() -> None:
    MEMORY_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(MEMORY_DB_PATH) as conn:
        conn.execute(
            """
            CREATE VIRTUAL TABLE IF NOT EXISTS memory_fts USING fts5(
                entity_type,
                entity_id,
                title,
                content,
                created_at
            )
            """
        )
        conn.commit()


def index_agent(agent: AgentSpec) -> None:
    ensure_memory_store()
    entity_id = agent.agent_id or "draft"
    title = agent.agent_name or f"{agent.agent_type} agent"
    content = json.dumps(agent.model_dump(exclude=MVP_EXCLUDED_FIELDS), ensure_ascii=False)
    _replace_memory_row("agent", entity_id, title, content)


def index_config_version(version_payload: dict[str, Any]) -> None:
    ensure_memory_store()
    version_id = version_payload.get("version_id", "unknown")
    agent_spec = version_payload.get("agent_spec", {})
    title = f"Config version {version_id}"
    content = json.dumps(version_payload, ensure_ascii=False)
    if isinstance(agent_spec, dict):
        title = f"{agent_spec.get('agent_name') or agent_spec.get('agent_type') or 'Agent'} {version_id}"
    _replace_memory_row("config_version", version_id, title, content)


def index_decision_log(agent: AgentSpec) -> None:
    ensure_memory_store()
    for idx, entry in enumerate(agent.decision_log):
        entity_id = f"{agent.agent_id or 'draft'}:{idx}:{entry.field}"
        title = f"Decision {entry.field}"
        content = json.dumps(entry.model_dump(), ensure_ascii=False)
        _replace_memory_row("decision", entity_id, title, content)


def search_memory(query: str, limit: int = 10) -> list[dict[str, Any]]:
    ensure_memory_store()
    if not query.strip():
        return []
    with sqlite3.connect(MEMORY_DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT entity_type, entity_id, title, snippet(memory_fts, 3, '[', ']', '...', 12) AS snippet, created_at
            FROM memory_fts
            WHERE memory_fts MATCH ?
            ORDER BY rank
            LIMIT ?
            """,
            (_fts_query(query), limit),
        ).fetchall()
    return [dict(row) for row in rows]


def save_template_from_agent(agent: AgentSpec, template_name: str | None = None) -> Path:
    TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)
    safe_name = (template_name or agent.agent_name or f"{agent.agent_type}_template").strip()
    safe_name = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in safe_name.lower())
    target_dir = TEMPLATES_DIR / agent.agent_type
    target_dir.mkdir(parents=True, exist_ok=True)
    path = target_dir / f"{safe_name}.yaml"
    path.write_text(
        yaml.safe_dump(agent.model_dump(exclude=MVP_EXCLUDED_FIELDS), allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    return path


def list_templates() -> list[dict[str, str]]:
    TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)
    items: list[dict[str, str]] = []
    for path in sorted(TEMPLATES_DIR.glob("*/*.yaml")):
        items.append(
            {
                "agent_type": path.parent.name,
                "name": path.stem,
                "path": str(path),
            }
        )
    return items


def generate_session_summary(agent: AgentSpec) -> str:
    lines = [
        "# Summary",
        "",
        f"Создавали `{agent.agent_type}` агента: {agent.agent_name or 'без названия'}.",
        "",
        "## Решено",
    ]
    if agent.agent_type == "text2sql" and agent.text2sql_config:
        cfg = agent.text2sql_config
        lines.extend(
            [
                f"- Отдел: {cfg.department or 'не указан'}",
                f"- СУБД: {cfg.database.dialect or 'не указана'}",
                f"- Разрешённые таблицы: {', '.join(cfg.database.allowed_tables) or 'не указаны'}",
                f"- PII policy: {cfg.security.pii_policy or 'не указана'}",
                f"- Max rows: {cfg.security.max_rows}",
            ]
        )
        if cfg.business_glossary:
            lines.append(f"- Глоссарий: {', '.join(cfg.business_glossary.keys())}")
    elif agent.agent_type == "knowledge_base" and agent.knowledge_base_config:
        cfg = agent.knowledge_base_config
        lines.extend(
            [
                f"- Источники: {', '.join(cfg.sources) or 'не указаны'}",
                f"- Retrieval mode: {cfg.retrieval_mode or 'не указан'}",
                f"- Citation policy: {cfg.citation_policy or 'не указана'}",
            ]
        )
    else:
        lines.append(f"- Цель: {agent.main_goal or 'не указана'}")

    lines.extend(["", "## Осталось"])
    missing = [*agent.readiness.blocking_missing, *agent.readiness.recommended_missing]
    if missing:
        lines.extend(f"- {field}" for field in missing)
    else:
        lines.append("- Критичных пропусков нет.")
    return "\n".join(lines)


def _replace_memory_row(entity_type: str, entity_id: str, title: str, content: str) -> None:
    with sqlite3.connect(MEMORY_DB_PATH) as conn:
        conn.execute(
            "DELETE FROM memory_fts WHERE entity_type = ? AND entity_id = ?",
            (entity_type, entity_id),
        )
        conn.execute(
            "INSERT INTO memory_fts(entity_type, entity_id, title, content, created_at) VALUES (?, ?, ?, ?, ?)",
            (entity_type, entity_id, title, content, datetime.utcnow().isoformat() + "Z"),
        )
        conn.commit()


def _fts_query(query: str) -> str:
    tokens = [token.strip().replace('"', "") for token in query.split() if token.strip()]
    return " OR ".join(f'"{token}"' for token in tokens) or '""'
