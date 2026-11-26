import json

import httpx2
import pytest
from django.test import override_settings

from apps.ai import prompts
from apps.ai.providers import build_provider, get_provider, reset_provider_cache
from apps.ai.providers.anthropic_provider import AnthropicProvider
from apps.ai.providers.base import parse_json
from apps.ai.providers.fake import FakeProvider
from apps.ai.providers.gemini_provider import GeminiProvider
from apps.ai.providers.ollama_provider import OllamaProvider
from apps.ai.providers.openai_provider import OpenAIProvider
from apps.ai.safety import has_guardrails
from apps.ai.types import (
    AbnormalFinding,
    ExplainContext,
    ImageInput,
    LLMError,
    QuestionsContext,
)

EXTRACTION_JSON = json.dumps(
    {
        "report_date": "2026-03-01",
        "lab_name": "Mock Lab",
        "tests": [
            {"name": "Hb", "value": 11.0, "unit": "g/dL", "reference_range": "12 - 15.5"},
            {"name": "Glucose", "value": "bad", "unit": "mg/dL", "reference_range": None},
        ],
    }
)
PNG = ImageInput(data=b"\x89PNG fake", media_type="image/png")


def _ctx():
    return ExplainContext(
        language="es",
        biomarker_name="Hemoglobina",
        value=11,
        unit="g/dL",
        flag="low",
        ref_low=12,
        ref_high=15.5,
        is_critical=True,
        chunks=[],
    )


def anthropic_message(text: str, stop_reason: str = "end_turn") -> dict:
    return {
        "id": "msg_1",
        "type": "message",
        "role": "assistant",
        "model": "claude-opus-5-5",
        "content": [{"type": "text", "text": text}],
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": {"input_tokens": 10, "output_tokens": 5},
    }


class Recorder:
    def __init__(self, payload, status=200):
        self.payload = payload
        self.status = status
        self.requests: list[httpx2.Request] = []

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        payload = self.payload(request) if callable(self.payload) else self.payload
        return httpx2.Response(self.status, json=payload)

    def body(self, i: int = -1) -> dict:
        return json.loads(self.requests[i].content)


def anthropic_provider(recorder: Recorder) -> AnthropicProvider:
    client = httpx2.Client(transport=httpx2.MockTransport(recorder))
    return AnthropicProvider(api_key="test-key", http_client=client)


def test_anthropic_extraction_sends_vision_and_schema():
    rec = Recorder(anthropic_message(EXTRACTION_JSON))
    result = anthropic_provider(rec).extract_lab_report("", [PNG])
    body = rec.body()
    assert body["model"] == "claude-opus-5-5"
    assert body["fallbacks"] == "default"
    assert "server-side-fallback-2026-07-01" in rec.requests[-1].headers["anthropic-beta"]
    assert body["output_config"]["format"]["type"] == "json_schema"
    assert body["output_config"]["effort"] == "medium"
    assert "temperature" not in body and "thinking" not in body
    blocks = body["messages"][0]["content"]
    assert blocks[0]["type"] == "image" and blocks[0]["source"]["media_type"] == "image/png"
    assert result.method == "vision-llm"
    assert [t.name for t in result.tests] == ["Hb"]
    assert result.tests[0].ref_low == 12 and result.report_date.isoformat() == "2026-03-01"
    assert result.lab_name == "Mock Lab"


def test_anthropic_explain_sends_guardrails():
    rec = Recorder(anthropic_message("La hemoglobina transporta oxígeno [1]."))
    text = anthropic_provider(rec).explain(_ctx())
    body = rec.body()
    assert has_guardrails(body["system"])
    assert "Spanish" in body["system"]
    assert "CRITICAL" in body["messages"][0]["content"][-1]["text"]
    assert text.startswith("La hemoglobina")


def test_anthropic_questions_and_errors():
    rec = Recorder(anthropic_message('{"questions": ["What does this mean?"]}'))
    ctx = QuestionsContext("en", [AbnormalFinding("LDL", 160, "mg/dL", "high")])
    assert anthropic_provider(rec).doctor_questions(ctx) == ["What does this mean?"]
    assert has_guardrails(rec.body()["system"])

    with pytest.raises(LLMError, match="declined"):
        anthropic_provider(Recorder(anthropic_message("", "refusal"))).explain(_ctx())
    with pytest.raises(LLMError, match="empty"):
        anthropic_provider(Recorder(anthropic_message("  "))).explain(_ctx())
    err = {"type": "error", "error": {"type": "invalid_request_error", "message": "bad"}}
    with pytest.raises(LLMError, match="400"):
        anthropic_provider(Recorder(err, status=400)).explain(_ctx())
    with pytest.raises(LLMError):
        AnthropicProvider(api_key="")


def test_anthropic_rate_limit_and_connection_errors():
    err = {"type": "error", "error": {"type": "rate_limit_error", "message": "slow down"}}
    rec = Recorder(err, status=429)
    client = httpx2.Client(transport=httpx2.MockTransport(rec))
    provider = AnthropicProvider(api_key="k", http_client=client)
    provider._client = provider._client.with_options(max_retries=0)
    with pytest.raises(LLMError, match="rate limit"):
        provider.explain(_ctx())

    def boom(request):
        raise httpx2.ConnectError("down", request=request)

    client = httpx2.Client(transport=httpx2.MockTransport(boom))
    provider = AnthropicProvider(api_key="k", http_client=client)
    provider._client = provider._client.with_options(max_retries=0)
    with pytest.raises(LLMError, match="reach"):
        provider.explain(_ctx())


def openai_completion(text: str) -> dict:
    return {
        "id": "c1",
        "object": "chat.completion",
        "created": 1,
        "model": "gpt-4o",
        "choices": [
            {"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": text}}
        ],
    }


def test_openai_provider():
    rec = Recorder(openai_completion(EXTRACTION_JSON))
    client = httpx2.Client(transport=httpx2.MockTransport(rec))
    provider = OpenAIProvider(api_key="k", http_client=client)
    result = provider.extract_lab_report("Hb 11 g/dL", [PNG])
    body = rec.body()
    assert body["model"] == "gpt-4o"
    assert body["response_format"]["type"] == "json_schema"
    assert body["messages"][0]["role"] == "system"
    assert body["messages"][1]["content"][1]["image_url"]["url"].startswith("data:image/png")
    assert result.tests[0].value == 11.0
    rec.payload = openai_completion("")
    with pytest.raises(LLMError):
        provider.explain(_ctx())
    rec.status = 500
    rec.payload = {"error": {"message": "x"}}
    provider._client = provider._client.with_options(max_retries=0)
    with pytest.raises(LLMError, match="500"):
        provider.explain(_ctx())
    with pytest.raises(LLMError):
        OpenAIProvider(api_key="")


def test_gemini_provider():
    payload = {"candidates": [{"content": {"parts": [{"text": '{"questions": ["Q1?"]}'}]}}]}
    rec = Recorder(payload)
    provider = GeminiProvider(
        api_key="g", http_client=httpx2.Client(transport=httpx2.MockTransport(rec))
    )
    ctx = QuestionsContext("hi", [AbnormalFinding("TSH", 6, "mIU/L", "high")])
    assert provider.doctor_questions(ctx) == ["Q1?"]
    request = rec.requests[-1]
    assert request.headers["x-goog-api-key"] == "g"
    assert "gemini-2.5-flash:generateContent" in str(request.url)
    assert has_guardrails(rec.body()["systemInstruction"]["parts"][0]["text"])
    rec.payload = {"unexpected": True}
    with pytest.raises(LLMError, match="Unexpected"):
        provider.explain(_ctx())
    rec.status = 403
    with pytest.raises(LLMError, match="403"):
        provider.explain(_ctx())
    with pytest.raises(LLMError):
        GeminiProvider(api_key="")


def test_ollama_provider():
    rec = Recorder({"message": {"role": "assistant", "content": "Explained [1]."}})
    provider = OllamaProvider(
        "http://ollama:11434/", http_client=httpx2.Client(transport=httpx2.MockTransport(rec))
    )
    assert (
        provider.complete(system="s", user="u", images=[PNG], json_schema={"a": 1})
        == "Explained [1]."
    )
    body = rec.body()
    assert str(rec.requests[-1].url) == "http://ollama:11434/api/chat"
    assert body["format"] == {"a": 1} and body["messages"][1]["images"]
    rec.payload = {}
    with pytest.raises(LLMError, match="Unexpected"):
        provider.explain(_ctx())
    rec.status = 502
    with pytest.raises(LLMError, match="502"):
        provider.explain(_ctx())

    def boom(request):
        raise httpx2.ConnectError("down", request=request)

    offline = OllamaProvider(
        "http://x", http_client=httpx2.Client(transport=httpx2.MockTransport(boom))
    )
    with pytest.raises(LLMError, match="reach"):
        offline.explain(_ctx())


def test_factory_and_cache(settings):
    assert isinstance(build_provider("fake"), FakeProvider)
    settings.ANTHROPIC_API_KEY = "a"
    settings.OPENAI_API_KEY = "o"
    settings.GEMINI_API_KEY = "g"
    assert build_provider("anthropic").model == "claude-opus-5-5"
    assert build_provider("openai").name == "openai"
    assert build_provider("gemini").name == "gemini"
    assert build_provider("ollama").name == "ollama"
    with pytest.raises(ValueError, match="Unknown"):
        build_provider("nope")
    with override_settings(LLM_PROVIDER="fake"):
        reset_provider_cache()
        assert get_provider() is get_provider()


def test_parse_json_variants():
    assert parse_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert parse_json('Sure! {"a": 2} done') == {"a": 2}
    with pytest.raises(LLMError):
        parse_json("no json here")
    with pytest.raises(LLMError):
        parse_json("[1, 2]")
    with pytest.raises(LLMError):
        parse_json("{broken: }")


def test_text_only_provider_cannot_read_images():
    class TextOnly(OllamaProvider):
        supports_vision = False

    with pytest.raises(LLMError, match="cannot read images"):
        TextOnly("http://x").extract_lab_report("", [PNG])
    with pytest.raises(LLMError):
        FakeProvider().complete(system="", user="")
    assert prompts.QUESTIONS_SCHEMA["required"] == ["questions"]
