from __future__ import annotations

import streamlit as st

from services.storage import delete_agent, export_agent_json, export_agent_yaml, list_agents, load_agent


def render_saved_agents_page() -> None:
    st.subheader("Сохранённые агенты")
    agents = list_agents()
    if not agents:
        st.info("Сохранённых агентов пока нет.")
        return

    for agent in agents:
        with st.container(border=True):
            st.markdown(f"**{agent['agent_name']}**")
            st.caption(agent["description"] or "Описание отсутствует")
            st.write(f"Статус: `{agent['status']}`")
            cols = st.columns(4)
            with cols[0]:
                if st.button("Открыть", key=f"open_{agent['agent_id']}"):
                    st.session_state.current_agent_spec = load_agent(agent["agent_id"])
                    st.session_state.selected_agent_id = agent["agent_id"]
                    st.success("Агент загружен в текущую сессию.")
            with cols[1]:
                full_agent = load_agent(agent["agent_id"])
                st.download_button(
                    "JSON",
                    export_agent_json(full_agent),
                    file_name=f"{agent['agent_name'].replace(' ', '_').lower()}.json",
                    mime="application/json",
                    key=f"download_json_{agent['agent_id']}",
                )
            with cols[2]:
                full_agent = load_agent(agent["agent_id"])
                st.download_button(
                    "YAML",
                    export_agent_yaml(full_agent),
                    file_name=f"{agent['agent_name'].replace(' ', '_').lower()}.yaml",
                    mime="text/yaml",
                    key=f"download_yaml_{agent['agent_id']}",
                )
            with cols[3]:
                if st.button("Удалить", key=f"delete_{agent['agent_id']}"):
                    delete_agent(agent["agent_id"])
                    st.rerun()
