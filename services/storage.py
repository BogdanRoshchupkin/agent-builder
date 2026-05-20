from __future__ import annotations

import json
import uuid
from pathlib import Path
from datetime import datetime

import yaml

from models import AgentSpec

AGENTS_DIR = Path("data/agents")
AGENT_NOTES_DIR = Path("data/agent_notes")
CONVERSATIONS_DIR = Path("data/conversations")
SESSIONS_DIR = Path("data/sessions")
MVP_EXCLUDED_FIELDS = {"tools", "memory_policy", "guardrails", "test_cases"}


def ensure_storage() -> None:
    AGENTS_DIR.mkdir(parents=True, exist_ok=True)
    AGENT_NOTES_DIR.mkdir(parents=True, exist_ok=True)
    CONVERSATIONS_DIR.mkdir(parents=True, exist_ok=True)
    SESSIONS_DIR.mkdir(parents=True, exist_ok=True)


def save_agent(agent: AgentSpec) -> str:
    ensure_storage()
    agent_id = agent.agent_id or str(uuid.uuid4())
    agent.agent_id = agent_id
    path = AGENTS_DIR / f"{agent_id}.json"
    path.write_text(
        json.dumps(agent_mvp_dump(agent), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    write_agent_readme(agent)
    upsert_agent_memory(agent)
    from services.session_memory import index_agent, index_decision_log

    index_agent(agent)
    index_decision_log(agent)
    return agent_id


def load_agent(agent_id: str) -> AgentSpec:
    ensure_storage()
    path = AGENTS_DIR / f"{agent_id}.json"
    return AgentSpec.model_validate_json(path.read_text(encoding="utf-8"))


def list_agents() -> list[dict]:
    ensure_storage()
    items: list[dict] = []
    for path in sorted(AGENTS_DIR.glob("*.json"), reverse=True):
        spec = AgentSpec.model_validate_json(path.read_text(encoding="utf-8"))
        from services.builder_agent import compute_readiness_report

        readiness = compute_readiness_report(spec)
        items.append(
            {
                "agent_id": spec.agent_id or path.stem,
                "agent_name": spec.agent_name or "Untitled agent",
                "status": spec.status,
                "agent_type": spec.agent_type,
                "readiness_score": readiness.score,
                "description": spec.agent_description or "",
                "readme": read_agent_readme(spec.agent_id or path.stem),
            }
        )
    return items


def delete_agent(agent_id: str) -> None:
    path = AGENTS_DIR / f"{agent_id}.json"
    if path.exists():
        path.unlink()


def export_agent_json(agent: AgentSpec) -> str:
    return json.dumps(agent_mvp_dump(agent), ensure_ascii=False, indent=2)


def export_agent_yaml(agent: AgentSpec) -> str:
    return yaml.safe_dump(agent_mvp_dump(agent), allow_unicode=True, sort_keys=False)


def agent_mvp_dump(agent: AgentSpec) -> dict:
    return agent.model_dump(exclude=MVP_EXCLUDED_FIELDS)


def read_agent_readme(agent_id: str) -> str:
    ensure_storage()
    path = AGENT_NOTES_DIR / f"{agent_id}.README.md"
    return path.read_text(encoding="utf-8") if path.exists() else ""


def write_agent_readme(agent: AgentSpec, messages: list[dict] | None = None) -> str:
    ensure_storage()
    if not agent.agent_id:
        return ""
    content = build_agent_readme(agent, messages)
    (AGENT_NOTES_DIR / f"{agent.agent_id}.README.md").write_text(content, encoding="utf-8")
    return content


def read_agent_memory(agent_id: str) -> str:
    ensure_storage()
    path = AGENT_NOTES_DIR / f"{agent_id}.memory.md"
    return path.read_text(encoding="utf-8") if path.exists() else ""


def save_agent_memory(agent_id: str, content: str) -> None:
    ensure_storage()
    (AGENT_NOTES_DIR / f"{agent_id}.memory.md").write_text(content, encoding="utf-8")


def upsert_agent_memory(agent: AgentSpec) -> str:
    if not agent.agent_id:
        return ""
    existing = read_agent_memory(agent.agent_id)
    generated = build_agent_memory(agent)
    if existing.strip():
        content = _merge_memory(existing, generated)
    else:
        content = generated
    save_agent_memory(agent.agent_id, content)
    return content


def build_agent_readme(agent: AgentSpec, messages: list[dict] | None = None) -> str:
    lines = [
        f"# {agent.agent_name or 'Agent draft'}",
        "",
        "## Что это",
        f"- Тип: `{agent.agent_type}`",
        f"- Статус: `{agent.status}`",
        f"- Модель: `{agent.llm_config.model_name}`",
        f"- Готовность: `{int(agent.readiness.score * 100)}%`",
        "",
        "## Назначение",
        f"- Пользователь: {agent.target_user or 'не указан'}",
        f"- Цель: {agent.main_goal or 'не указана'}",
        f"- Описание: {agent.agent_description or 'не указано'}",
        "",
    ]
    if agent.agent_type == "text2sql" and agent.text2sql_config:
        cfg = agent.text2sql_config
        lines.extend(
            [
                "## Text2SQL config",
                f"- Отдел: {cfg.department or 'не указан'}",
                f"- СУБД: {cfg.database.dialect or 'не указана'}",
                f"- Разрешённые таблицы: {', '.join(cfg.database.allowed_tables) or 'не указаны'}",
                f"- Запрещённые таблицы: {', '.join(cfg.database.forbidden_tables) or 'нет'}",
                f"- PII policy: {cfg.security.pii_policy or 'не указана'}",
                f"- Max rows: {cfg.security.max_rows}",
                f"- Глоссарий: {', '.join(cfg.business_glossary.keys()) or 'не заполнен'}",
                f"- Golden SQL examples: {len(cfg.examples)}",
                "",
            ]
        )
    elif agent.knowledge_base_config:
        cfg = agent.knowledge_base_config
        lines.extend(
            [
                "## KnowledgeBase config",
                f"- Источники: {', '.join(cfg.sources) or 'не указаны'}",
                f"- Разрешённые источники: {', '.join(cfg.allowed_sources) or 'не указаны'}",
                f"- Режим поиска: {cfg.retrieval_mode or 'не указан'}",
                f"- Citation policy: {cfg.citation_policy or 'не указана'}",
                f"- Fallback policy: {cfg.fallback_policy or 'не указана'}",
                "",
            ]
        )
    missing = [*agent.readiness.blocking_missing, *agent.readiness.recommended_missing]
    lines.extend(["## Осталось", *(f"- {item}" for item in missing)] if missing else ["## Осталось", "- Критичных пропусков нет."])
    if messages:
        user_messages = [item["content"] for item in messages if item.get("role") == "user"]
        if user_messages:
            lines.extend(["", "## Последние вводные пользователя"])
            lines.extend(f"- {item[:240]}" for item in user_messages[-5:])
    return "\n".join(lines) + "\n"


def build_agent_memory(agent: AgentSpec) -> str:
    lines = [
        "# Agent Memory",
        "",
        "Эта память безопасно переписывается поверх конфигурации. Она не меняет код и не добавляет новый функционал.",
        "",
        "## User choices",
        f"- Последний выбранный runtime: `{agent.agent_type}`",
        f"- Последняя выбранная модель: `{agent.llm_config.model_name}`",
        f"- Формат ответа: `{agent.response_format}`",
    ]
    if agent.agent_type == "text2sql" and agent.text2sql_config:
        cfg = agent.text2sql_config
        lines.extend(
            [
                f"- Частая СУБД: `{cfg.database.dialect or 'unknown'}`",
                f"- Последние разрешённые таблицы: {', '.join(cfg.database.allowed_tables) or 'не указаны'}",
                f"- PII preference: `{cfg.security.pii_policy or 'unknown'}`",
            ]
        )
    elif agent.knowledge_base_config:
        cfg = agent.knowledge_base_config
        lines.extend(
            [
                f"- Последний режим поиска: `{cfg.retrieval_mode or 'unknown'}`",
                f"- Последние источники: {', '.join(cfg.sources) or 'не указаны'}",
                f"- Citation preference: `{cfg.citation_policy or 'unknown'}`",
            ]
        )
    lines.extend(["", "## Notes", "- Можно редактировать вручную в карточке сохранённого агента."])
    return "\n".join(lines) + "\n"


def _merge_memory(existing: str, generated: str) -> str:
    marker = "\n## Manual notes"
    if marker in existing:
        manual = existing[existing.index(marker) :]
        return generated.rstrip() + "\n" + manual + "\n"
    return generated


def save_config_version(
    agent: AgentSpec,
    messages: list[dict] | None = None,
    source_message: str | None = None,
    summary: str | None = None,
) -> str:
    ensure_storage()
    session_id = agent.agent_id or "draft"
    session_dir = SESSIONS_DIR / session_id
    versions_dir = session_dir / "config_versions"
    versions_dir.mkdir(parents=True, exist_ok=True)
    version_id = datetime.utcnow().strftime("%Y%m%dT%H%M%S%fZ")
    payload = {
        "version_id": version_id,
        "agent_id": agent.agent_id,
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "source_message": source_message,
        "summary": summary,
        "agent_spec": agent_mvp_dump(agent),
        "messages": messages or [],
        "decision_log": [entry.model_dump() for entry in agent.decision_log],
    }
    (versions_dir / f"{version_id}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (session_dir / "latest.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (session_dir / "summary.md").write_text(_format_session_summary(agent), encoding="utf-8")
    if agent.agent_id:
        write_agent_readme(agent, messages)
    from services.session_memory import index_config_version, index_decision_log

    index_config_version(payload)
    index_decision_log(agent)
    return version_id


def list_config_versions(agent_id: str) -> list[dict]:
    ensure_storage()
    versions_dir = SESSIONS_DIR / agent_id / "config_versions"
    if not versions_dir.exists():
        return []
    items: list[dict] = []
    for path in sorted(versions_dir.glob("*.json"), reverse=True):
        raw = json.loads(path.read_text(encoding="utf-8"))
        items.append(
            {
                "version_id": raw.get("version_id", path.stem),
                "timestamp": raw.get("timestamp"),
                "summary": raw.get("summary"),
                "source_message": raw.get("source_message"),
            }
        )
    return items


def export_agent_package(agent: AgentSpec) -> dict[str, str]:
    glossary = {}
    if agent.text2sql_config:
        glossary = agent.text2sql_config.business_glossary
    return {
        "config.yaml": export_agent_yaml(agent),
        "prompts/system_prompt.md": agent.system_prompt or "",
        "glossary.yaml": yaml.safe_dump(glossary, allow_unicode=True, sort_keys=False),
        "README.md": build_agent_readme(agent),
        "memory.md": read_agent_memory(agent.agent_id) if agent.agent_id else build_agent_memory(agent),
        "decision_log.md": _format_decision_log(agent),
    }


def _format_decision_log(agent: AgentSpec) -> str:
    lines = ["# Decision Log", ""]
    if not agent.decision_log:
        lines.append("Decision log is empty.")
        return "\n".join(lines)
    for entry in agent.decision_log:
        lines.extend(
            [
                f"## {entry.field}",
                f"- Timestamp: {entry.timestamp}",
                f"- Value: `{entry.value}`",
                f"- Reason: {entry.reason}",
                f"- Source message: {entry.source_message or 'n/a'}",
                "",
            ]
        )
    return "\n".join(lines)


def _format_package_readme(agent: AgentSpec) -> str:
    return "\n".join(
        [
            f"# {agent.agent_name or 'Agent Package'}",
            "",
            f"- Agent type: `{agent.agent_type}`",
            f"- Status: `{agent.status}`",
            f"- Runtime model: `{agent.llm_config.model_name}`",
            "",
            "This package contains the runtime config, prompt, glossary and decision log.",
        ]
    )


def _format_session_summary(agent: AgentSpec) -> str:
    from services.session_memory import generate_session_summary

    return generate_session_summary(agent)
