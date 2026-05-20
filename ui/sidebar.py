from __future__ import annotations

import streamlit as st

from models import AgentSpec
from services.builder_agent import compute_readiness
from ui.display import PAGE_CONFIG, PAGE_PLAYGROUND, field_label


def render_sidebar(agent_spec: AgentSpec) -> None:
    readiness_score, missing_fields = compute_readiness(agent_spec)
    st.sidebar.markdown("### Сводка агента")
    st.sidebar.caption("Название агента")
    st.sidebar.write(agent_spec.agent_name or "Без названия")
    st.sidebar.caption("Название редактируется в разделе конфигурации, чтобы не было рассинхрона форм.")
    st.sidebar.progress(readiness_score, text=f"Готовность: {int(readiness_score * 100)}%")
    st.sidebar.caption(_readiness_label(readiness_score))
    st.sidebar.markdown("**Что ещё нужно заполнить**")
    if missing_fields:
        for field in missing_fields:
            if st.sidebar.button(field_label(field), key=f"missing_field_{field}", use_container_width=True):
                st.session_state.current_page = PAGE_CONFIG
                st.session_state.focus_field = field
                st.rerun()
    else:
        st.sidebar.success("Конфиг готов к тесту.")
        if st.sidebar.button("Открыть песочницу", use_container_width=True):
            st.session_state.current_page = PAGE_PLAYGROUND
            st.rerun()

    st.sidebar.markdown("**Runtime**")
    st.sidebar.write("Text2SQL" if agent_spec.agent_type == "text2sql" else "KnowledgeBase")
    st.sidebar.markdown("**Формат ответа**")
    st.sidebar.write(agent_spec.response_format)
    st.sidebar.markdown("**Модель**")
    st.sidebar.write(agent_spec.llm_config.model_name)


def _readiness_label(score: float) -> str:
    if score < 0.4:
        return "Черновик"
    if score < 0.8:
        return "Нужны уточнения"
    return "Можно тестировать"
