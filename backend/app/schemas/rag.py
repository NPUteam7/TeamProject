
from typing import Literal
from pydantic import BaseModel, Field


class SearchRequest(BaseModel):
    question: str = Field(min_length=1)
    top_k: int = Field(default=3, ge=1, le=10)


class RetrievedChunk(BaseModel):
    chunk_id: str
    doc_id: str
    title: str
    text: str
    source_type: Literal["captured", "official"]
    source_url: str | None = None
    doc_year: int | None = None
    page: int | None = None
    score: float


class SearchResponse(BaseModel):
    status: Literal["success", "no_evidence"]
    question: str
    total_results: int
    is_mock: bool
    results: list[RetrievedChunk]
