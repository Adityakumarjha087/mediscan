"""OpenAI provider (official `openai` SDK; GPT-4o-class vision models)."""

from __future__ import annotations

import base64
from typing import Any

import openai

from apps.ai.providers.base import BaseLLMProvider
from apps.ai.types import ImageInput, LLMError

DEFAULT_MODEL = "gpt-4o"


class OpenAIProvider(BaseLLMProvider):
    name = "openai"
    supports_vision = True

    def __init__(
        self,
        api_key: str,
        model: str | None = None,
        *,
        http_client: Any = None,
        timeout: float = 60.0,
    ) -> None:
        if not api_key:
            raise LLMError("OPENAI_API_KEY is not set")
        self.model = model or DEFAULT_MODEL
        kwargs: dict[str, Any] = {"api_key": api_key, "timeout": timeout, "max_retries": 2}
        if http_client is not None:
            kwargs["http_client"] = http_client
        self._client = openai.OpenAI(**kwargs)

    def complete(
        self,
        *,
        system: str,
        user: str,
        images: list[ImageInput] | None = None,
        json_schema: dict[str, Any] | None = None,
        max_tokens: int = 2048,
    ) -> str:
        parts: list[dict[str, Any]] = [{"type": "text", "text": user}]
        for img in images or []:
            data = base64.b64encode(img.data).decode("ascii")
            parts.append(
                {"type": "image_url", "image_url": {"url": f"data:{img.media_type};base64,{data}"}}
            )
        kwargs: dict[str, Any] = {}
        if json_schema is not None:
            kwargs["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "mediscan_output", "schema": json_schema, "strict": True},
            }
        try:
            response = self._client.chat.completions.create(
                model=self.model,
                max_tokens=max_tokens,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": parts},  # type: ignore[misc,list-item]
                ],
                **kwargs,
            )
        except openai.APIStatusError as exc:
            raise LLMError(f"OpenAI API error {exc.status_code}") from exc
        except openai.APIConnectionError as exc:
            raise LLMError("Could not reach the OpenAI API") from exc
        text = response.choices[0].message.content if response.choices else None
        if not text:
            raise LLMError("OpenAI returned an empty response")
        return text
