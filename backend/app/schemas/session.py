
from typing import Literal
from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.document import Document
from app.schemas.summary import SummaryResponse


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

    display_text: str
    speech_text: str

    source_ids: list[str]
    unclear_ids: list[str]
    warnings: list[str]
