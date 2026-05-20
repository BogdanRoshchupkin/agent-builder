from __future__ import annotations

import logging

import streamlit as st

from models import AgentSpec, ModelConfig
from services.model_registry import get_available_models, get_default_base_url
from ui import (
    render_builder_page,
    render_config_page,
    render_playground_page,
    render_saved_agents_page,
)
from ui.display import PAGE_BUILDER, PAGE_CONFIG, PAGE_PLAYGROUND, PAGE_SAVED, PAGES
from ui.sidebar import render_sidebar

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)


def initialize_session_state() -> None:
    if "conversation_history" not in st.session_state:
        st.session_state.conversation_history = []
    if "builder_messages" not in st.session_state:
        st.session_state.builder_messages = [
            {
                "role": "assistant",
                "content": (
                    "Выберите тип агента: Text2SQL для баз данных или KnowledgeBase для документов. "
                    "После этого напишите требования своими словами, а я буду задавать по одному уточняющему вопросу."
                ),
            }
        ]
    if "last_builder_result" not in st.session_state:
        st.session_state.last_builder_result = None
    if "pending_builder_field" not in st.session_state:
        st.session_state.pending_builder_field = None
    if "scroll_builder_to_bottom" not in st.session_state:
        st.session_state.scroll_builder_to_bottom = False
    if "playground_messages" not in st.session_state:
        st.session_state.playground_messages = []
    if "selected_agent_id" not in st.session_state:
        st.session_state.selected_agent_id = None
    if "last_trace" not in st.session_state:
        st.session_state.last_trace = None
    if "last_git_publish_result" not in st.session_state:
        st.session_state.last_git_publish_result = None
    if "current_page" not in st.session_state:
        st.session_state.current_page = PAGE_BUILDER
    if "focus_field" not in st.session_state:
        st.session_state.focus_field = None
    if "current_agent_spec" not in st.session_state:
        default_models = get_available_models()
        st.session_state.current_agent_spec = AgentSpec(
            llm_config=ModelConfig(
                model_name=default_models[0],
                base_url=get_default_base_url(),
            ),
        )


def inject_styles() -> None:
    st.markdown(
        """
        <style>
        :root {
          --c-shadow: #081211;
          --c-deep-forest: #0A261D;
          --c-bog: #113D23;
          --c-emerald-dark: #125C2F;
          --c-croc-main: #1C8139;
          --c-croc-bright: #25B24C;
          --c-neon: #41E66C;
          --c-mint: #5DEEC9;
          --c-turquoise: #29C9BD;
          --c-dark-turquoise: #075358;
          --c-blue-text: #1E84B7;
          --c-glow: #84FFE4;
          --c-metal: #4C6456;
          --c-pale-mint: #B9DAC9;
        }
        .stApp {
          background:
            radial-gradient(circle at top right, rgba(65, 230, 108, 0.12), transparent 28%),
            radial-gradient(circle at bottom left, rgba(41, 201, 189, 0.16), transparent 24%),
            linear-gradient(180deg, var(--c-shadow), var(--c-deep-forest) 40%, #06100d 100%);
          color: #EAFBF1;
        }
        [data-testid="stSidebar"] {
          background: linear-gradient(180deg, rgba(10, 38, 29, 0.96), rgba(7, 83, 88, 0.88));
          border-right: 1px solid rgba(132, 255, 228, 0.18);
        }
        [data-testid="stHeader"] {
          background: rgba(8, 18, 17, 0.85);
        }
        .stButton > button, .stDownloadButton > button {
          background: linear-gradient(135deg, var(--c-croc-main), var(--c-neon));
          color: #04110c;
          border: 0;
          border-radius: 14px;
          font-weight: 700;
        }
        .stTextInput input, .stTextArea textarea, .stSelectbox div[data-baseweb="select"] > div {
          background: rgba(7, 83, 88, 0.22);
          color: #EAFBF1;
          border-color: rgba(132, 255, 228, 0.25);
        }
        .stTabs [data-baseweb="tab-list"] {
          gap: 0.5rem;
        }
        .stTabs [data-baseweb="tab"] {
          background: rgba(18, 92, 47, 0.35);
          border-radius: 999px;
          padding: 0.5rem 1rem;
        }
        .stTabs [aria-selected="true"] {
          background: linear-gradient(135deg, var(--c-emerald-dark), var(--c-turquoise));
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def main() -> None:
    st.set_page_config(
        page_title="Agent Builder MVP",
        page_icon="AI",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    initialize_session_state()
    inject_styles()

    st.title("Agent Builder MVP")
    render_sidebar(st.session_state.current_agent_spec)

    page = st.radio(
        "Навигация",
        options=PAGES,
        key="current_page",
        horizontal=True,
        label_visibility="collapsed",
    )

    if page == PAGE_BUILDER:
        render_builder_page()
    elif page == PAGE_CONFIG:
        render_config_page()
    elif page == PAGE_PLAYGROUND:
        render_playground_page()
    else:
        render_saved_agents_page()


if __name__ == "__main__":
    main()
