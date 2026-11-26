"""Text embedders for RAG. Default: an offline, deterministic feature-hashing embedder."""

from __future__ import annotations

import hashlib
import itertools
import math
import re
from functools import lru_cache
from typing import Protocol

from django.conf import settings

_TOKEN = re.compile(r"[a-z0-9]+")
_STOP = frozenset(
    [
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "can",
        "for",
        "from",
        "has",
        "have",
        "in",
        "is",
        "it",
        "its",
        "of",
        "on",
        "or",
        "that",
        "the",
        "this",
        "to",
        "with",
        "your",
        "you",
        "was",
        "were",
        "which",
        "when",
        "what",
        "how",
    ]
)


class Embedder(Protocol):
    dim: int

    def embed(self, texts: list[str]) -> list[list[float]]: ...


def _tokens(text: str) -> list[str]:
    words = [w for w in _TOKEN.findall(text.lower()) if w not in _STOP]
    # light stemming keeps "cholesterols"/"cholesterol" together
    return [w[:-1] if len(w) > 4 and w.endswith("s") else w for w in words]


class HashingEmbedder:
    """Signed feature hashing over unigrams + bigrams, L2-normalised (cosine-ready)."""

    def __init__(self, dim: int = 384) -> None:
        self.dim = dim

    def _bucket(self, feature: str) -> tuple[int, float]:
        digest = hashlib.blake2b(feature.encode(), digest_size=8).digest()
        value = int.from_bytes(digest, "little")
        return value % self.dim, 1.0 if (value >> 63) & 1 else -1.0

    def embed_one(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        toks = _tokens(text)
        features = toks + [f"{a}_{b}" for a, b in itertools.pairwise(toks)]
        for feature in features:
            idx, sign = self._bucket(feature)
            vec[idx] += sign * (1.5 if "_" in feature else 1.0)
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_one(t) for t in texts]


class OpenAIEmbedder:  # pragma: no cover - requires network + API key
    def __init__(self, dim: int = 384) -> None:
        from openai import OpenAI

        self.dim = dim
        self._client = OpenAI(api_key=settings.OPENAI_API_KEY)

    def embed(self, texts: list[str]) -> list[list[float]]:
        result = self._client.embeddings.create(
            model="text-embedding-3-small", input=texts, dimensions=self.dim
        )
        return [item.embedding for item in result.data]


@lru_cache(maxsize=1)
def get_embedder() -> Embedder:
    if settings.EMBEDDING_PROVIDER == "openai" and settings.OPENAI_API_KEY:  # pragma: no cover
        return OpenAIEmbedder(settings.EMBEDDING_DIM)
    return HashingEmbedder(settings.EMBEDDING_DIM)
