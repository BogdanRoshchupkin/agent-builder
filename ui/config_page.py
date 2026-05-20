from __future__ import annotations

import json

import streamlit as st

from models import AgentSpec, KnowledgeBaseConfig, SQLExample, Text2SQLConfig
from services.builder_agent import compute_readiness_report
from services.prompt_generator import generate_system_prompt
from services.storage import agent_mvp_dump, save_agent
from ui.display import field_label

TEXT2SQL_GLOSSARY_EXAMPLE = {
    "выручка": "sum(order_amount - discount) по оплаченным заказам",
    "активный_клиент": "клиент с минимум одним оплаченным заказом за последние 90 дней",
}
TEXT2SQL_EXAMPLES_EXAMPLE = [
    {
        "question": "Покажи выручку по месяцам за 2025 год",
        "expected_sql": (
            "SELECT date_trunc('month', paid_at) AS month, "
            "sum(order_amount - discount) AS revenue "
            "FROM sales.orders "
            "WHERE paid_at >= '2025-01-01' AND paid_at < '2026-01-01' "
            "GROUP BY 1 ORDER BY 1;"
        ),
    },
    {
        "question": "Сколько активных клиентов было в прошлом месяце?",
        "expected_sql": (
            "SELECT count(DISTINCT customer_id) AS active_clients "
            "FROM sales.orders "
            "WHERE status = 'paid' AND paid_at >= date_trunc('month', current_date) - interval '1 month' "
            "AND paid_at < date_trunc('month', current_date);"
        ),
    },
]
KB_CHUNKING_EXAMPLE = {
    "chunk_size": 800,
    "chunk_overlap": 120,
    "split_by": "section",
}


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

    agent_type_options = ["text2sql", "knowledge_base"]
    if spec.agent_type not in agent_type_options:
        spec.agent_type = "text2sql"
    spec.agent_type = st.selectbox(
        "Тип агента",
        options=agent_type_options,
        index=agent_type_options.index(spec.agent_type),
        format_func=lambda value: "Text2SQL" if value == "text2sql" else "KnowledgeBase",
        key="config_agent_type",
    )
    if spec.agent_type == "text2sql" and spec.text2sql_config is None:
        spec.text2sql_config = Text2SQLConfig()
    if spec.agent_type == "knowledge_base" and spec.knowledge_base_config is None:
        spec.knowledge_base_config = KnowledgeBaseConfig()

    spec.agent_name = st.text_input("Название агента", value=spec.agent_name or "", key="config_agent_name")
    spec.agent_description = st.text_area(
        "Описание агента",
        value=spec.agent_description or "",
        height=120,
        key="config_agent_description",
    )
    spec.target_user = st.text_input("Целевой пользователь", value=spec.target_user or "", key="config_target_user")
    spec.main_goal = st.text_area("Главная цель", value=spec.main_goal or "", height=100, key="config_main_goal")
    spec.response_format = st.selectbox(
        "Формат ответа",
        options=["free_text", "markdown", "json"],
        index=["free_text", "markdown", "json"].index(spec.response_format),
        key="config_response_format",
    )
    spec.system_prompt = st.text_area(
        "System prompt",
        value=spec.system_prompt or generate_system_prompt(spec),
        height=300,
        key="config_system_prompt",
    )
    if spec.agent_type == "text2sql":
        _edit_text2sql_config(spec)
    elif spec.agent_type == "knowledge_base":
        _edit_knowledge_base_config(spec)
    spec.readiness = compute_readiness_report(spec)
    if spec.agent_type in {"text2sql", "knowledge_base"}:
        _render_interview_status(spec)

    if st.button("Сохранить конфиг", type="primary"):
        spec.readiness = compute_readiness_report(spec)
        st.session_state.current_agent_spec = spec
        save_agent(spec)
        st.success("Конфиг сохранён.")

    with st.expander("Предпросмотр JSON"):
        st.code(json.dumps(agent_mvp_dump(spec), ensure_ascii=False, indent=2), language="json")
    st.session_state.current_agent_spec = spec


def _json_state_key(key: str) -> str:
    return f"{key}_source"


def _sync_json_editor(key: str, value: object) -> None:
    rendered = json.dumps(value, ensure_ascii=False, indent=2) if value else ""
    source_key = _json_state_key(key)
    if st.session_state.get(source_key) != rendered:
        st.session_state[key] = rendered
        st.session_state[source_key] = rendered


def _json_example(label: str, example: object, key: str) -> None:
    st.caption("Пример формата. Можно вставить и отредактировать под свой отдел:")
    st.code(json.dumps(example, ensure_ascii=False, indent=2), language="json")
    if st.button(label, key=f"{key}_insert_example"):
        rendered = json.dumps(example, ensure_ascii=False, indent=2)
        st.session_state[key] = rendered
        st.session_state[_json_state_key(key)] = rendered
        st.rerun()


def _edit_text2sql_config(spec: AgentSpec) -> None:
    config = spec.text2sql_config or Text2SQLConfig()
    st.markdown("### InterviewFlow: Text2SQL")

    with st.expander("1. Контекст отдела", expanded=True):
        config.department = st.text_input("Отдел / команда", value=config.department or "", key="text2sql_department")

    with st.expander("2. Доступ к данным", expanded=True):
        dialect_options = [None, "postgres", "mysql", "sqlite", "mssql", "bigquery", "snowflake"]
        config.database.dialect = st.selectbox(
            "СУБД",
            options=dialect_options,
            index=dialect_options.index(config.database.dialect),
            key="text2sql_dialect",
        )
        allowed_tables_raw = st.text_area(
            "Разрешённые таблицы",
            value="\n".join(config.database.allowed_tables),
            help="Одна таблица на строку, например sales.orders",
            key="text2sql_allowed_tables",
        )
        config.database.allowed_tables = [line.strip() for line in allowed_tables_raw.splitlines() if line.strip()]
        allowed_schemas_raw = st.text_input(
            "Разрешённые схемы",
            value=", ".join(config.database.allowed_schemas),
            key="text2sql_allowed_schemas",
        )
        config.database.allowed_schemas = [item.strip() for item in allowed_schemas_raw.split(",") if item.strip()]
        forbidden_tables_raw = st.text_input(
            "Запрещённые таблицы",
            value=", ".join(config.database.forbidden_tables),
            key="text2sql_forbidden_tables",
        )
        config.database.forbidden_tables = [item.strip() for item in forbidden_tables_raw.split(",") if item.strip()]

    with st.expander("3. Безопасность и лимиты", expanded=True):
        config.security.select_only = st.checkbox(
            "Только SELECT",
            value=config.security.select_only,
            key="text2sql_select_only",
        )
        pii_options = [None, "deny", "mask", "allow", "needs_review"]
        config.security.pii_policy = st.selectbox(
            "PII policy",
            options=pii_options,
            index=pii_options.index(config.security.pii_policy),
            key="text2sql_pii_policy",
        )
        config.security.max_rows = st.number_input(
            "Max rows",
            min_value=1,
            max_value=100000,
            value=int(config.security.max_rows),
            step=10,
            key="text2sql_max_rows",
        )
        st.caption(
            "Allowed SQL operations: "
            + ", ".join(config.security.allowed_sql_operations)
            + " · Forbidden: "
            + ", ".join(config.security.forbidden_sql_operations)
        )

    with st.expander("4. Бизнес-глоссарий", expanded=not bool(config.business_glossary)):
        glossary_key = "text2sql_business_glossary_json"
        _sync_json_editor(glossary_key, config.business_glossary)
        _json_example("Вставить пример глоссария", TEXT2SQL_GLOSSARY_EXAMPLE, glossary_key)
        glossary_raw = st.text_area(
            "Глоссарий в JSON: термин -> определение",
            height=140,
            key=glossary_key,
            placeholder='{"выручка": "sum(order_amount - discount) по оплаченным заказам"}',
        )
        try:
            parsed_glossary = json.loads(glossary_raw) if glossary_raw.strip() else {}
            if isinstance(parsed_glossary, dict):
                config.business_glossary = {str(k): str(v) for k, v in parsed_glossary.items()}
            else:
                st.error("Бизнес-глоссарий должен быть JSON object.")
        except json.JSONDecodeError as exc:
            st.error(f"Некорректный JSON глоссария: {exc}")

    with st.expander("5. Примеры и golden SQL", expanded=not bool(config.examples)):
        examples_key = "text2sql_examples_json"
        _sync_json_editor(examples_key, [item.model_dump() for item in config.examples])
        _json_example("Вставить пример golden SQL", TEXT2SQL_EXAMPLES_EXAMPLE, examples_key)
        examples_raw = st.text_area(
            "Примеры в JSON list: question / expected_sql",
            height=180,
            key=examples_key,
            placeholder='[{"question": "Покажи выручку за месяц", "expected_sql": "SELECT ..."}]',
        )
        try:
            parsed_examples = json.loads(examples_raw) if examples_raw.strip() else []
            if isinstance(parsed_examples, list):
                config.examples = [SQLExample.model_validate(item) for item in parsed_examples]
            else:
                st.error("Примеры должны быть JSON list.")
        except Exception as exc:  # noqa: BLE001
            st.error(f"Некорректные examples: {exc}")
    spec.text2sql_config = config


def _edit_knowledge_base_config(spec: AgentSpec) -> None:
    config = spec.knowledge_base_config or KnowledgeBaseConfig()
    st.markdown("### Knowledge Base runtime config")
    sources_raw = st.text_area("Источники знаний", value="\n".join(config.sources), key="kb_sources")
    config.sources = [line.strip() for line in sources_raw.splitlines() if line.strip()]
    allowed_sources_raw = st.text_area(
        "Разрешённые источники",
        value="\n".join(config.allowed_sources),
        key="kb_allowed_sources",
    )
    config.allowed_sources = [line.strip() for line in allowed_sources_raw.splitlines() if line.strip()]
    forbidden_sources_raw = st.text_area(
        "Запрещённые источники",
        value="\n".join(config.forbidden_sources),
        key="kb_forbidden_sources",
    )
    config.forbidden_sources = [line.strip() for line in forbidden_sources_raw.splitlines() if line.strip()]
    mode_options = [None, "keyword", "semantic", "hybrid"]
    config.retrieval_mode = st.selectbox(
        "Режим поиска",
        options=mode_options,
        index=mode_options.index(config.retrieval_mode),
        key="kb_retrieval_mode",
    )
    citation_options = [None, "required", "optional", "none"]
    config.citation_policy = st.selectbox(
        "Правило цитирования",
        options=citation_options,
        index=citation_options.index(config.citation_policy),
        key="kb_citation_policy",
    )
    config.fallback_policy = st.text_area(
        "Fallback policy",
        value=config.fallback_policy or "",
        key="kb_fallback_policy",
    )
    config.retrieval.top_k = st.number_input(
        "Top K",
        min_value=1,
        max_value=100,
        value=int(config.retrieval.top_k),
        key="kb_top_k",
    )
    config.retrieval.vector_search = st.checkbox(
        "Vector search",
        value=config.retrieval.vector_search,
        key="kb_vector_search",
    )
    config.retrieval.keyword_search = st.checkbox(
        "Keyword search",
        value=config.retrieval.keyword_search,
        key="kb_keyword_search",
    )
    config.retrieval.reranker = st.checkbox("Reranker", value=config.retrieval.reranker, key="kb_reranker")
    chunking_key = "kb_chunking_json"
    _sync_json_editor(chunking_key, config.chunking)
    _json_example("Вставить пример chunking", KB_CHUNKING_EXAMPLE, chunking_key)
    chunking_raw = st.text_area(
        "Chunking config (JSON)",
        height=120,
        key=chunking_key,
        placeholder='{"chunk_size": 800, "chunk_overlap": 120, "split_by": "section"}',
    )
    try:
        config.chunking = json.loads(chunking_raw) if chunking_raw.strip() else {}
    except json.JSONDecodeError as exc:
        st.error(f"Некорректный chunking JSON: {exc}")
    spec.knowledge_base_config = config


def _render_interview_status(spec: AgentSpec) -> None:
    readiness = spec.readiness
    st.markdown("### Gating / readiness")
    cols = st.columns(3)
    cols[0].metric("Готовность", f"{int(readiness.score * 100)}%")
    cols[1].metric("Blocking missing", len(readiness.blocking_missing))
    cols[2].metric("Recommended missing", len(readiness.recommended_missing))
    missing = [*readiness.blocking_missing, *readiness.recommended_missing]
    if missing:
        st.warning("Следующие поля ещё нужно собрать: " + ", ".join(field_label(field) for field in missing))
    else:
        st.success("Blueprint закрыт: критичных пропусков нет.")
