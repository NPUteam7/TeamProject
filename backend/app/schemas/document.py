
from typing import Any, Literal
from pydantic import BaseModel, Field


class DocumentItem(BaseModel):
    id: str
    page: int = Field(ge=1)
    section: str
    type: Literal["text", "table"]
    applies_to: list[str]
    data: dict[str, Any] = Field(default_factory=dict)
    text: str
    status: Literal["ok", "unclear"]


class Document(BaseModel):
    doc_id: str

    doc_category: Literal[
        "license",
        "pension",
        "health_checkup"
    ]

    doc_type: str
    doc_year: int | None = None

    source_type: Literal["captured", "official"]
    source_url: str | None = None

    items: list[DocumentItem] = Field(min_length=1)
