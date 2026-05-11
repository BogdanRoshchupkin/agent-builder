from __future__ import annotations

from models import ToolSpec

PAGE_BUILDER = "Сборка агента"
PAGE_CONFIG = "Конфиг агента"
PAGE_TOOLS = "Реестр инструментов"
PAGE_PLAYGROUND = "Песочница"
PAGE_SAVED = "Сохранённые агенты"

PAGES = [PAGE_BUILDER, PAGE_CONFIG, PAGE_TOOLS, PAGE_PLAYGROUND, PAGE_SAVED]

FIELD_LABELS = {
    "agent_name": "Название агента",
    "agent_description": "Описание агента",
    "target_user": "Целевой пользователь",
    "main_goal": "Главная цель",
    "system_prompt": "System prompt",
}

TOOL_TITLES = {
    "search_documents": "Поиск по документам",
    "calculator": "Калькулятор",
    "web_search_mock": "Веб-поиск (mock)",
    "sql_query_mock": "SQL-запрос (mock)",
    "get_current_date": "Текущая дата",
    "summarize_text": "Суммаризация текста",
    "extract_json": "Извлечение JSON",
}


def field_label(field_name: str) -> str:
    return FIELD_LABELS.get(field_name, field_name)


def tool_label(tool: ToolSpec) -> str:
    return f"{TOOL_TITLES.get(tool.name, tool.name)} (`{tool.name}`)"
