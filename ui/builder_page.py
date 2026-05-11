from __future__ import annotations

import streamlit as st

from models import AgentSpec
from services.builder_agent import run_builder_agent
from services.prompt_generator import generate_system_prompt
from services.storage import export_agent_json, export_agent_yaml, save_agent
from ui.display import PAGE_CONFIG, PAGE_PLAYGROUND


def render_builder_page() -> None:
    st.subheader("Сборка агента")
    with st.expander("Как пользоваться", expanded=True):
        st.markdown(
            "1. Опишите агента в чате свободным текстом.\n"
            "2. После каждого сообщения конфиг справа и в разделе конфигурации обновляется автоматически.\n"
            "3. Если не хватает полей, используйте подсказки в sidebar или откройте конфиг вручную.\n"
            "4. После генерации prompt переходите в песочницу и тестируйте ответ модели."
        )
    st.caption("Диалог и ручной конфиг работают вместе: можно сначала говорить с builder, а потом точечно править поля руками.")
    tabs = st.tabs(["Чат сборки", "Текущая спецификация", "Сгенерированный prompt"])

    with tabs[0]:
        for message in st.session_state.builder_messages:
            with st.chat_message(message["role"]):
                st.markdown(message["content"])

        user_input = st.chat_input("Опишите агента или ответьте на уточняющие вопросы")
        if user_input:
            st.session_state.builder_messages.append({"role": "user", "content": user_input})
            st.session_state.conversation_history = st.session_state.builder_messages
            with st.chat_message("user"):
                st.markdown(user_input)

            result = run_builder_agent(
                st.session_state.builder_messages,
                st.session_state.current_agent_spec,
            )
            st.session_state.current_agent_spec = result.updated_spec
            st.session_state.builder_messages.append(
                {"role": "assistant", "content": result.assistant_message}
            )
            with st.chat_message("assistant"):
                st.markdown(result.assistant_message)
            if result.next_action == "ready":
                st.success("Черновик собран. Теперь можно открыть конфиг или перейти в песочницу.")

    with tabs[1]:
        st.json(st.session_state.current_agent_spec.model_dump())

    with tabs[2]:
        spec: AgentSpec = st.session_state.current_agent_spec
        prompt = spec.system_prompt or generate_system_prompt(spec)
        st.code(prompt, language="markdown")

    _builder_actions()


def _builder_actions() -> None:
    spec: AgentSpec = st.session_state.current_agent_spec
    action_cols = st.columns(6)
    with action_cols[0]:
        if st.button("Сгенерировать конфиг", use_container_width=True):
            spec.system_prompt = generate_system_prompt(spec)
            st.session_state.current_agent_spec = spec
            st.success("System prompt обновлён.")
    with action_cols[1]:
        if st.button("Сохранить агента", use_container_width=True):
            if not spec.agent_name:
                spec.agent_name = "Без названия"
            agent_id = save_agent(spec)
            st.session_state.selected_agent_id = agent_id
            st.success(f"Агент сохранён: {agent_id}")
    with action_cols[2]:
        st.download_button(
            "Скачать JSON",
            export_agent_json(spec),
            file_name=f"{(spec.agent_name or 'agent').replace(' ', '_').lower()}.json",
            mime="application/json",
            use_container_width=True,
        )
    with action_cols[3]:
        st.download_button(
            "Скачать YAML",
            export_agent_yaml(spec),
            file_name=f"{(spec.agent_name or 'agent').replace(' ', '_').lower()}.yaml",
            mime="text/yaml",
            use_container_width=True,
        )
    with action_cols[4]:
        if st.button("Открыть конфиг", use_container_width=True):
            st.session_state.current_page = PAGE_CONFIG
            st.rerun()
    with action_cols[5]:
        if st.button("Открыть песочницу", use_container_width=True):
            st.session_state.current_page = PAGE_PLAYGROUND
            st.rerun()
