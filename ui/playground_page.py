from __future__ import annotations

import streamlit as st

from services.agent_runner import run_agent
from services.storage import list_agents, load_agent


def render_playground_page() -> None:
    st.subheader("Песочница агента")
    saved_agents = list_agents()
    labels = ["Текущий черновик"]
    options: dict[str, str] = {}
    for item in saved_agents:
        label = f"{item['agent_name']} · {item['agent_type']} · {item['agent_id'][:8]}"
        labels.append(label)
        options[label] = item["agent_id"]
    selected_id = st.session_state.get("selected_agent_id")
    default_index = 0
    if selected_id:
        for index, label in enumerate(labels):
            if options.get(label) == selected_id:
                default_index = index
                break
    selected_name = st.selectbox(
        "Выберите агента",
        options=labels,
        index=default_index,
    )
    if selected_name != "Текущий черновик":
        st.session_state.current_agent_spec = load_agent(options[selected_name])
        st.session_state.selected_agent_id = options[selected_name]

    current_spec = st.session_state.current_agent_spec
    st.caption(
        f"Активная модель: `{current_spec.llm_config.model_name}` | endpoint: `{current_spec.llm_config.base_url}`"
    )
    if current_spec.agent_type == "text2sql":
        st.info(
            "Песочница сейчас не подключается к базе данных: она отправляет конфиг в Ollama "
            "и проверяет, какой SQL/ответ сгенерирует агент. SQL не исполняется."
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
            generated_sql = trace.get("SQL запрос")
            if current_spec.agent_type == "text2sql" and generated_sql:
                st.markdown("**SQL, который агент предложил бы отправить в базу:**")
                st.code(generated_sql, language="sql")
                st.caption(
                    "Можно скопировать этот SQL и написать следующим сообщением, что именно в нём нужно исправить."
                )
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
