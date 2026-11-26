"""Anthropic Claude provider (official `anthropic` SDK, vision + structured outputs)."""

from __future__ import annotations

import base64
from typing import Any, Literal, cast

import anthropic
from anthropic.types.beta import (
    BetaContentBlockParam,
    BetaImageBlockParam,
    BetaMessageParam,
    BetaOutputConfigParam,
)

from apps.ai.providers.base import BaseLLMProvider
from apps.ai.types import ImageInput, LLMError

DEFAULT_MODEL = "claude-opus-5-5"
FALLBACK_BETA = "server-side-fallback-2026-07-01"


def _image_block(img: ImageInput) -> BetaImageBlockParam:
    media_type = cast(Literal["image/jpeg", "image/png", "image/gif", "image/webp"], img.media_type)
    return {
        "type": "image",
        "source": {
            "type": "base64",
            "media_type": media_type,
            "data": base64.standard_b64encode(img.data).decode("ascii"),
        },
    }


class AnthropicProvider(BaseLLMProvider):
    name = "anthropic"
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
            raise LLMError("ANTHROPIC_API_KEY is not set")
        self.model = model or DEFAULT_MODEL
        kwargs: dict[str, Any] = {"api_key": api_key, "timeout": timeout, "max_retries": 2}
        if http_client is not None:
            kwargs["http_client"] = http_client
        self._client = anthropic.Anthropic(**kwargs)

    def complete(
        self,
        *,
        system: str,
        user: str,
        images: list[ImageInput] | None = None,
        json_schema: dict[str, Any] | None = None,
        max_tokens: int = 2048,
    ) -> str:
        content: list[BetaContentBlockParam] = [_image_block(img) for img in images or []]
        content.append({"type": "text", "text": user})
        output_config: BetaOutputConfigParam = {"effort": "medium"}
        if json_schema is not None:
            output_config["format"] = {"type": "json_schema", "schema": json_schema}
        messages: list[BetaMessageParam] = [{"role": "user", "content": content}]
        try:
            response = self._client.beta.messages.create(
                model=self.model,
                max_tokens=max_tokens,
                system=system,
                messages=messages,
                output_config=output_config,
                betas=[FALLBACK_BETA],
                fallbacks="default",
            )
        except anthropic.RateLimitError as exc:
            raise LLMError("Anthropic rate limit exceeded") from exc
        except anthropic.APIStatusError as exc:
            raise LLMError(f"Anthropic API error {exc.status_code}") from exc
        except anthropic.APIConnectionError as exc:
            raise LLMError("Could not reach the Anthropic API") from exc
        if response.stop_reason == "refusal":
            raise LLMError("The model declined this request")
        text = "".join(block.text for block in response.content if block.type == "text")
        if not text.strip():
            raise LLMError("Anthropic returned an empty response")
        return text
