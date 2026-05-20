from __future__ import annotations

import os

from dotenv import load_dotenv

DEFAULT_OLLAMA_MODELS = [
    "qwen3.5:2b",
    "qwen3.5:9b",
]


def get_available_models() -> list[str]:
    return DEFAULT_OLLAMA_MODELS


def get_default_base_url() -> str:
    load_dotenv()
    return os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
