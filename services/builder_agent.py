from __future__ import annotations

import json
import os
import re
from copy import deepcopy
from typing import Any

from pydantic import ValidationError

from models import (
    AgentSpec,
    BuilderAgentResult,
    DecisionLogEntry,
    ReadinessReport,
)
from services.llm_client import LLMClient
from services.prompt_generator import generate_system_prompt

REQUIRED_FIELDS = [
    "agent_name",
    "agent_description",
    "target_user",
    "main_goal",
    "system_prompt",
]

TEXT2SQL_BLOCKING_FIELDS = [
    "agent_name",
    "text2sql_config.department",
    "text2sql_config.database.dialect",
    "text2sql_config.database.allowed_tables",
    "text2sql_config.security.select_only",
    "text2sql_config.security.pii_policy",
]
TEXT2SQL_RECOMMENDED_FIELDS = [
    "text2sql_config.database.forbidden_tables",
    "text2sql_config.business_glossary",
]
KNOWLEDGE_BASE_BLOCKING_FIELDS = [
    "agent_name",
    "knowledge_base_config.sources",
    "knowledge_base_config.allowed_sources",
    "knowledge_base_config.retrieval_mode",
    "knowledge_base_config.chunking",
    "knowledge_base_config.citation_policy",
    "knowledge_base_config.fallback_policy",
]
KNOWLEDGE_BASE_RECOMMENDED_FIELDS = [
    "knowledge_base_config.metadata_filters",
    "knowledge_base_config.evaluation_questions",
]
_LAST_LLM_ERROR: str | None = None

LIST_FIELD_SUFFIXES = (
    "allowed_schemas",
    "allowed_tables",
    "forbidden_tables",
    "allowed_sql_operations",
    "forbidden_sql_operations",
    "examples",
    "sources",
    "allowed_sources",
    "forbidden_sources",
    "evaluation_questions",
)


def _extract_value(message: str, markers: list[str]) -> str | None:
    lower = message.lower()
    for marker in markers:
        if marker in lower:
            idx = lower.find(marker)
            value = message[idx + len(marker) :].strip(" :.-\n")
            if value:
                return value
    return None


def _extract_target_user(message: str) -> str | None:
    patterns = [
        r"кто основной пользователь агента[:\s-]+([^.\n]+)",
        r"целевая аудитория[:\s-]+([^.\n]+)",
        r"target user[:\s-]+([^.\n]+)",
        r"для\s+([^,.\n]+)",
    ]
    for pattern in patterns:
        match = re.search(pattern, message, flags=re.IGNORECASE)
        if match:
            value = match.group(1).strip(" :.-")
            if value:
                return value
    return None


def _extract_main_goal(message: str) -> str | None:
    patterns = [
        r"главная цель\s*[—:-]\s*([^.\n]+)",
        r"main goal[:\s-]+([^.\n]+)",
        r"цель\s*[—:-]\s*([^.\n]+)",
        r"задача\s*[—:-]\s*([^.\n]+)",
    ]
    for pattern in patterns:
        match = re.search(pattern, message, flags=re.IGNORECASE)
        if match:
            value = match.group(1).strip(" :.-")
            if value:
                return value
    return None


def _extract_json_object(text: str) -> dict[str, Any] | None:
    cleaned = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL | re.IGNORECASE).strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?", "", cleaned, flags=re.IGNORECASE).strip()
        cleaned = re.sub(r"```$", "", cleaned).strip()
    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        pass

    decoder = json.JSONDecoder()
    for match in re.finditer(r"\{", cleaned):
        try:
            parsed, _ = decoder.raw_decode(cleaned[match.start() :])
        except json.JSONDecodeError:
            continue
        if isinstance(parsed, dict):
            return parsed
    return None


def _deep_merge(base: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
    merged = deepcopy(base)
    for key, value in patch.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def _drop_empty_values(value: Any) -> Any:
    if isinstance(value, dict):
        cleaned = {key: _drop_empty_values(item) for key, item in value.items()}
        return {key: item for key, item in cleaned.items() if item not in (None, "", [], {})}
    if isinstance(value, list):
        return [_drop_empty_values(item) for item in value if item not in (None, "", [], {})]
    return value


def _apply_patch_to_spec(spec: AgentSpec, spec_patch: dict[str, Any]) -> AgentSpec:
    data = spec.model_dump()
    if "skipped_fields" in spec_patch:
        spec_patch = deepcopy(spec_patch)
        existing = data.get("skipped_fields", [])
        incoming = spec_patch.get("skipped_fields", [])
        spec_patch["skipped_fields"] = sorted(set(existing) | set(incoming))
    merged = _deep_merge(data, _normalize_spec_patch(spec_patch))
    return AgentSpec.model_validate(merged)


def _expand_dotted_keys(patch: dict[str, Any]) -> dict[str, Any]:
    expanded: dict[str, Any] = {}
    for key, value in patch.items():
        if "." not in key:
            expanded[key] = _expand_dotted_keys(value) if isinstance(value, dict) else value
            continue
        current = expanded
        parts = key.split(".")
        for part in parts[:-1]:
            current = current.setdefault(part, {})
        current[parts[-1]] = value
    return expanded


def _coerce_list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, str):
        return [item.strip() for item in re.split(r"[,;\n]", value) if item.strip()]
    return [value]


def _normalize_spec_patch(patch: dict[str, Any]) -> dict[str, Any]:
    normalized = _expand_dotted_keys(patch)
    agent_type = normalized.get("agent_type")
    if agent_type not in {None, "text2sql", "knowledge_base"}:
        normalized.pop("agent_type", None)
    _normalize_nested_patch(normalized)
    _normalize_text2sql_patch(normalized.get("text2sql_config"))
    _normalize_kb_patch(normalized.get("knowledge_base_config"))
    return _drop_empty_values(normalized)


def _normalize_nested_patch(value: Any, path: str = "") -> None:
    if not isinstance(value, dict):
        return
    for key, item in list(value.items()):
        item_path = f"{path}.{key}" if path else key
        if key.endswith(LIST_FIELD_SUFFIXES) and not isinstance(item, list):
            value[key] = _coerce_list(item)
        elif isinstance(item, dict):
            _normalize_nested_patch(item, item_path)


def _normalize_text2sql_patch(value: Any) -> None:
    if not isinstance(value, dict):
        return
    security = value.get("security")
    if isinstance(security, dict):
        pii = security.get("pii_policy")
        if isinstance(pii, str):
            pii = pii.strip().lower()
            security["pii_policy"] = pii if pii in {"deny", "mask", "allow", "needs_review"} else None
    examples = value.get("examples")
    if isinstance(examples, dict):
        value["examples"] = [examples]


def _normalize_kb_patch(value: Any) -> None:
    if not isinstance(value, dict):
        return
    mode = value.get("retrieval_mode")
    if isinstance(mode, str):
        mode = mode.strip().lower()
        value["retrieval_mode"] = mode if mode in {"keyword", "semantic", "hybrid"} else None
    citation = value.get("citation_policy")
    if isinstance(citation, str):
        citation = citation.strip().lower()
        value["citation_policy"] = citation if citation in {"required", "optional", "none"} else None


def _remove_unmentioned_tables_from_llm_patch(patch: dict[str, Any], user_message: str) -> dict[str, Any]:
    text2sql = patch.get("text2sql_config")
    if not isinstance(text2sql, dict):
        return patch
    database = text2sql.get("database")
    if not isinstance(database, dict):
        return patch
    mentioned_tables = set(re.findall(r"\b[a-zA-Z_][\w]*\.[a-zA-Z_][\w]*\b", user_message))
    for field in ["allowed_tables", "forbidden_tables"]:
        values = database.get(field)
        if not isinstance(values, list):
            continue
        filtered = [item for item in values if isinstance(item, str) and item in mentioned_tables]
        if filtered:
            database[field] = filtered
        else:
            database.pop(field, None)
    return _drop_empty_values(patch)


def _field_value(spec: AgentSpec, field_path: str) -> Any:
    current: Any = spec
    for part in field_path.split("."):
        if current is None:
            return None
        if isinstance(current, dict):
            current = current.get(part)
        else:
            current = getattr(current, part, None)
    return current


def _is_filled(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, bool):
        return True
    if isinstance(value, (list, dict, str)):
        return bool(value)
    return True


def _is_negative_answer(message: str) -> bool:
    normalized = message.strip().lower().replace("ё", "е")
    return normalized in {
        "нет",
        "нету",
        "нет таких",
        "таких нет",
        "не знаю",
        "пока нет",
        "no",
        "none",
        "nothing",
        "skip",
        "пропустить",
    }


def _skip_field_patch(field_path: str) -> dict[str, Any]:
    return {"skipped_fields": [field_path]}


def _extract_department(message: str) -> str | None:
    patterns = [
        r"(?:для отдела|отдел|department)\s*[:=]?\s*([A-Za-zА-Яа-яёЁ_\- ]{3,60})",
        r"(?:из|для)\s+([A-Za-zА-Яа-яёЁ_\- ]{2,60})\s+команд[ыа]",
        r"команд[аы]\s*[:=]?\s*([A-Za-zА-Яа-яёЁ_\- ]{2,60})",
    ]
    for pattern in patterns:
        match = re.search(pattern, message, re.IGNORECASE)
        if not match:
            continue
        value = match.group(1).strip(" .,:;-")
        value = re.sub(r"\s+(?:и|хочу|нужно|надо)\b.*$", "", value, flags=re.IGNORECASE).strip(" .,:;-")
        if value:
            return value
    return None


def _extract_glossary(message: str) -> dict[str, str]:
    glossary: dict[str, str] = {}
    for term, definition in re.findall(
        r"([A-Za-zА-Яа-яёЁ_ ]{2,40})\s*(?:- это|=|—|–|-)\s*([^.;\n]+)",
        message,
    ):
        term_key = term.strip().lower().replace(" ", "_")
        if term_key and len(term_key) <= 50:
            glossary[term_key] = definition.strip()
    return glossary


def _extract_text2sql_patch(message: str) -> dict[str, Any]:
    lower = message.lower()
    patch: dict[str, Any] = {}
    if any(keyword in lower for keyword in ["sql", "text2sql", "бд", "database", "таблиц", "postgres", "mysql"]):
        patch["agent_type"] = "text2sql"

    dialect_map = {
        "postgres": "postgres",
        "postgresql": "postgres",
        "postgre": "postgres",
        "mysql": "mysql",
        "sqlite": "sqlite",
        "mssql": "mssql",
        "bigquery": "bigquery",
        "snowflake": "snowflake",
    }
    dialect = next((value for keyword, value in dialect_map.items() if keyword in lower), None)
    tables = sorted(set(re.findall(r"\b[a-zA-Z_][\w]*\.[a-zA-Z_][\w]*\b", message)))
    pii_policy = None
    if any(
        word in lower
        for word in [
            "pii deny",
            "pii policy deny",
            "pii_policy deny",
            "pii нельзя",
            "pii не показывать",
            "персональные данные нельзя",
            "не показывать персональные",
        ]
    ):
        pii_policy = "deny"
    elif any(word in lower for word in ["mask pii", "маскировать", "скрывать персональные"]):
        pii_policy = "mask"
    elif any(word in lower for word in ["allow pii", "можно показывать персональные"]):
        pii_policy = "allow"

    text2sql: dict[str, Any] = {}
    department = _extract_department(message)
    if department:
        text2sql["department"] = department
    database: dict[str, Any] = {}
    if dialect:
        database["dialect"] = dialect
    if tables:
        database["allowed_tables"] = tables
    if database:
        text2sql["database"] = database

    security: dict[str, Any] = {}
    if pii_policy:
        security["pii_policy"] = pii_policy
    if "select" in lower or "только чтение" in lower:
        security["select_only"] = True
    max_rows_match = re.search(r"(?:max_rows|лимит|не больше)\s*[:=]?\s*(\d+)", lower)
    if max_rows_match:
        security["max_rows"] = int(max_rows_match.group(1))
    if security:
        text2sql["security"] = security

    glossary = _extract_glossary(message)
    if glossary:
        text2sql["business_glossary"] = glossary

    if text2sql:
        patch["text2sql_config"] = text2sql
    return patch


def _extract_knowledge_base_patch(message: str) -> dict[str, Any]:
    lower = message.lower()
    patch: dict[str, Any] = {}
    if any(keyword in lower for keyword in ["knowledge base", "база знаний", "документ", "rag", "регламент"]):
        patch["agent_type"] = "knowledge_base"
        kb: dict[str, Any] = {}
        if "hybrid" in lower or "гибрид" in lower:
            kb["retrieval_mode"] = "hybrid"
        elif "semantic" in lower or "семан" in lower:
            kb["retrieval_mode"] = "semantic"
        elif "keyword" in lower or "ключев" in lower:
            kb["retrieval_mode"] = "keyword"
        if "цитат" in lower or "источник" in lower:
            kb["citation_policy"] = "required"
        sources = re.findall(r"\b(?:confluence|policy|docs|wiki|sharepoint|notion|[a-zA-Z_]+_docs)\w*\b", message)
        if sources:
            kb["sources"] = sorted(set(sources))
            kb["allowed_sources"] = sorted(set(sources))
        if kb:
            patch["knowledge_base_config"] = kb
    return patch


def _infer_structured_patch_heuristic(message: str) -> dict[str, Any]:
    patch = _extract_text2sql_patch(message)
    kb_patch = _extract_knowledge_base_patch(message)
    if kb_patch and patch.get("agent_type") != "text2sql":
        patch = _deep_merge(patch, kb_patch)
    return patch


def _extract_schema_and_tables(message: str, current_spec: AgentSpec | None = None) -> tuple[list[str], list[str]]:
    lower = message.lower()
    schemas = sorted(set(re.findall(r"(?:схема|schema)\s+([a-zA-Z_][\w]*)", lower)))
    if not schemas and current_spec and current_spec.text2sql_config:
        schemas = list(current_spec.text2sql_config.database.allowed_schemas)

    qualified = sorted(set(re.findall(r"\b[a-zA-Z_][\w]*\.[a-zA-Z_][\w]*\b", message)))
    if qualified:
        return schemas, qualified

    tables_part = lower
    split_match = re.search(r"(?:таблицы|tables)\s+(.+)", lower)
    if split_match:
        tables_part = split_match.group(1)
    else:
        schema_tail_match = re.search(r"(?:схема|schema)\s+[a-zA-Z_][\w]*(?:\s+а|\s+и)?\s+(.+)", lower)
        if schema_tail_match:
            tables_part = schema_tail_match.group(1)

    cleaned = re.sub(
        r"\b(?:разрешен[аы]?|разрешена|схема|schema|таблицы|tables|таблица|table|и|а)\b",
        " ",
        tables_part,
    )
    bare_candidates: list[str] = []
    for chunk in re.split(r"[,;\n]", cleaned):
        chunk = chunk.strip(" .:")
        if not chunk:
            continue
        tokens = re.findall(r"\b[a-zA-Z_][\w]*\b", chunk)
        if tokens:
            bare_candidates.append(tokens[-1])
    bare_tables = [
        item
        for item in bare_candidates
        if re.fullmatch(r"[a-zA-Z_][\w]*", item) and item not in set(schemas)
    ]
    if schemas and bare_tables:
        return schemas, [f"{schemas[0]}.{table}" for table in bare_tables]
    return schemas, bare_tables


def _patch_from_pending_field(
    message: str,
    pending_field: str | None,
    current_spec: AgentSpec | None = None,
) -> dict[str, Any]:
    if not pending_field:
        return {}
    value = message.strip()
    lower = value.lower()
    if pending_field == "text2sql_config.security.pii_policy":
        policy_map = {
            "deny": "deny",
            "запретить": "deny",
            "нельзя": "deny",
            "mask": "mask",
            "маскировать": "mask",
            "allow": "allow",
            "можно": "allow",
            "needs_review": "needs_review",
            "review": "needs_review",
            "согласование": "needs_review",
        }
        policy = next((mapped for key, mapped in policy_map.items() if key in lower), None)
        return {"text2sql_config": {"security": {"pii_policy": policy}}} if policy else {}
    if pending_field == "text2sql_config.database.dialect":
        dialect_map = {
            "postgres": "postgres",
            "postgresql": "postgres",
            "postgre": "postgres",
            "mysql": "mysql",
            "sqlite": "sqlite",
            "mssql": "mssql",
            "bigquery": "bigquery",
            "snowflake": "snowflake",
        }
        dialect = next((mapped for key, mapped in dialect_map.items() if key in lower), None)
        return {"text2sql_config": {"database": {"dialect": dialect}}} if dialect else {}
    if pending_field == "text2sql_config.database.allowed_tables":
        schemas, tables = _extract_schema_and_tables(value, current_spec)
        database_patch: dict[str, Any] = {}
        if schemas:
            database_patch["allowed_schemas"] = schemas
        if tables:
            database_patch["allowed_tables"] = tables
        return {"text2sql_config": {"database": database_patch}} if database_patch else {}
    if pending_field == "text2sql_config.database.forbidden_tables":
        if _is_negative_answer(value):
            return _skip_field_patch(pending_field)
        _, tables = _extract_schema_and_tables(value, current_spec)
        return {"text2sql_config": {"database": {"forbidden_tables": tables}}} if tables else {}
    if pending_field == "text2sql_config.department":
        department = _extract_department(value) or value
        return {"text2sql_config": {"department": department}} if department else {}
    if pending_field == "agent_name":
        return {"agent_name": value} if value and not _is_negative_answer(value) else {}
    if pending_field == "text2sql_config.business_glossary":
        if _is_negative_answer(value):
            return _skip_field_patch(pending_field)
        glossary = _extract_glossary(value)
        return {"text2sql_config": {"business_glossary": glossary}} if glossary else {}
    if pending_field == "knowledge_base_config.sources":
        sources = [item.strip() for item in re.split(r"[,;\n]", value) if item.strip()]
        return {"knowledge_base_config": {"sources": sources}} if sources else {}
    if pending_field == "knowledge_base_config.allowed_sources":
        sources = [item.strip() for item in re.split(r"[,;\n]", value) if item.strip()]
        return {"knowledge_base_config": {"allowed_sources": sources}} if sources else {}
    if pending_field == "knowledge_base_config.retrieval_mode":
        mode = next((item for item in ["keyword", "semantic", "hybrid"] if item in lower), None)
        return {"knowledge_base_config": {"retrieval_mode": mode}} if mode else {}
    if pending_field == "knowledge_base_config.citation_policy":
        citation_map = {
            "required": "required",
            "обязательно": "required",
            "optional": "optional",
            "опционально": "optional",
            "none": "none",
            "не нужно": "none",
        }
        citation = next((mapped for key, mapped in citation_map.items() if key in lower), None)
        return {"knowledge_base_config": {"citation_policy": citation}} if citation else {}
    if pending_field == "knowledge_base_config.fallback_policy":
        return {"knowledge_base_config": {"fallback_policy": value}} if value else {}
    return {}


def _infer_structured_patch_llm(
    conversation_history: list[dict],
    current_spec: AgentSpec,
    user_message: str,
) -> dict[str, Any] | None:
    global _LAST_LLM_ERROR  # noqa: PLW0603
    _LAST_LLM_ERROR = None
    prompt = f"""
/no_think
Ты извлекаешь structured JSON patch для AgentSpec. Верни только JSON, без Markdown, без пояснений и без <think>.

Разрешённые agent_type: text2sql, knowledge_base.
Для text2sql используй поля:
text2sql_config.database.dialect
text2sql_config.database.allowed_schemas
text2sql_config.database.allowed_tables
text2sql_config.database.forbidden_tables
text2sql_config.business_glossary
text2sql_config.security.select_only
text2sql_config.security.pii_policy
text2sql_config.security.max_rows
text2sql_config.security.allowed_sql_operations
text2sql_config.security.forbidden_sql_operations
text2sql_config.examples

Для knowledge_base используй:
knowledge_base_config.sources
knowledge_base_config.allowed_sources
knowledge_base_config.forbidden_sources
knowledge_base_config.retrieval_mode
knowledge_base_config.retrieval
knowledge_base_config.chunking
knowledge_base_config.metadata_filters
knowledge_base_config.citation_policy
knowledge_base_config.fallback_policy
knowledge_base_config.evaluation_questions

Не выдумывай значения. Если факта нет в сообщениях, не добавляй поле.
Текущий краткий draft:
{json.dumps({
    "agent_type": current_spec.agent_type,
    "agent_name": current_spec.agent_name,
    "target_user": current_spec.target_user,
    "main_goal": current_spec.main_goal,
    "text2sql_config": current_spec.text2sql_config.model_dump() if current_spec.text2sql_config else None,
    "knowledge_base_config": current_spec.knowledge_base_config.model_dump() if current_spec.knowledge_base_config else None,
}, ensure_ascii=False)}

Последнее сообщение пользователя:
{user_message}

Формат ответа:
{{
  "assistant_message": "кратко что обновлено",
  "spec_patch": {{}},
  "decision_reasons": {{"field.path": "почему это поле обновлено"}},
  "next_question": "один следующий вопрос или null"
}}
/no_think
"""
    try:
        response = LLMClient().chat(
            messages=[{"role": "user", "content": prompt}],
            model_config=current_spec.llm_config,
            temperature=0.0,
            num_predict=450,
            think=False,
            timeout=500,
        )
    except RuntimeError as exc:
        _LAST_LLM_ERROR = str(exc)
        return None
    parsed = _extract_json_object(str(response.get("content", "")))
    if not parsed:
        raw = str(response.get("content", ""))
        _LAST_LLM_ERROR = "Модель ответила, но JSON patch не распарсился. Raw excerpt: " + raw[:500]
        return None
    return parsed


def _flatten_patch_fields(patch: dict[str, Any], prefix: str = "") -> list[str]:
    fields: list[str] = []
    for key, value in patch.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            nested = _flatten_patch_fields(value, path)
            fields.extend(nested or [path])
        else:
            fields.append(path)
    return fields


def _flatten_patch_items(patch: dict[str, Any], prefix: str = "") -> list[tuple[str, Any]]:
    items: list[tuple[str, Any]] = []
    for key, value in patch.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            items.extend(_flatten_patch_items(value, path))
        else:
            items.append((path, value))
    return items


def _format_value(value: Any) -> str:
    if isinstance(value, list):
        return "[" + ", ".join(str(item) for item in value[:5]) + (", ..." if len(value) > 5 else "") + "]"
    return str(value)


def _format_builder_message(
    intro: str | None,
    spec_patch: dict[str, Any],
    readiness: ReadinessReport,
    question: str | None,
    actual_builder_mode: str,
    builder_error: str | None,
) -> str:
    parts: list[str] = []
    if spec_patch:
        changed = []
        for path, value in _flatten_patch_items(spec_patch)[:6]:
            if path == "skipped_fields":
                changed.append(f"пропущено = {_format_value(value)}")
            else:
                changed.append(f"{path} = {_format_value(value)}")
        parts.append("Зафиксировал в конфиге: " + "; ".join(changed) + ".")
    elif intro:
        parts.append(intro.strip())
    else:
        parts.append("Я принял сообщение, но пока не увидел новых структурных полей для конфига.")

    if actual_builder_mode == "llm_structured":
        parts.append("Режим сборки: LLM structured extraction через выбранную Ollama-модель.")
    elif actual_builder_mode == "llm_structured_fallback":
        parts.append("Режим сборки: локальный fallback, потому что LLM не вернула usable JSON patch.")
        if builder_error:
            parts.append(f"Диагностика: {builder_error}")
    else:
        parts.append("Режим сборки: локальная эвристика без LLM.")

    parts.append(f"Готовность сейчас: {int(readiness.score * 100)}%.")
    if readiness.blocking_missing:
        parts.append("Критично не хватает: " + ", ".join(readiness.blocking_missing[:5]) + ".")
    if question:
        parts.append(f"Следующий шаг: {question}")
    return "\n\n".join(parts)


def _infer_fields(message: str, spec: AgentSpec) -> AgentSpec:
    updated = deepcopy(spec)
    text = message.strip()
    lower = text.lower()

    if not updated.agent_description and len(text) > 20:
        updated.agent_description = text

    description = _extract_value(text, ["описание", "description"])
    if description:
        updated.agent_description = description

    target_user = _extract_target_user(text) or _extract_value(
        text,
        ["пользователь", "целевая аудитория", "target user", "кто будет пользоваться"],
    )
    if target_user and not updated.target_user:
        updated.target_user = target_user

    goal = _extract_main_goal(text) or _extract_value(text, ["main goal", "нужно", "должен"])
    if goal and not updated.main_goal:
        updated.main_goal = goal

    if "json" in lower:
        updated.response_format = "json"
    elif "markdown" in lower or "md" in lower:
        updated.response_format = "markdown"
    elif "свобод" in lower or "free text" in lower:
        updated.response_format = "free_text"

    return updated


def compute_readiness_report(spec: AgentSpec) -> ReadinessReport:
    if spec.agent_type == "text2sql":
        skipped = set(spec.skipped_fields)
        blocking = [
            field for field in TEXT2SQL_BLOCKING_FIELDS if not _is_filled(_field_value(spec, field))
        ]
        recommended = [
            field
            for field in TEXT2SQL_RECOMMENDED_FIELDS
            if field not in skipped and not _is_filled(_field_value(spec, field))
        ]
        total = len(TEXT2SQL_BLOCKING_FIELDS) + len(TEXT2SQL_RECOMMENDED_FIELDS)
        missing_weight = len(blocking) + len(recommended) * 0.4
        score = max(0.0, min(1.0, (total - missing_weight) / total))
        return ReadinessReport(score=score, blocking_missing=blocking, recommended_missing=recommended)

    if spec.agent_type == "knowledge_base":
        skipped = set(spec.skipped_fields)
        blocking = [
            field for field in KNOWLEDGE_BASE_BLOCKING_FIELDS if not _is_filled(_field_value(spec, field))
        ]
        recommended = [
            field
            for field in KNOWLEDGE_BASE_RECOMMENDED_FIELDS
            if field not in skipped and not _is_filled(_field_value(spec, field))
        ]
        total = len(KNOWLEDGE_BASE_BLOCKING_FIELDS) + len(KNOWLEDGE_BASE_RECOMMENDED_FIELDS)
        missing_weight = len(blocking) + len(recommended) * 0.4
        score = max(0.0, min(1.0, (total - missing_weight) / total))
        return ReadinessReport(score=score, blocking_missing=blocking, recommended_missing=recommended)

    missing_fields = [field for field in REQUIRED_FIELDS if not getattr(spec, field)]
    filled = len(REQUIRED_FIELDS) - len(missing_fields)
    return ReadinessReport(score=filled / len(REQUIRED_FIELDS), blocking_missing=missing_fields)


def compute_readiness(spec: AgentSpec) -> tuple[float, list[str]]:
    report = compute_readiness_report(spec)
    return report.score, [*report.blocking_missing, *report.recommended_missing]


def _append_decisions(
    spec: AgentSpec,
    spec_patch: dict[str, Any],
    source_message: str,
    reasons: dict[str, str] | None = None,
    prefix: str = "",
) -> None:
    reasons = reasons or {}
    for key, value in spec_patch.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            _append_decisions(spec, value, source_message, reasons, path)
            continue
        spec.decision_log.append(
            DecisionLogEntry(
                field=path,
                value=value,
                source_message=source_message,
                reason=reasons.get(path, "Извлечено из сообщения пользователя или structured builder patch."),
            )
        )


def _next_question_for_missing(spec: AgentSpec, readiness: ReadinessReport) -> str | None:
    question_map = {
        "agent_name": "Как назвать этого агента?",
        "agent_description": "Одним предложением: какую работу должен выполнять агент?",
        "target_user": "Кто основной пользователь агента?",
        "main_goal": "Какая главная цель или KPI агента?",
        "system_prompt": "Нужно ли зафиксировать особый стиль или ограничения system prompt?",
        "text2sql_config.database.dialect": "Какая СУБД используется: Postgres, MySQL, BigQuery, Snowflake или другая?",
        "text2sql_config.department": "Для какого отдела или команды создаём Text2SQL-агента?",
        "text2sql_config.database.allowed_tables": "Какие схемы и таблицы агенту разрешено использовать?",
        "text2sql_config.database.forbidden_tables": "Есть ли схемы или таблицы, которые агенту точно нельзя использовать? Если таких нет, напишите: нет.",
        "text2sql_config.security.pii_policy": "Как обрабатывать персональные данные: deny, mask, allow или needs_review?",
        "text2sql_config.business_glossary": "Есть ли бизнес-термины, которые нужно закрепить в конфиге? Если таких нет, напишите: нет.",
        "text2sql_config.examples": "Если хотите, добавьте один типовой вопрос пользователя и ожидаемый SQL для проверки агента.",
        "knowledge_base_config.sources": "Какие документы или источники знаний должен использовать агент?",
        "knowledge_base_config.allowed_sources": "Какие источники явно разрешены для поиска?",
        "knowledge_base_config.retrieval_mode": "Как искать знания: keyword, semantic или hybrid?",
        "knowledge_base_config.citation_policy": "Нужно ли агенту обязательно показывать источники?",
        "knowledge_base_config.fallback_policy": "Что делать, если ответа нет в базе знаний?",
    }
    fields = [*readiness.blocking_missing, *readiness.recommended_missing]
    for field in fields:
        if field in question_map:
            return question_map[field]
    return None


def _next_missing_field_for_question(readiness: ReadinessReport) -> str | None:
    fields = [*readiness.blocking_missing, *readiness.recommended_missing]
    question_fields = {
        "agent_name",
        "agent_description",
        "target_user",
        "main_goal",
        "system_prompt",
        "text2sql_config.database.dialect",
        "text2sql_config.department",
        "text2sql_config.database.allowed_tables",
        "text2sql_config.database.forbidden_tables",
        "text2sql_config.security.pii_policy",
        "text2sql_config.business_glossary",
        "text2sql_config.examples",
        "knowledge_base_config.sources",
        "knowledge_base_config.allowed_sources",
        "knowledge_base_config.retrieval_mode",
        "knowledge_base_config.citation_policy",
        "knowledge_base_config.fallback_policy",
    }
    return next((field for field in fields if field in question_fields), None)


def run_builder_agent(
    conversation_history: list[dict],
    current_spec: AgentSpec,
    pending_field: str | None = None,
) -> BuilderAgentResult:
    updated_spec = deepcopy(current_spec)
    last_user_message = next(
        (item["content"] for item in reversed(conversation_history) if item["role"] == "user"),
        "",
    )

    builder_mode = os.getenv("BUILDER_MODE", "llm_structured")
    structured_result: dict[str, Any] | None = None
    if builder_mode == "llm_structured":
        structured_result = _infer_structured_patch_llm(conversation_history, updated_spec, last_user_message)
    builder_error = _LAST_LLM_ERROR

    spec_patch: dict[str, Any] = {}
    decision_reasons: dict[str, str] = {}
    assistant_prefix: str | None = None
    pending_patch = _patch_from_pending_field(last_user_message, pending_field, updated_spec)
    heuristic_patch = _deep_merge(_infer_structured_patch_heuristic(last_user_message), pending_patch)
    if structured_result:
        raw_patch = structured_result.get("spec_patch") or {}
        llm_patch = _normalize_spec_patch(raw_patch if isinstance(raw_patch, dict) else {})
        llm_patch = _remove_unmentioned_tables_from_llm_patch(llm_patch, last_user_message)
        if pending_patch:
            # For a direct answer to a direct UI question, deterministic parsing
            # beats a compact model re-sending stale fields from the draft.
            llm_patch = {"agent_type": llm_patch["agent_type"]} if "agent_type" in llm_patch else {}
        spec_patch = _deep_merge(llm_patch, heuristic_patch)
        raw_reasons = structured_result.get("decision_reasons") or {}
        decision_reasons = raw_reasons if isinstance(raw_reasons, dict) else {}
        assistant_prefix = None
        try:
            updated_spec = _apply_patch_to_spec(updated_spec, spec_patch)
            actual_builder_mode = "llm_structured"
        except (TypeError, ValueError, ValidationError) as exc:
            builder_error = f"LLM вернула patch, который не прошёл Pydantic validation: {exc}"
            spec_patch = _infer_structured_patch_heuristic(last_user_message)
            try:
                updated_spec = _apply_patch_to_spec(updated_spec, spec_patch) if spec_patch else updated_spec
            except (TypeError, ValueError, ValidationError) as fallback_exc:
                builder_error = f"{builder_error}; fallback patch тоже не применился: {fallback_exc}"
                spec_patch = {}
            actual_builder_mode = "llm_structured_fallback"
    else:
        spec_patch = heuristic_patch
        try:
            updated_spec = _apply_patch_to_spec(updated_spec, spec_patch) if spec_patch else updated_spec
        except (TypeError, ValueError, ValidationError) as exc:
            builder_error = f"Fallback patch не прошёл Pydantic validation: {exc}"
            spec_patch = {}
        actual_builder_mode = "llm_structured_fallback" if builder_mode == "llm_structured" else "heuristic"

    updated_spec = _infer_fields(last_user_message, updated_spec)
    if spec_patch:
        _append_decisions(updated_spec, spec_patch, last_user_message, decision_reasons)

    ready_for_prompt = all(
        [
            updated_spec.agent_description,
            updated_spec.target_user,
            updated_spec.main_goal,
        ]
    )
    if ready_for_prompt and not updated_spec.system_prompt:
        updated_spec.system_prompt = generate_system_prompt(updated_spec)

    readiness = compute_readiness_report(updated_spec)
    readiness_score = readiness.score
    missing_fields = [*readiness.blocking_missing, *readiness.recommended_missing]
    updated_spec.readiness = readiness
    updated_spec.status = "ready" if readiness_score >= 0.8 and not readiness.blocking_missing else "draft"

    if missing_fields:
        next_pending_field = _next_missing_field_for_question(readiness)
        question = _next_question_for_missing(updated_spec, readiness)
        assistant_message = _format_builder_message(
            assistant_prefix,
            spec_patch,
            readiness,
            question,
            actual_builder_mode,
            builder_error,
        )
        next_action = "ask_questions"
    else:
        next_pending_field = None
        assistant_message = _format_builder_message(
            assistant_prefix
            or "Черновик агента собран. Я сгенерировал system prompt и обновил typed runtime config.",
            spec_patch,
            readiness,
            None,
            actual_builder_mode,
            builder_error,
        )
        next_action = "ready" if readiness_score >= 0.8 else "generate_config"

    return BuilderAgentResult(
        assistant_message=assistant_message,
        updated_spec=updated_spec,
        missing_fields=missing_fields,
        readiness_score=readiness_score,
        readiness=readiness,
        spec_patch=spec_patch,
        builder_mode=actual_builder_mode,
        builder_error=builder_error,
        pending_field=next_pending_field,
        next_action=next_action,
    )
