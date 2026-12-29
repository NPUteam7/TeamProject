
from datetime import datetime

from sqlalchemy import (
    String,
    Integer,
    Text,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    CheckConstraint,
    func
)

from sqlalchemy.dialects.postgresql import JSONB

from sqlalchemy.orm import (
    Mapped,
    mapped_column,
    relationship
)

from app.database import Base


class DocumentModel(Base):

    __tablename__ = "documents"

    __table_args__ = (
        CheckConstraint(
            "doc_category IN "
            "('license', 'pension', 'health_checkup')",
            name="ck_document_category"
        ),
        CheckConstraint(
            "source_type = 'official'",
            name="ck_document_source_type"
        ),
    )

    doc_id: Mapped[str] = mapped_column(
        String(100),
        primary_key=True
    )

    doc_category: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        index=True
    )

    doc_type: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    doc_year: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True
    )

    source_type: Mapped[str] = mapped_column(
        String(20),
        default="official",
        nullable=False
    )

    source_url: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )

    items: Mapped[list["DocumentItemModel"]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
        passive_deletes=True
    )


class DocumentItemModel(Base):

    __tablename__ = "document_items"

    __table_args__ = (
        UniqueConstraint(
            "doc_id",
            "original_item_id",
            name="uq_document_original_item"
        ),
        CheckConstraint(
            "page >= 1",
            name="ck_item_page"
        ),
        CheckConstraint(
            "type IN ('text', 'table')",
            name="ck_item_type"
        ),
        CheckConstraint(
            "status IN ('ok', 'unclear')",
            name="ck_item_status"
        ),
    )

    item_id: Mapped[str] = mapped_column(
        String(255),
        primary_key=True
    )

    doc_id: Mapped[str] = mapped_column(
        String(100),
        ForeignKey(
            "documents.doc_id",
            ondelete="CASCADE"
        ),
        nullable=False,
        index=True
    )

    original_item_id: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    page: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    section: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    type: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    applies_to: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list
    )

    data: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict
    )

    text: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    document: Mapped["DocumentModel"] = relationship(
        back_populates="items"
    )
