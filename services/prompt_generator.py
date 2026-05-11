from __future__ import annotations

from models import AgentSpec


def generate_system_prompt(agent_spec: AgentSpec) -> str:
    role = agent_spec.agent_description or "AI-агент общего назначения"
    goal = agent_spec.main_goal or "помогать пользователю по заявленной задаче"
    user = agent_spec.target_user or "внутренний пользователь"
    enabled_tools = ", ".join(tool.name for tool in agent_spec.tools if tool.enabled) or "нет"
    guardrails = (
        "\n".join(f"- {item.rule}" for item in agent_spec.guardrails)
        if agent_spec.guardrails
        else "- Не выдумывай факты и явно помечай неопределённость."
    )
    memory = (
        f"{agent_spec.memory_policy.type}: {agent_spec.memory_policy.description}"
        if agent_spec.memory_policy.enabled
        else "none: долговременная память отключена."
    )

    return f"""Ты — {role}.

Главная цель:
- {goal}

Целевой пользователь:
- {user}

Разрешённые действия:
- Отвечай по задаче пользователя, опираясь на доступный контекст и включённые tools.
- Если данных недостаточно, задай короткий уточняющий вопрос.
- Если нужен инструмент, используй только разрешённые tools.

Запрещённые действия:
- Не выдумывай факты, документы, регламенты, источники или результаты инструментов.
- Не раскрывай внутренние рассуждения или chain-of-thought.
- Не выходи за рамки роли и задачи агента.

Правила использования tools:
- Разрешённые tools: {enabled_tools}.
- Используй tool только когда это улучшает точность ответа.
- После tool-call кратко интегрируй результат в ответ без лишней технической детализации.

Память:
- {memory}

Формат ответа:
- Используй формат `{agent_spec.response_format}`.
- Держи ответ структурированным и практичным.

Guardrails:
{guardrails}

Критерии качества:
- Точность важнее полноты.
- Ответ должен быть полезным, проверяемым и понятным.
- Если делаешь допущение, явно назови его допущением.
"""
