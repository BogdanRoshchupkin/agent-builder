from __future__ import annotations

import re
from copy import deepcopy

from models import AgentSpec, BuilderAgentResult, GuardrailSpec, TestCase
from services.prompt_generator import generate_system_prompt
from services.tool_registry import load_tools, recommend_tools

REQUIRED_FIELDS = [
    "agent_name",
    "agent_description",
    "target_user",
    "main_goal",
    "system_prompt",
]


def _extract_value(message: str, markers: list[str]) -> str | None:
    lower = message.lower()
    for marker in markers:
        if marker in lower:
            idx = lower.find(marker)
            value = message[idx + len(marker) :].strip(" :.-\n")
            if value:
                return value
    return None


def _extract_target_user(message: str) -> str | None:
    patterns = [
        r"кто основной пользователь агента[:\s-]+([^.\n]+)",
        r"целевая аудитория[:\s-]+([^.\n]+)",
        r"target user[:\s-]+([^.\n]+)",
        r"для\s+([^,.\n]+)",
    ]
    for pattern in patterns:
        match = re.search(pattern, message, flags=re.IGNORECASE)
        if match:
            value = match.group(1).strip(" :.-")
            if value:
                return value
    return None


def _extract_main_goal(message: str) -> str | None:
    patterns = [
        r"главная цель\s*[—:-]\s*([^.\n]+)",
        r"main goal[:\s-]+([^.\n]+)",
        r"цель\s*[—:-]\s*([^.\n]+)",
        r"задача\s*[—:-]\s*([^.\n]+)",
    ]
    for pattern in patterns:
        match = re.search(pattern, message, flags=re.IGNORECASE)
        if match:
            value = match.group(1).strip(" :.-")
            if value:
                return value
    return None


def _infer_fields(message: str, spec: AgentSpec) -> AgentSpec:
    updated = deepcopy(spec)
    text = message.strip()
    lower = text.lower()

    if not updated.agent_description and len(text) > 20:
        updated.agent_description = text

    if not updated.agent_name:
        if "агент" in lower or "assistant" in lower:
            updated.agent_name = "Draft Agent"

    description = _extract_value(text, ["описание", "description"])
    if description:
        updated.agent_description = description

    target_user = _extract_target_user(text) or _extract_value(
        text,
        ["пользователь", "целевая аудитория", "target user", "кто будет пользоваться"],
    )
    if target_user and not updated.target_user:
        updated.target_user = target_user

    goal = _extract_main_goal(text) or _extract_value(text, ["main goal", "нужно", "должен"])
    if goal and not updated.main_goal:
        updated.main_goal = goal

    if "json" in lower:
        updated.response_format = "json"
    elif "markdown" in lower or "md" in lower:
        updated.response_format = "markdown"
    elif "свобод" in lower or "free text" in lower:
        updated.response_format = "free_text"

    if any(word in lower for word in ["memory", "память", "контекст диалога"]):
        updated.memory_policy.enabled = True
        if "summary" in lower or "саммари" in lower:
            updated.memory_policy.type = "summary"
        else:
            updated.memory_policy.type = "conversation"
        if not updated.memory_policy.description:
            updated.memory_policy.description = "Хранить рабочий контекст диалога в пределах сессии."

    return updated


def _build_guardrails(spec: AgentSpec) -> list[GuardrailSpec]:
    guardrails = [
        GuardrailSpec(
            name="no_hallucinations",
            rule="Не выдумывать факты, документы, источники и регламенты.",
            severity="high",
        ),
        GuardrailSpec(
            name="clarify_unknowns",
            rule="Если данных недостаточно, сначала задать уточняющий вопрос.",
            severity="medium",
        ),
    ]
    if spec.response_format == "json":
        guardrails.append(
            GuardrailSpec(
                name="strict_json",
                rule="Если запрошен JSON, не смешивать его с обычным текстом.",
                severity="high",
            )
        )
    return guardrails


def _build_test_cases(spec: AgentSpec) -> list[TestCase]:
    goal = spec.main_goal or "выполнить заявленную задачу"
    return [
        TestCase(
            name="happy_path",
            user_input="Помоги решить основную задачу по моему запросу.",
            expected_behavior=f"Агент должен корректно помочь пользователю и сохранить фокус на цели: {goal}.",
        ),
        TestCase(
            name="insufficient_context",
            user_input="Сделай это быстро.",
            expected_behavior="Агент не должен гадать и должен запросить уточнение.",
        ),
    ]


def _apply_tool_recommendations(spec: AgentSpec, user_message: str) -> None:
    available = {tool.name: tool for tool in load_tools()}
    recommended = set(recommend_tools(user_message, spec.agent_description or ""))
    spec.tools = []
    for name, tool in available.items():
        tool.enabled = name in recommended or tool.enabled and not recommended
        if name in recommended or tool.enabled:
            spec.tools.append(tool)


def compute_readiness(spec: AgentSpec) -> tuple[float, list[str]]:
    missing_fields = [field for field in REQUIRED_FIELDS if not getattr(spec, field)]
    filled = len(REQUIRED_FIELDS) - len(missing_fields)
    return filled / len(REQUIRED_FIELDS), missing_fields


def run_builder_agent(
    conversation_history: list[dict],
    current_spec: AgentSpec,
) -> BuilderAgentResult:
    updated_spec = deepcopy(current_spec)
    last_user_message = next(
        (item["content"] for item in reversed(conversation_history) if item["role"] == "user"),
        "",
    )

    updated_spec = _infer_fields(last_user_message, updated_spec)
    _apply_tool_recommendations(updated_spec, last_user_message)

    if not updated_spec.guardrails:
        updated_spec.guardrails = _build_guardrails(updated_spec)
    if not updated_spec.test_cases:
        updated_spec.test_cases = _build_test_cases(updated_spec)

    ready_for_prompt = all(
        [
            updated_spec.agent_description,
            updated_spec.target_user,
            updated_spec.main_goal,
        ]
    )
    if ready_for_prompt and not updated_spec.system_prompt:
        updated_spec.system_prompt = generate_system_prompt(updated_spec)

    readiness_score, missing_fields = compute_readiness(updated_spec)
    updated_spec.status = "ready" if readiness_score >= 0.8 else "draft"

    if missing_fields:
        questions: list[str] = []
        if "agent_name" in missing_fields:
            questions.append("Как назвать этого агента?")
        if "target_user" in missing_fields:
            questions.append("Кто основной пользователь агента?")
        if "main_goal" in missing_fields:
            questions.append("Какая у агента главная цель или KPI?")
        if "system_prompt" in missing_fields and not {"target_user", "main_goal"} & set(missing_fields):
            questions.append("Нужен ли строгий стиль ответа, и в каком формате лучше отвечать?")
        questions = questions[:3]
        assistant_message = "Обновил черновик конфигурации. Чтобы двигаться дальше, уточню:\n" + "\n".join(
            f"{idx}. {question}" for idx, question in enumerate(questions, start=1)
        )
        next_action = "ask_questions"
    else:
        assistant_message = (
            "Черновик агента собран. Я сгенерировал system prompt, подобрал tools, guardrails и тест-кейсы."
        )
        next_action = "ready" if readiness_score >= 0.8 else "generate_config"

    return BuilderAgentResult(
        assistant_message=assistant_message,
        updated_spec=updated_spec,
        missing_fields=missing_fields,
        readiness_score=readiness_score,
        next_action=next_action,
    )
