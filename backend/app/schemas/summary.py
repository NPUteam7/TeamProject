
from typing import Literal

from pydantic import BaseModel, Field


# 화면에 표시할 개별 정보 항목
class DisplayItem(BaseModel):

    label: str = Field(min_length=1)

    value: str = Field(min_length=1)

    source_ids: list[str] = Field(
        default_factory=list
    )


# 음성으로 읽을 문장 하나
class SpeechItem(BaseModel):

    text: str = Field(min_length=1)

    source_ids: list[str] = Field(
        default_factory=list
    )


# LLM이 생성하는 구조화된 요약
class GeneratedSummary(BaseModel):

    display_title: str = Field(min_length=1)

    display_items: list[DisplayItem] = Field(
        min_length=1
    )

    speech_items: list[SpeechItem] = Field(
        min_length=1
    )


# 백엔드가 최종 반환하는 요약
class SummaryResponse(BaseModel):

    status: Literal[
        "success",
        "insufficient_data",
        "validation_failed",
        "generation_failed"
    ]

    doc_id: str
    doc_type: str

    # 기존 코드와의 호환성을 위해 유지
    summary: str

    # 화면 출력용
    display_title: str = ""

    display_items: list[DisplayItem] = Field(
        default_factory=list
    )

    display_text: str = ""

    # 음성 안내용
    speech_text: str = ""

    # 근거 및 경고 정보
    source_ids: list[str]

    unclear_ids: list[str]

    warnings: list[str]
