from __future__ import annotations

import logging
import os
from typing import Any

from dotenv import load_dotenv
import requests

from models import ModelConfig
from services.model_registry import get_default_base_url

logger = logging.getLogger(__name__)


class LLMClient:
    def __init__(self) -> None:
        load_dotenv()
        self.base_url = get_default_base_url()
        self.model = os.getenv("OLLAMA_MODEL", "kimi-k2.6:cloud")
        self.enabled = True

    def chat(
        self,
        messages: list[dict[str, Any]],
        temperature: float = 0.2,
        model_config: ModelConfig | None = None,
        system_prompt: str | None = None,
    ) -> dict[str, Any]:
        config = model_config or ModelConfig(
            model_name=self.model,
            base_url=self.base_url,
            temperature=temperature,
        )
        payload_messages = messages
        if system_prompt:
            payload_messages = [{"role": "system", "content": system_prompt}, *messages]
        try:
            logger.info(
                "Calling Ollama model=%s base_url=%s messages=%s temperature=%.2f",
                config.model_name,
                config.base_url,
                len(payload_messages),
                config.temperature,
            )
            response = requests.post(
                f"{config.base_url.rstrip('/')}/api/chat",
                json={
                    "model": config.model_name,
                    "messages": payload_messages,
                    "stream": False,
                    "options": {"temperature": config.temperature},
                },
                timeout=120,
            )
            response.raise_for_status()
            data = response.json()
            content = data.get("message", {}).get("content", "")
            logger.info(
                "Ollama call succeeded model=%s content_length=%s",
                config.model_name,
                len(content),
            )
            return {
                "content": content,
                "provider": config.provider,
                "model_name": config.model_name,
                "base_url": config.base_url,
                "temperature": config.temperature,
            }
        except Exception as exc:  # noqa: BLE001
            logger.exception("Ollama call failed model=%s base_url=%s", config.model_name, config.base_url)
            hint = ""
            if "403" in str(exc) and config.model_name.endswith(":cloud"):
                hint = (
                    " Cloud model returned 403: likely Ollama Cloud access/auth is not available for this model "
                    "in the current local runtime."
                )
            raise RuntimeError(
                "Ollama request failed. Make sure `ollama` is running and the selected model is available. "
                f"Details: {exc}.{hint}"
            ) from exc
