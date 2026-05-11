from __future__ import annotations

import os

from dotenv import load_dotenv

DEFAULT_OLLAMA_MODELS = [
    "kimi-k2.6:cloud",
    "deepseek-v4-pro:cloud",
    "glm-5.1:cloud",
    "ibm/granite4.1:8b",
]


def get_available_models() -> list[str]:
    load_dotenv()
    raw = os.getenv("OLLAMA_MODEL_CATALOG", "")
    if not raw.strip():
        return DEFAULT_OLLAMA_MODELS
    models = [item.strip() for item in raw.split(",") if item.strip()]
    return models or DEFAULT_OLLAMA_MODELS


def get_default_base_url() -> str:
    load_dotenv()
    return os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
