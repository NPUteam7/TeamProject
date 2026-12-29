
from typing import Literal
from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    question: str = Field(
        min_length=1,
        max_length=1000
    )


class GeneratedAnswer(BaseModel):
    status: Literal[
        "success",
        "no_evidence"
    ]

    answer: str = Field(min_length=1)
    source_ids: list[str]


class ChatResponse(BaseModel):
    status: Literal[
        "success",
        "no_evidence",
        "validation_failed",
        "generation_failed"
    ]

    session_id: str
    question: str

    doc_category: str
    license_type: str | None = None

    display_text: str
    speech_text: str

    source_ids: list[str]
    unclear_ids: list[str]
    warnings: list[str]

    history_count: int
