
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


# 답변에 쓴 근거의 이름과 주소
class Source(BaseModel):
    title: str
    url: str | None = None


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
    sources: list[Source] = Field(default_factory=list)
    unclear_ids: list[str]
    warnings: list[str]

    history_count: int


# 음성 질문의 답변
class QuestionResponse(BaseModel):
    status: Literal[
        "success",
        "no_evidence",
        "validation_failed",
        "generation_failed",
        "no_speech"
    ]

    # 음성을 글자로 바꾼 질문
    question: str

    display_text: str
    speech_text: str

    sources: list[Source] = Field(default_factory=list)
