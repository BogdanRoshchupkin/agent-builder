from __future__ import annotations

import streamlit as st

from services.agent_runner import run_agent
from services.storage import list_agents, load_agent


def render_playground_page() -> None:
    st.subheader("Песочница агента")
    saved_agents = list_agents()
    options = {item["agent_name"]: item["agent_id"] for item in saved_agents}
    selected_name = st.selectbox(
        "Выберите агента",
        options=["Текущий черновик"] + list(options.keys()),
    )
    if selected_name != "Текущий черновик":
        st.session_state.current_agent_spec = load_agent(options[selected_name])

    current_spec = st.session_state.current_agent_spec
    st.caption(
        f"Активная модель: `{current_spec.llm_config.model_name}` | endpoint: `{current_spec.llm_config.base_url}`"
    )

    for message in st.session_state.playground_messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    user_input = st.chat_input("Отправьте тестовый запрос агенту")
    if user_input:
        st.session_state.playground_messages.append({"role": "user", "content": user_input})
        with st.chat_message("user"):
            st.markdown(user_input)
        answer, trace = run_agent(current_spec, user_input)
        st.session_state.playground_messages.append({"role": "assistant", "content": answer})
        st.session_state.last_trace = trace
        with st.chat_message("assistant"):
            st.markdown(answer)
        if trace.get("Режим LLM") != "live_ollama":
            st.error(
                "Модель Ollama не ответила, поэтому был использован fallback-ответ. "
                f"Причина: {trace.get('Ошибка LLM') or 'неизвестно'}"
            )
        else:
            st.success(f"Ответ получен от модели `{trace.get('Модель LLM')}` через Ollama.")

    with st.expander("Трассировка выполнения", expanded=bool(st.session_state.last_trace)):
        if st.session_state.last_trace:
            st.json(st.session_state.last_trace)
        else:
            st.caption("Трассировки пока нет.")
