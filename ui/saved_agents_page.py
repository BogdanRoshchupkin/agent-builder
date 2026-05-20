from __future__ import annotations

import io
import zipfile

import streamlit as st

from services.git_publisher import publish_agent_to_git
from services.storage import (
    delete_agent,
    export_agent_json,
    export_agent_package,
    export_agent_yaml,
    list_agents,
    load_agent,
    read_agent_memory,
    save_agent,
    save_agent_memory,
    write_agent_readme,
)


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
            agent_type = agent.get("agent_type") or "text2sql"
            if agent_type == "generic":
                agent_type = "text2sql"
            st.write(f"Тип: `{agent_type}` | готовность: `{int(agent.get('readiness_score', 0) * 100)}%`")
            readme = agent.get("readme") or "README пока не создан. Откройте и сохраните агента, чтобы обновить карточку."
            with st.expander("README summary", expanded=True):
                st.markdown(readme)
            cols = st.columns(7)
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
                full_agent = load_agent(agent["agent_id"])
                st.download_button(
                    "Package",
                    _package_zip_bytes(full_agent),
                    file_name=f"{agent['agent_name'].replace(' ', '_').lower()}_package.zip",
                    mime="application/zip",
                    key=f"download_package_{agent['agent_id']}",
                )
            with cols[4]:
                if st.button("Обновить README", key=f"refresh_readme_{agent['agent_id']}"):
                    full_agent = load_agent(agent["agent_id"])
                    write_agent_readme(full_agent)
                    st.success("README обновлён.")
                    st.rerun()
            with cols[5]:
                full_agent = load_agent(agent["agent_id"])
                if st.button("Commit", key=f"git_commit_{agent['agent_id']}"):
                    publish_result = publish_agent_to_git(full_agent)
                    if publish_result.success:
                        if publish_result.skipped:
                            st.info(publish_result.message)
                        else:
                            suffix = f" `{publish_result.commit_hash}`" if publish_result.commit_hash else ""
                            st.success(f"{publish_result.message}{suffix}")
                        st.caption(f"Package: {publish_result.package_dir}")
                    else:
                        st.error(f"Git publish failed: {publish_result.message}")
            with cols[6]:
                if st.button("Удалить", key=f"delete_{agent['agent_id']}"):
                    delete_agent(agent["agent_id"])
                    st.rerun()
            full_agent = load_agent(agent["agent_id"])
            with st.expander("Перезаписываемая память"):
                memory_key = f"agent_memory_{agent['agent_id']}"
                if memory_key not in st.session_state:
                    st.session_state[memory_key] = read_agent_memory(agent["agent_id"])
                memory_text = st.text_area(
                    "Память пользователя/сборки",
                    key=memory_key,
                    height=220,
                    help="Это безопасная память вокруг конфига. Она не меняет код и runtime.",
                )
                mem_cols = st.columns(2)
                with mem_cols[0]:
                    if st.button("Сохранить память", key=f"save_memory_{agent['agent_id']}"):
                        save_agent_memory(agent["agent_id"], memory_text)
                        st.success("Память сохранена.")
                with mem_cols[1]:
                    if st.button("Перезаписать из конфига", key=f"rewrite_memory_{agent['agent_id']}"):
                        save_agent(full_agent)
                        st.session_state[memory_key] = read_agent_memory(agent["agent_id"])
                        st.success("Память перезаписана из текущего конфига.")
                        st.rerun()


def _package_zip_bytes(agent) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path, content in export_agent_package(agent).items():
            archive.writestr(path, content)
    return buffer.getvalue()
