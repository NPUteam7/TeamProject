
from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.schemas.document import DocumentItem


class OfficialDocumentItem(DocumentItem):

    item_id: str


class OfficialDocumentResponse(BaseModel):

    doc_id: str
    doc_category: str
    doc_type: str
    doc_year: int | None = None
    source_type: Literal["official"]
    source_url: str | None = None

    created_at: datetime
    updated_at: datetime

    total_items: int
    items: list[OfficialDocumentItem]


class OfficialDocumentListItem(BaseModel):

    doc_id: str
    doc_category: str
    doc_type: str
    doc_year: int | None = None
    source_url: str | None = None

    created_at: datetime
    updated_at: datetime


class OfficialDocumentListResponse(BaseModel):

    total_documents: int
    documents: list[OfficialDocumentListItem]


class OfficialDocumentSaveResponse(BaseModel):

    status: Literal["success"]
    doc_id: str
    total_items: int
    valid_items: int
    unclear_items: int
    item_ids: list[str]
