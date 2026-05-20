from __future__ import annotations

import logging
from typing import Any

from dotenv import load_dotenv
import requests

from models import ModelConfig
from services.model_registry import DEFAULT_OLLAMA_MODELS, get_default_base_url

logger = logging.getLogger(__name__)


class LLMClient:
    def __init__(self) -> None:
        load_dotenv()
        self.base_url = get_default_base_url()
        self.model = DEFAULT_OLLAMA_MODELS[0]
        self.enabled = True

    def chat(
        self,
        messages: list[dict[str, Any]],
        temperature: float = 0.2,
        model_config: ModelConfig | None = None,
        system_prompt: str | None = None,
        json_format: bool = False,
        num_predict: int | None = None,
        think: bool | None = None,
        timeout: int = 500,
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
            payload: dict[str, Any] = {
                "model": config.model_name,
                "messages": payload_messages,
                "stream": False,
                "options": {"temperature": config.temperature},
            }
            if json_format:
                payload["format"] = "json"
            if think is not None:
                payload["think"] = think
            if num_predict:
                payload["options"]["num_predict"] = num_predict
            response = requests.post(
                f"{config.base_url.rstrip('/')}/api/chat",
                json=payload,
                timeout=timeout,
            )
            if response.status_code == 404:
                response = self._generate_fallback(config, payload_messages)
            response.raise_for_status()
            data = response.json()
            message = data.get("message", {})
            content = message.get("content", "") or data.get("response", "") or message.get("thinking", "")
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

    def _generate_fallback(self, config: ModelConfig, messages: list[dict[str, Any]]) -> requests.Response:
        prompt = "\n\n".join(f"{item.get('role', 'user')}: {item.get('content', '')}" for item in messages)
        logger.info("Ollama /api/chat returned 404; retrying /api/generate model=%s", config.model_name)
        return requests.post(
            f"{config.base_url.rstrip('/')}/api/generate",
            json={
                "model": config.model_name,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": config.temperature},
            },
            timeout=500,
        )
