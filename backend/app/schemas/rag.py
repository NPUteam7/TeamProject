
from typing import Literal
from pydantic import BaseModel, Field


class SearchRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    doc_category: Literal["license", "pension", "health_checkup"]


class RetrievedChunk(BaseModel):
    chunk_id: str
    doc_id: str
    title: str
    section: str = ""
    agency: str = ""
    text: str

    # 규정이 바뀐 경우 언제부터 무엇이 바뀌었는지
    changes: list[str] = Field(default_factory=list)

    source_type: Literal["captured", "official"]
    source_url: str | None = None
    doc_year: int | None = None
    page: int | None = None
    score: float


class SearchResponse(BaseModel):
    status: Literal["success", "no_evidence"]
    question: str
    total_results: int
    results: list[RetrievedChunk]
