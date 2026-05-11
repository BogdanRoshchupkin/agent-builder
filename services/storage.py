from __future__ import annotations

import json
import uuid
from pathlib import Path

import yaml

from models import AgentSpec

AGENTS_DIR = Path("data/agents")
CONVERSATIONS_DIR = Path("data/conversations")


def ensure_storage() -> None:
    AGENTS_DIR.mkdir(parents=True, exist_ok=True)
    CONVERSATIONS_DIR.mkdir(parents=True, exist_ok=True)


def save_agent(agent: AgentSpec) -> str:
    ensure_storage()
    agent_id = agent.agent_id or str(uuid.uuid4())
    agent.agent_id = agent_id
    path = AGENTS_DIR / f"{agent_id}.json"
    path.write_text(
        json.dumps(agent.model_dump(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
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
        items.append(
            {
                "agent_id": spec.agent_id or path.stem,
                "agent_name": spec.agent_name or "Untitled agent",
                "status": spec.status,
                "description": spec.agent_description or "",
            }
        )
    return items


def delete_agent(agent_id: str) -> None:
    path = AGENTS_DIR / f"{agent_id}.json"
    if path.exists():
        path.unlink()


def export_agent_json(agent: AgentSpec) -> str:
    return json.dumps(agent.model_dump(), ensure_ascii=False, indent=2)


def export_agent_yaml(agent: AgentSpec) -> str:
    return yaml.safe_dump(agent.model_dump(), allow_unicode=True, sort_keys=False)
