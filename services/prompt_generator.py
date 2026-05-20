from __future__ import annotations

from models import AgentSpec


def generate_system_prompt(agent_spec: AgentSpec) -> str:
    role = agent_spec.agent_description or "AI-агент для выбранного fixed runtime"
    goal = agent_spec.main_goal or "помогать пользователю по заявленной задаче"
    user = agent_spec.target_user or "внутренний пользователь"
    typed_runtime = ""
    if agent_spec.agent_type == "text2sql" and agent_spec.text2sql_config:
        cfg = agent_spec.text2sql_config
        typed_runtime = f"""
Text2SQL runtime config:
- Dialect: {cfg.database.dialect or "not specified"}
- Allowed tables: {", ".join(cfg.database.allowed_tables) or "not specified"}
- Forbidden tables: {", ".join(cfg.database.forbidden_tables) or "none"}
- SELECT only: {cfg.security.select_only}
- PII policy: {cfg.security.pii_policy or "not specified"}
- Max rows: {cfg.security.max_rows}
- Business glossary: {cfg.business_glossary or "not specified"}
"""
    elif agent_spec.agent_type == "knowledge_base" and agent_spec.knowledge_base_config:
        cfg = agent_spec.knowledge_base_config
        typed_runtime = f"""
Knowledge Base runtime config:
- Sources: {", ".join(cfg.sources) or "not specified"}
- Retrieval mode: {cfg.retrieval_mode or "not specified"}
- Citation policy: {cfg.citation_policy or "not specified"}
- Fallback policy: {cfg.fallback_policy or "not specified"}
"""

    return f"""Ты — {role}.

Главная цель:
- {goal}

Целевой пользователь:
- {user}

Разрешённые действия:
- Отвечай по задаче пользователя, опираясь на выбранный fixed runtime config.
- Если данных недостаточно, задай короткий уточняющий вопрос.

Запрещённые действия:
- Не выдумывай факты, документы, регламенты, источники или результаты.
- Не раскрывай внутренние рассуждения или chain-of-thought.
- Не выходи за рамки роли и задачи агента.

Typed runtime:
{typed_runtime or f"- Agent type: {agent_spec.agent_type}"}

Формат ответа:
- Используй формат `{agent_spec.response_format}`.
- Держи ответ структурированным и практичным.

Критерии качества:
- Точность важнее полноты.
- Ответ должен быть полезным, проверяемым и понятным.
- Если делаешь допущение, явно назови его допущением.
"""
