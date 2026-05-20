from __future__ import annotations

import os

import streamlit as st

from models import AgentSpec, KnowledgeBaseConfig, Text2SQLConfig
from services.builder_agent import run_builder_agent
from services.git_publisher import publish_agent_to_git
from services.prompt_generator import generate_system_prompt
from services.storage import (
    agent_mvp_dump,
    export_agent_json,
    export_agent_yaml,
    save_agent,
    save_config_version,
    write_agent_readme,
)
from ui.display import PAGE_CONFIG, PAGE_PLAYGROUND


def render_builder_page() -> None:
    st.subheader("Сборка агента")
    tabs = st.tabs(["Чат сборки", "Текущая спецификация", "Сгенерированный prompt"])

    with tabs[0]:
        _agent_type_selector()
        _render_builder_status()
        for message in st.session_state.builder_messages:
            with st.chat_message(message["role"]):
                st.markdown(message["content"])
        if st.session_state.get("scroll_builder_to_bottom"):
            _scroll_to_bottom()
            st.session_state.scroll_builder_to_bottom = False

        user_input = st.chat_input("Опишите требования или ответьте на уточняющий вопрос")
        if user_input:
            _process_builder_input(user_input)

    with tabs[1]:
        _render_spec_summary(st.session_state.current_agent_spec)

    with tabs[2]:
        spec: AgentSpec = st.session_state.current_agent_spec
        prompt = spec.system_prompt or generate_system_prompt(spec)
        st.code(prompt, language="markdown")

    _builder_actions()


def _agent_type_selector() -> None:
    spec: AgentSpec = st.session_state.current_agent_spec
    options = ["text2sql", "knowledge_base"]
    if spec.agent_type not in options:
        spec.agent_type = "text2sql"
    selected = st.radio(
        "Тип агента",
        options=options,
        index=options.index(spec.agent_type),
        format_func=lambda value: "Text2SQL: вопросы к базе данных" if value == "text2sql" else "KnowledgeBase: ответы по документам",
        horizontal=True,
        key="builder_agent_type",
    )
    if selected != spec.agent_type:
        spec.agent_type = selected
        if selected == "text2sql" and spec.text2sql_config is None:
            spec.text2sql_config = Text2SQLConfig()
        if selected == "knowledge_base" and spec.knowledge_base_config is None:
            spec.knowledge_base_config = KnowledgeBaseConfig()
        st.session_state.current_agent_spec = spec
        st.session_state.last_builder_result = None
        st.session_state.pending_builder_field = None
        st.rerun()


def _render_builder_status() -> None:
    result = st.session_state.get("last_builder_result")
    if not result:
        return
    if result["builder_mode"] == "llm_structured":
        st.success("Последний шаг: LLM реально вызвана через Ollama и вернула structured JSON patch.")
    elif result["builder_mode"] == "llm_structured_fallback":
        st.warning("Последний шаг: LLM не дала usable JSON patch, поэтому сработал локальный fallback.")
        if result.get("builder_error"):
            st.caption(f"Диагностика: {result['builder_error']}")
    else:
        st.info("Последний шаг: использована локальная эвристика без LLM.")


def _render_spec_summary(spec: AgentSpec) -> None:
    readiness = spec.readiness
    runtime_label = "Text2SQL" if spec.agent_type == "text2sql" else "KnowledgeBase"
    cols = st.columns(4)
    cols[0].metric("Тип", runtime_label)
    cols[1].metric("Готовность", f"{int(readiness.score * 100)}%")
    cols[2].metric("Модель", spec.llm_config.model_name)
    cols[3].metric("Статус", spec.status)

    st.markdown("#### Основное")
    st.write(f"**Название:** {spec.agent_name or 'не указано'}")
    st.write(f"**Пользователь:** {spec.target_user or 'не указан'}")
    st.write(f"**Цель:** {spec.main_goal or 'не указана'}")

    if spec.agent_type == "text2sql" and spec.text2sql_config:
        cfg = spec.text2sql_config
        st.markdown("#### Text2SQL")
        st.write(f"**Отдел:** {cfg.department or 'не указан'}")
        st.write(f"**СУБД:** {cfg.database.dialect or 'не указана'}")
        st.write(f"**Таблицы:** {', '.join(cfg.database.allowed_tables) or 'не указаны'}")
        st.write(f"**PII:** {cfg.security.pii_policy or 'не указана'}")
    elif spec.knowledge_base_config:
        cfg = spec.knowledge_base_config
        st.markdown("#### KnowledgeBase")
        st.write(f"**Источники:** {', '.join(cfg.sources) or 'не указаны'}")
        st.write(f"**Поиск:** {cfg.retrieval_mode or 'не указан'}")
        st.write(f"**Цитирование:** {cfg.citation_policy or 'не указано'}")

    missing = [*readiness.blocking_missing, *readiness.recommended_missing]
    if missing:
        st.markdown("#### Нужно дозаполнить")
        st.write(", ".join(missing))

    with st.expander("JSON draft"):
        st.json(agent_mvp_dump(spec))


def _process_builder_input(user_input: str) -> None:
    st.session_state.builder_messages.append({"role": "user", "content": user_input})
    st.session_state.conversation_history = st.session_state.builder_messages
    with st.chat_message("user"):
        st.markdown(user_input)

    with st.spinner("Модель обновляет конфиг..."):
        result = run_builder_agent(
            st.session_state.builder_messages,
            st.session_state.current_agent_spec,
            pending_field=st.session_state.get("pending_builder_field"),
        )
    if result.next_action == "ready":
        agent_id = save_agent(result.updated_spec)
        write_agent_readme(result.updated_spec, st.session_state.builder_messages)
        st.session_state.selected_agent_id = agent_id
        if os.getenv("AGENT_CONFIG_AUTO_COMMIT", "false").lower() in {"1", "true", "yes", "on"}:
            st.session_state.last_git_publish_result = publish_agent_to_git(result.updated_spec)

    st.session_state.current_agent_spec = result.updated_spec
    st.session_state.last_builder_result = {
        "builder_mode": result.builder_mode,
        "builder_error": result.builder_error,
        "readiness_score": result.readiness_score,
        "missing_fields": result.missing_fields,
        "spec_patch": result.spec_patch,
    }
    st.session_state.pending_builder_field = result.pending_field
    st.session_state.builder_messages.append(
        {"role": "assistant", "content": result.assistant_message}
    )
    st.session_state.conversation_history = st.session_state.builder_messages
    save_config_version(
        result.updated_spec,
        messages=st.session_state.builder_messages,
        source_message=user_input,
        summary=f"Builder update via {result.builder_mode}",
    )
    with st.chat_message("assistant"):
        st.markdown(result.assistant_message)
    st.session_state.scroll_builder_to_bottom = True
    if result.next_action == "ready":
        st.success("Агент собран и сохранён. Теперь можно открыть конфиг или перейти в песочницу.")
        publish_result = st.session_state.get("last_git_publish_result")
        if publish_result:
            if publish_result.success:
                st.info(f"Git publish: {publish_result.message}")
            else:
                st.warning(f"Git publish failed: {publish_result.message}")
    st.rerun()


def _scroll_to_bottom() -> None:
    st.markdown(
        """
        <div id="builder-chat-bottom"></div>
        <script>
        const marker = window.parent.document.getElementById("builder-chat-bottom");
        if (marker) {
          marker.scrollIntoView({behavior: "smooth", block: "end"});
        }
        </script>
        """,
        unsafe_allow_html=True,
    )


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
