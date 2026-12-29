"""B-only, provisional OpenAI-style wire format. No default network client."""

from dataclasses import asdict, dataclass, field
from hashlib import sha256
import json
from math import isfinite
from time import perf_counter

import httpx
from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, ValidationError

BASE_URL = "https://endpoint.access.furiosa.dev/v1"
MODEL = "furiosa-ai/Qwen3-Embedding-8B"
EXPECTED_DIMENSIONS = {MODEL: 4096}


@dataclass(frozen=True)
class EmbeddingSpace:
    """Names only. Does not create storage or authorize transmission."""

    model: str
    dimension: int
    preprocessing_version: str
    chunking_version: str
    instruction_version: str
    query_instruction: str = ""

    def __post_init__(self):
        if type(self.dimension) is not int or self.dimension <= 0 or not all(
            s.strip() for s in (self.model, self.preprocessing_version,
                               self.chunking_version, self.instruction_version)
        ):
            raise ValueError("incomplete embedding profile")
        if EXPECTED_DIMENSIONS.get(self.model, self.dimension) != self.dimension:
            raise ValueError("model dimension mismatch")

    @property
    def collection_name(self):
        profile = json.dumps(asdict(self), sort_keys=True).encode()
        return "official_" + sha256(profile).hexdigest()

    def prepare(self, role: str, text: str) -> str:
        if role not in {"document", "query"} or not text.strip():
            raise ValueError("invalid embedding input")
        if role == "query" and self.query_instruction:
            return f"Instruct: {self.query_instruction}\nQuery: {text}"
        return text

    def cache_key(self, role: str, text: str) -> str:
        value = self.prepare(role, text)
        return f"{self.collection_name}/{role}/{sha256(value.encode()).hexdigest()}"


class _Row(BaseModel):
    model_config = ConfigDict(strict=True, hide_input_in_errors=True)
    index: int
    embedding: list[FiniteFloat] = Field(min_length=1)


class _Reply(BaseModel):
    model_config = ConfigDict(strict=True, hide_input_in_errors=True)
    model: str
    data: list[_Row]


@dataclass(frozen=True)
class EmbeddingBatch:
    model: str
    vectors: list[list[float]] = field(repr=False)
    response_indices: list[int]
    elapsed_ms: float
    http: dict


class EmbeddingError(Exception):
    """Only report a fixed code, never a request, response body or raw exception."""

    def __init__(self, code: str, elapsed_ms: float, http: dict | None = None):
        super().__init__(code)
        self.code = code
        self.elapsed_ms = elapsed_ms
        self.http = http or {}


def _shape(body: object) -> dict:
    """Report only known field names. Never echo arbitrary response text or vectors."""
    if not isinstance(body, dict):
        return {"root_type": type(body).__name__}
    rows = body.get("data")
    row = rows[0] if isinstance(rows, list) and rows and isinstance(rows[0], dict) else {}
    return {
        "fields": sorted(body.keys() & {"object", "model", "data", "usage", "id", "created"}),
        "row_fields": sorted(row.keys() & {"object", "index", "embedding"}),
        "items": len(rows) if isinstance(rows, list) else None,
    }


def embed(client: httpx.Client, texts: list[str], *, model: str, timeout: float) -> EmbeddingBatch:
    start = perf_counter()

    def elapsed() -> float:
        return round((perf_counter() - start) * 1000, 3)

    if (not model.strip() or not isinstance(texts, list) or not texts
            or any(not isinstance(t, str) or not t.strip() for t in texts)):
        raise EmbeddingError("invalid_input", elapsed())
    # Anonymous offline tests use a reserved .invalid origin. Any authenticated
    # request must match the exact school URL and the observed model.
    origin = str(client.base_url)
    synthetic = (client.base_url.host.endswith(".invalid") and
                 "Authorization" not in client.headers and model != MODEL)
    if not synthetic and (origin != BASE_URL + "/" or model != MODEL):
        raise EmbeddingError("unapproved_endpoint_or_model", elapsed())
    if not isfinite(timeout) or timeout <= 0:
        raise EmbeddingError("invalid_timeout", elapsed())
    try:
        response = client.post(
            "embeddings", json={"model": model, "input": texts}, timeout=timeout,
            follow_redirects=False,
        )
    except httpx.TimeoutException:
        raise EmbeddingError("timeout", elapsed()) from None
    except httpx.RequestError:
        raise EmbeddingError("transport_error", elapsed()) from None
    http = {"status": response.status_code, "elapsed_ms": elapsed()}
    if not response.is_success:
        raise EmbeddingError(f"http_{response.status_code}", elapsed(), http)
    try:
        body = response.json()
        http["shape"] = _shape(body)
        reply = _Reply.model_validate(body)
    except (ValidationError, ValueError):
        raise EmbeddingError("invalid_response", elapsed(), http) from None

    if reply.model != model:
        raise EmbeddingError("model_mismatch", elapsed(), http)
    if len(reply.data) != len(texts):
        raise EmbeddingError("count_mismatch", elapsed(), http)
    indices = [row.index for row in reply.data]
    if sorted(indices) != list(range(len(texts))):
        raise EmbeddingError("invalid_indices", elapsed(), http)
    vectors = [row.embedding for row in sorted(reply.data, key=lambda row: row.index)]
    if len({len(v) for v in vectors}) != 1:
        raise EmbeddingError("dimension_mismatch", elapsed(), http)
    if model in EXPECTED_DIMENSIONS and len(vectors[0]) != EXPECTED_DIMENSIONS[model]:
        http["observed_dimension"] = len(vectors[0])
        raise EmbeddingError("unexpected_dimension", elapsed(), http)
    if any(not any(v) for v in vectors):
        raise EmbeddingError("zero_vector", elapsed(), http)
    return EmbeddingBatch(reply.model, vectors, indices, elapsed(), http)
