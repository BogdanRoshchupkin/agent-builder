from __future__ import annotations

import json
import logging
import re
import time
from datetime import date

from models import AgentSpec, ToolSpec
from services.llm_client import LLMClient

logger = logging.getLogger(__name__)


def _mock_tool_response(tool: ToolSpec, tool_input: dict) -> str:
    if tool.name == "get_current_date":
        return str(date.today())
    if tool.name == "calculator":
        expression = str(tool_input.get("expression", ""))
        try:
            return str(eval(expression, {"__builtins__": {}}, {}))  # noqa: S307
        except Exception:  # noqa: BLE001
            return tool.mock_result or "Calculation error."
    return tool.mock_result or "Mock tool result."


def _extract_math_expression(user_input: str) -> str | None:
    cleaned = user_input.replace(",", ".")
    match = re.search(r"(-?\d+(?:\.\d+)?)\s*([+\-*/])\s*(-?\d+(?:\.\d+)?)", cleaned)
    if not match:
        return None
    return f"{match.group(1)}{match.group(2)}{match.group(3)}"


def _format_trace(
    user_input: str,
    selected_tools: list[str],
    tool_outputs: list[dict],
    final_answer: str,
    started_at: float,
    runtime_info: dict,
) -> dict:
    latency = round(time.time() - started_at, 3)
    return {
        "Вход": user_input,
        "Выбранные инструменты": selected_tools,
        "Результаты инструментов": tool_outputs,
        "Сводка выполнения": "MVP-поток с возможным tool-call и скрытым private reasoning.",
        "Режим LLM": runtime_info["mode"],
        "Провайдер LLM": runtime_info["provider"],
        "Модель LLM": runtime_info["model_name"],
        "Endpoint LLM": runtime_info["base_url"],
        "Ошибка LLM": runtime_info["error"],
        "Финальный ответ": final_answer,
        "Задержка": latency,
        "Оценка токенов / mock tokens": max(40, len(user_input.split()) * 12 + len(final_answer.split()) * 8),
    }


def run_agent(agent_spec: AgentSpec, user_input: str) -> tuple[str, dict]:
    started_at = time.time()
    enabled_tools = [tool for tool in agent_spec.tools if tool.enabled]
    selected_tools = [tool.name for tool in enabled_tools]
    tool_outputs: list[dict] = []

    tool_hint = ""
    if any(keyword in user_input.lower() for keyword in ["дата", "today", "сегодня"]):
        tool = next((item for item in enabled_tools if item.name == "get_current_date"), None)
        if tool:
            output = _mock_tool_response(tool, {})
            tool_outputs.append({"tool": tool.name, "output": output})
            tool_hint = f"\nИнструмент get_current_date вернул: {output}."
    elif any(keyword in user_input.lower() for keyword in ["посч", "calc", "+", "-", "*", "/"]):
        tool = next((item for item in enabled_tools if item.name == "calculator"), None)
        if tool:
            expression = _extract_math_expression(user_input) or user_input
            output = _mock_tool_response(tool, {"expression": expression})
            tool_outputs.append({"tool": tool.name, "output": output})
            tool_hint = f"\nИнструмент calculator вернул: {output}."

    style = {
        "json": lambda answer: json.dumps({"action": "final_answer", "answer": answer}, ensure_ascii=False, indent=2),
        "markdown": lambda answer: answer,
        "free_text": lambda answer: answer,
    }
    answer, runtime_info = _run_live_or_mock(agent_spec, user_input, tool_hint)
    final_answer = style[agent_spec.response_format](answer)
    trace = _format_trace(user_input, selected_tools, tool_outputs, final_answer, started_at, runtime_info)
    return final_answer, trace


def _run_live_or_mock(agent_spec: AgentSpec, user_input: str, tool_hint: str) -> tuple[str, dict]:
    llm_client = LLMClient()
    system_prompt = agent_spec.system_prompt or (
        f"Ты агент {agent_spec.agent_name or 'Assistant'}. "
        f"Цель: {agent_spec.main_goal or 'помочь пользователю'}."
    )
    user_message = (
        f"Запрос пользователя:\n{user_input}\n\n"
        f"Целевой пользователь: {agent_spec.target_user or 'универсальный'}\n"
        f"Формат ответа: {agent_spec.response_format}\n"
        f"Доступные tools: {', '.join(tool.name for tool in agent_spec.tools if tool.enabled) or 'нет'}"
        f"{tool_hint}"
    )
    runtime_info = {
        "mode": "fallback_mock",
        "provider": agent_spec.llm_config.provider,
        "model_name": agent_spec.llm_config.model_name,
        "base_url": agent_spec.llm_config.base_url,
        "error": None,
    }
    try:
        live_response = llm_client.chat(
            messages=[{"role": "user", "content": user_message}],
            temperature=agent_spec.llm_config.temperature,
            model_config=agent_spec.llm_config,
            system_prompt=system_prompt,
        )
        live_answer = str(live_response.get("content", "")).strip()
        if live_answer:
            runtime_info.update(
                {
                    "mode": "live_ollama",
                    "provider": live_response.get("provider", agent_spec.llm_config.provider),
                    "model_name": live_response.get("model_name", agent_spec.llm_config.model_name),
                    "base_url": live_response.get("base_url", agent_spec.llm_config.base_url),
                }
            )
            logger.info("Agent response produced by live Ollama model=%s", runtime_info["model_name"])
            return live_answer, runtime_info
        runtime_info["error"] = "Модель вернула пустой ответ."
    except RuntimeError as exc:
        runtime_info["error"] = str(exc)
        logger.warning("Falling back to mock response because Ollama call failed: %s", exc)

    fallback_answer = (
        f"{agent_spec.agent_name or 'Agent'} отвечает как {agent_spec.target_user or 'универсальный помощник'}."
        f"\nЦель: {agent_spec.main_goal or 'помочь по запросу пользователя'}."
        f"{tool_hint}\n\nЗапрос пользователя: {user_input}"
    )
    return fallback_answer, runtime_info
