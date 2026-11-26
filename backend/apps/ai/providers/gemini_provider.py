"""Google Gemini provider (REST generateContent API over httpx2)."""

from __future__ import annotations

import base64
from typing import Any

import httpx2

from apps.ai.providers.base import BaseLLMProvider
from apps.ai.types import ImageInput, LLMError

DEFAULT_MODEL = "gemini-2.5-flash"
BASE_URL = "https://generativelanguage.googleapis.com/v1beta"


class GeminiProvider(BaseLLMProvider):
    name = "gemini"
    supports_vision = True

    def __init__(
        self,
        api_key: str,
        model: str | None = None,
        *,
        http_client: httpx2.Client | None = None,
        timeout: float = 60.0,
    ) -> None:
        if not api_key:
            raise LLMError("GEMINI_API_KEY is not set")
        self.model = model or DEFAULT_MODEL
        self._api_key = api_key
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
        parts: list[dict[str, Any]] = [
            {
                "inline_data": {
                    "mime_type": img.media_type,
                    "data": base64.b64encode(img.data).decode("ascii"),
                }
            }
            for img in images or []
        ]
        parts.append({"text": user})
        generation: dict[str, Any] = {"maxOutputTokens": max_tokens}
        if json_schema is not None:
            generation["responseMimeType"] = "application/json"
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": generation,
        }
        try:
            response = self._http.post(
                f"{BASE_URL}/models/{self.model}:generateContent",
                headers={"x-goog-api-key": self._api_key},
                json=body,
            )
            response.raise_for_status()
            data = response.json()
            return "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"])
        except httpx2.HTTPStatusError as exc:
            raise LLMError(f"Gemini API error {exc.response.status_code}") from exc
        except httpx2.HTTPError as exc:
            raise LLMError("Could not reach the Gemini API") from exc
        except (KeyError, IndexError, ValueError) as exc:
            raise LLMError("Unexpected Gemini response") from exc
