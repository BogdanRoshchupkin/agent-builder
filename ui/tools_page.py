from __future__ import annotations

import json

import streamlit as st

from models import ToolSpec
from services.tool_registry import load_tools, save_tools
from ui.display import tool_label


def render_tools_page() -> None:
    st.subheader("Реестр инструментов")
    tools = load_tools()
    updated_tools: list[ToolSpec] = []
    for idx, tool in enumerate(tools):
        with st.expander(tool_label(tool), expanded=idx == 0):
            tool.description = st.text_area(
                "Описание",
                value=tool.description,
                key=f"tool_description_{idx}",
            )
            tool.enabled = st.checkbox(
                "Включён по умолчанию",
                value=tool.enabled,
                key=f"tool_enabled_{idx}",
            )
            tool.mock_result = st.text_area(
                "Mock-результат",
                value=tool.mock_result or "",
                key=f"tool_mock_result_{idx}",
            )
            raw_schema = st.text_area(
                "Входная схема (JSON)",
                value=json.dumps(tool.input_schema, ensure_ascii=False, indent=2),
                key=f"tool_input_schema_{idx}",
                height=120,
            )
            try:
                tool.input_schema = json.loads(raw_schema) if raw_schema.strip() else {}
            except json.JSONDecodeError:
                st.error(f"Некорректный JSON schema для {tool.name}")
            updated_tools.append(tool)
    if st.button("Сохранить реестр", type="primary"):
        save_tools(updated_tools)
        st.session_state.current_agent_spec.tools = updated_tools
        st.success("Реестр инструментов сохранён.")
