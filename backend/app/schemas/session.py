
from typing import Literal
from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.document import Document
from app.schemas.summary import (
    SummaryResponse,
    DisplayItem
)


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class SessionData(BaseModel):
    session_id: str
    created_at: datetime
    updated_at: datetime

    document: Document | None = None
    license_type: str | None = None
    summary: SummaryResponse | None = None

    # 같은 문서를 다시 찍은 횟수
    retake_count: int = 0

    history: list[ChatMessage] = Field(
        default_factory=list
    )


class SessionResponse(BaseModel):
    status: str
    session_id: str
    created_at: datetime
    updated_at: datetime

    has_document: bool
    doc_id: str | None = None
    doc_category: str | None = None

    requires_license_selection: bool = False

    license_type: str | None = None
    has_summary: bool
    history_count: int


class LicenseRequest(BaseModel):
    license_type: Literal["1종", "2종", "모름"]



class LicenseSummaryResponse(BaseModel):

    status: str

    session_id: str

    doc_category: str

    license_type: str | None = None

    # 화면 출력용
    display_title: str = ""

    display_items: list[DisplayItem] = Field(
        default_factory=list
    )

    display_text: str

    # 음성 안내용
    speech_text: str

    # 근거 및 경고 정보
    source_ids: list[str]

    unclear_ids: list[str]

    warnings: list[str]
