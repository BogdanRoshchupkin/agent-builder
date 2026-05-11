from __future__ import annotations

import json

import streamlit as st

from models import AgentSpec, GuardrailSpec, TestCase
from services.model_registry import get_available_models, get_default_base_url
from services.prompt_generator import generate_system_prompt
from services.storage import save_agent
from ui.display import field_label, tool_label


def render_config_page() -> None:
    st.subheader("Конфиг агента")
    spec: AgentSpec = st.session_state.current_agent_spec
    focus_field = st.session_state.get("focus_field")

    st.info(
        "Этот экран заполняется автоматически после общения в чате сборки. "
        "Здесь вы вручную уточняете итоговый конфиг перед тестированием."
    )
    if focus_field:
        st.warning(f"Нужно заполнить поле: {field_label(focus_field)}")
        st.session_state.focus_field = None

    spec.agent_name = st.text_input("Название агента", value=spec.agent_name or "")
    spec.agent_description = st.text_area(
        "Описание агента",
        value=spec.agent_description or "",
        height=120,
    )
    spec.target_user = st.text_input("Целевой пользователь", value=spec.target_user or "")
    spec.main_goal = st.text_area("Главная цель", value=spec.main_goal or "", height=100)
    st.markdown("### Модель")
    available_models = get_available_models()
    if spec.llm_config.model_name not in available_models:
        available_models = [spec.llm_config.model_name, *available_models]
    spec.llm_config.model_name = st.selectbox(
        "Модель Ollama",
        options=available_models,
        index=available_models.index(spec.llm_config.model_name),
    )
    spec.llm_config.base_url = st.text_input(
        "Адрес Ollama",
        value=spec.llm_config.base_url or get_default_base_url(),
    )
    spec.llm_config.temperature = st.slider(
        "Температура",
        min_value=0.0,
        max_value=1.0,
        value=float(spec.llm_config.temperature),
        step=0.1,
    )
    spec.response_format = st.selectbox(
        "Формат ответа",
        options=["free_text", "markdown", "json"],
        index=["free_text", "markdown", "json"].index(spec.response_format),
    )
    spec.system_prompt = st.text_area(
        "System prompt",
        value=spec.system_prompt or generate_system_prompt(spec),
        height=300,
    )

    st.markdown("### Инструменты")
    for idx, tool in enumerate(spec.tools):
        tool.enabled = st.checkbox(
            f"{tool_label(tool)} — {tool.description}",
            value=tool.enabled,
            key=f"tool_toggle_{idx}",
        )

    st.markdown("### Политика памяти")
    spec.memory_policy.enabled = st.checkbox("Включить память", value=spec.memory_policy.enabled)
    spec.memory_policy.type = st.selectbox(
        "Тип памяти",
        options=["none", "conversation", "summary", "vector"],
        index=["none", "conversation", "summary", "vector"].index(spec.memory_policy.type),
    )
    spec.memory_policy.description = st.text_input(
        "Описание памяти",
        value=spec.memory_policy.description or "",
    )

    st.markdown("### Guardrails")
    _edit_guardrails(spec)
    st.markdown("### Тест-кейсы")
    _edit_test_cases(spec)

    if st.button("Сохранить конфиг", type="primary"):
        st.session_state.current_agent_spec = spec
        save_agent(spec)
        st.success("Конфиг сохранён.")

    with st.expander("Предпросмотр JSON"):
        st.code(json.dumps(spec.model_dump(), ensure_ascii=False, indent=2), language="json")


def _edit_guardrails(spec: AgentSpec) -> None:
    if not spec.guardrails:
        spec.guardrails = [GuardrailSpec(name="default", rule="", severity="medium")]
    for idx, guardrail in enumerate(spec.guardrails):
        cols = st.columns([2, 4, 2])
        with cols[0]:
            guardrail.name = st.text_input(
                f"Название guardrail {idx + 1}",
                value=guardrail.name,
                key=f"guardrail_name_{idx}",
            )
        with cols[1]:
            guardrail.rule = st.text_input(
                f"Правило guardrail {idx + 1}",
                value=guardrail.rule,
                key=f"guardrail_rule_{idx}",
            )
        with cols[2]:
            guardrail.severity = st.selectbox(
                f"Severity {idx + 1}",
                options=["low", "medium", "high"],
                index=["low", "medium", "high"].index(guardrail.severity),
                key=f"guardrail_severity_{idx}",
            )
    if st.button("Добавить guardrail"):
        spec.guardrails.append(GuardrailSpec(name="new_guardrail", rule="", severity="medium"))


def _edit_test_cases(spec: AgentSpec) -> None:
    if not spec.test_cases:
        spec.test_cases = [
            TestCase(name="default_case", user_input="", expected_behavior="")
        ]
    for idx, case in enumerate(spec.test_cases):
        case.name = st.text_input(
            f"Название тест-кейса {idx + 1}",
            value=case.name,
            key=f"case_name_{idx}",
        )
        case.user_input = st.text_area(
            f"Вход пользователя {idx + 1}",
            value=case.user_input,
            key=f"case_input_{idx}",
        )
        case.expected_behavior = st.text_area(
            f"Ожидаемое поведение {idx + 1}",
            value=case.expected_behavior,
            key=f"case_expected_{idx}",
        )
    if st.button("Добавить тест-кейс"):
        spec.test_cases.append(TestCase(name="new_case", user_input="", expected_behavior=""))
