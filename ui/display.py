from __future__ import annotations

PAGE_BUILDER = "Сборка агента"
PAGE_CONFIG = "Конфиг агента"
PAGE_PLAYGROUND = "Песочница"
PAGE_SAVED = "Сохранённые агенты"

PAGES = [PAGE_BUILDER, PAGE_CONFIG, PAGE_PLAYGROUND, PAGE_SAVED]

FIELD_LABELS = {
    "agent_type": "Тип агента",
    "agent_name": "Название агента",
    "agent_description": "Описание агента",
    "target_user": "Целевой пользователь",
    "main_goal": "Главная цель",
    "system_prompt": "System prompt",
    "text2sql_config.database.dialect": "СУБД",
    "text2sql_config.department": "Отдел / команда",
    "text2sql_config.database.allowed_tables": "Разрешённые таблицы",
    "text2sql_config.security.select_only": "Только SELECT",
    "text2sql_config.security.pii_policy": "PII policy",
    "text2sql_config.business_glossary": "Бизнес-глоссарий",
    "text2sql_config.examples": "Примеры вопрос-SQL",
    "knowledge_base_config.sources": "Источники знаний",
    "knowledge_base_config.allowed_sources": "Разрешённые источники",
    "knowledge_base_config.retrieval_mode": "Режим поиска",
    "knowledge_base_config.chunking": "Chunking",
    "knowledge_base_config.citation_policy": "Правило цитирования",
    "knowledge_base_config.fallback_policy": "Fallback policy",
}

def field_label(field_name: str) -> str:
    return FIELD_LABELS.get(field_name, field_name)
