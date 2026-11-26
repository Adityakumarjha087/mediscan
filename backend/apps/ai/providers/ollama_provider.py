"""Local Ollama provider (/api/chat). Vision works with multimodal models such as llava."""

from __future__ import annotations

import base64
from typing import Any

import httpx2

from apps.ai.providers.base import BaseLLMProvider
from apps.ai.types import ImageInput, LLMError

DEFAULT_MODEL = "llama3.2-vision"


class OllamaProvider(BaseLLMProvider):
    name = "ollama"
    supports_vision = True

    def __init__(
        self,
        base_url: str,
        model: str | None = None,
        *,
        http_client: httpx2.Client | None = None,
        timeout: float = 120.0,
    ) -> None:
        self.model = model or DEFAULT_MODEL
        self._base_url = base_url.rstrip("/")
        self._http = http_client or httpx2.Client(timeout=timeout)

    def complete(
        self,
        *,
        system: str,
        user: str,
        images: list[ImageInput] | None = None,
        json_schema: dict[str, Any] | None = None,
        max_tokens: int = 2048,
    ) -> str:
        message: dict[str, Any] = {"role": "user", "content": user}
        if images:
            message["images"] = [base64.b64encode(i.data).decode("ascii") for i in images]
        body: dict[str, Any] = {
            "model": self.model,
            "stream": False,
            "messages": [{"role": "system", "content": system}, message],
            "options": {"num_predict": max_tokens},
        }
        if json_schema is not None:
            body["format"] = json_schema
        try:
            response = self._http.post(f"{self._base_url}/api/chat", json=body)
            response.raise_for_status()
            return str(response.json()["message"]["content"])
        except httpx2.HTTPStatusError as exc:
            raise LLMError(f"Ollama error {exc.response.status_code}") from exc
        except httpx2.HTTPError as exc:
            raise LLMError("Could not reach Ollama") from exc
        except (KeyError, ValueError) as exc:
            raise LLMError("Unexpected Ollama response") from exc
