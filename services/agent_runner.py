from __future__ import annotations

import json
import logging
import re
import time

from models import AgentSpec
from services.llm_client import LLMClient

logger = logging.getLogger(__name__)


def _extract_json_action(text: str) -> dict | None:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?", "", cleaned, flags=re.IGNORECASE).strip()
        cleaned = re.sub(r"```$", "", cleaned).strip()
    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        pass
    match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
    if not match:
        return None
    try:
        parsed = json.loads(match.group(0))
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        return None


def _extract_sql(text: str) -> str | None:
    fenced = re.search(r"```sql\s*(.*?)```", text, flags=re.IGNORECASE | re.DOTALL)
    if fenced:
        return fenced.group(1).strip()

    match = re.search(
        r"\bSELECT\b[\s\S]*?(?:;|$)",
        text,
        flags=re.IGNORECASE,
    )
    if not match:
        return None
    sql = match.group(0).strip()
    return sql if sql else None


def _format_trace(
    user_input: str,
    final_answer: str,
    started_at: float,
    runtime_info: dict,
) -> dict:
    latency = round(time.time() - started_at, 3)
    return {
        "Вход": user_input,
        "Шаги выполнения": runtime_info.get("steps", []),
        "Сводка выполнения": "Controlled protocol: model_request -> final_answer.",
        "Режим LLM": runtime_info["mode"],
        "Провайдер LLM": runtime_info["provider"],
        "Модель LLM": runtime_info["model_name"],
        "Endpoint LLM": runtime_info["base_url"],
        "Ошибка LLM": runtime_info["error"],
        "SQL запрос": runtime_info.get("generated_sql"),
        "Финальный ответ": final_answer,
        "Задержка": latency,
        "Оценка токенов / mock tokens": max(40, len(user_input.split()) * 12 + len(final_answer.split()) * 8),
    }


def run_agent(agent_spec: AgentSpec, user_input: str) -> tuple[str, dict]:
    started_at = time.time()
    style = {
        "json": lambda answer: json.dumps({"action": "final_answer", "answer": answer}, ensure_ascii=False, indent=2),
        "markdown": lambda answer: answer,
        "free_text": lambda answer: answer,
    }
    answer, runtime_info = _run_controlled_or_mock(agent_spec, user_input)
    final_answer = style[agent_spec.response_format](answer)
    trace = _format_trace(user_input, final_answer, started_at, runtime_info)
    return final_answer, trace


def _runtime_info(agent_spec: AgentSpec) -> dict:
    return {
        "mode": "fallback_mock",
        "provider": agent_spec.llm_config.provider,
        "model_name": agent_spec.llm_config.model_name,
        "base_url": agent_spec.llm_config.base_url,
        "error": None,
        "steps": [],
    }


def _run_controlled_or_mock(
    agent_spec: AgentSpec,
    user_input: str,
) -> tuple[str, dict]:
    llm_client = LLMClient()
    system_prompt = agent_spec.system_prompt or (
        f"Ты агент {agent_spec.agent_name or 'Assistant'}. "
        f"Цель: {agent_spec.main_goal or 'помочь пользователю'}."
    )
    if agent_spec.agent_type == "text2sql" and agent_spec.text2sql_config:
        cfg = agent_spec.text2sql_config
        system_prompt += (
            "\n\nТы работаешь как Text2SQL runtime в песочнице. "
            "Не исполняй SQL и не утверждай, что запрос выполнен. "
            "Сгенерируй безопасный SELECT-запрос или задай уточняющий вопрос, если данных недостаточно. "
            "Не придумывай строки данных, результаты таблиц, имена, email или числа. "
            "В answer напиши только краткое пояснение, что SQL сгенерирован, но не выполнен. "
            "Сам SQL обязательно положи в generated_sql. "
            f"Разрешённые таблицы: {', '.join(cfg.database.allowed_tables) or 'не указаны'}. "
            f"Запрещённые таблицы: {', '.join(cfg.database.forbidden_tables) or 'не указаны'}. "
            f"PII policy: {cfg.security.pii_policy or 'не указана'}. "
            f"Max rows: {cfg.security.max_rows}. "
            "Запрещены INSERT, UPDATE, DELETE, DROP, ALTER."
        )
    protocol_prompt = (
        'Верни только JSON {"action":"final_answer","answer":"...","generated_sql":"... или null"}. '
        "Не раскрывай chain-of-thought."
    )
    user_message = json.dumps(
        {
            "user_input": user_input,
            "agent_type": agent_spec.agent_type,
            "target_user": agent_spec.target_user,
            "response_format": agent_spec.response_format,
            "runtime_config": _runtime_config_payload(agent_spec),
            "protocol": protocol_prompt,
        },
        ensure_ascii=False,
    )
    runtime_info = _runtime_info(agent_spec)
    try:
        runtime_info["steps"].append({"step": "model_request", "model": agent_spec.llm_config.model_name})
        live_response = llm_client.chat(
            messages=[{"role": "user", "content": user_message}],
            temperature=agent_spec.llm_config.temperature,
            model_config=agent_spec.llm_config,
            system_prompt=system_prompt,
            num_predict=800,
            think=False,
            timeout=500,
        )
        live_answer = str(live_response.get("content", "")).strip()
        action = _extract_json_action(live_answer)
        runtime_info.update(
            {
                "mode": "live_ollama",
                "provider": live_response.get("provider", agent_spec.llm_config.provider),
                "model_name": live_response.get("model_name", agent_spec.llm_config.model_name),
                "base_url": live_response.get("base_url", agent_spec.llm_config.base_url),
            }
        )
        if not action:
            runtime_info["steps"].append({"step": "final_answer", "source": "unstructured_model_answer"})
            runtime_info["generated_sql"] = _extract_sql(live_answer)
            return live_answer, runtime_info
        if action.get("action") == "final_answer":
            runtime_info["steps"].append({"step": "final_answer", "source": "model_protocol"})
            generated_sql = action.get("generated_sql") or _extract_sql(str(action.get("answer", "")))
            runtime_info["generated_sql"] = str(generated_sql).strip() if generated_sql else None
            return str(action.get("answer", "")), runtime_info
        runtime_info["error"] = f"Неизвестное действие модели: {action.get('action')}"
    except RuntimeError as exc:
        runtime_info["error"] = str(exc)
        logger.warning("Falling back to mock response because Ollama call failed: %s", exc)

    return _fallback_answer(agent_spec, user_input), runtime_info


def _runtime_config_payload(agent_spec: AgentSpec) -> dict:
    if agent_spec.agent_type == "text2sql" and agent_spec.text2sql_config:
        cfg = agent_spec.text2sql_config
        return {
            "database": cfg.database.model_dump(),
            "security": cfg.security.model_dump(),
            "business_glossary": cfg.business_glossary,
            "note": "Playground only generates/checks a response. It does not execute SQL against a database.",
        }
    if agent_spec.agent_type == "knowledge_base" and agent_spec.knowledge_base_config:
        return agent_spec.knowledge_base_config.model_dump()
    return {}


def _fallback_answer(agent_spec: AgentSpec, user_input: str) -> str:
    return (
        f"{agent_spec.agent_name or 'Agent'} отвечает как {agent_spec.target_user or 'универсальный помощник'}."
        f"\nЦель: {agent_spec.main_goal or 'помочь по запросу пользователя'}."
        f"\n\nЗапрос пользователя: {user_input}"
    )
