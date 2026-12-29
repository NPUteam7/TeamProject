
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.exc import IntegrityError

from app.models.document import (
    DocumentModel,
    DocumentItemModel
)

from app.schemas.document import Document

from app.schemas.official_document import (
    OfficialDocumentItem,
    OfficialDocumentResponse,
    OfficialDocumentListItem,
    OfficialDocumentListResponse,
    OfficialDocumentSaveResponse
)


class DocumentAlreadyExistsError(Exception):
    pass


# 1. 공식 문서 저장
def save_official_document(
    db: Session,
    document: Document
) -> OfficialDocumentSaveResponse:

    # 개인 촬영 문서 저장 차단
    if document.source_type != "official":

        raise ValueError(
            "공식 문서만 데이터베이스에 저장할 수 있습니다."
        )

    # 문서 ID 검증
    if (
        not document.doc_id.strip()
        or len(document.doc_id) > 100
        or ":" in document.doc_id
    ):

        raise ValueError(
            "문서 ID가 올바르지 않습니다."
        )

    # 문서 중복 확인
    existing_document = db.get(
        DocumentModel,
        document.doc_id
    )

    if existing_document is not None:

        raise DocumentAlreadyExistsError(
            "이미 등록된 공식 문서입니다."
        )

    # 문서 내부 항목 ID 중복 확인
    original_ids = [
        item.id for item in document.items
    ]

    if len(original_ids) != len(set(original_ids)):

        raise ValueError(
            "문서 내부에 중복된 항목 ID가 있습니다."
        )

    for item in document.items:

        if (
            not item.id.strip()
            or len(item.id) > 100
            or ":" in item.id
        ):

            raise ValueError(
                "문서 항목 ID가 올바르지 않습니다."
            )

    # 문서 기본 정보 생성
    db_document = DocumentModel(
        doc_id=document.doc_id,
        doc_category=document.doc_category,
        doc_type=document.doc_type,
        doc_year=document.doc_year,
        source_type=document.source_type,
        source_url=document.source_url
    )

    item_ids = []

    # 문서 세부 항목 생성
    for item in document.items:

        # 전체 문서에서 고유한 ID 생성
        global_item_id = (
            f"{document.doc_id}:{item.id}"
        )

        db_item = DocumentItemModel(
            item_id=global_item_id,
            doc_id=document.doc_id,
            original_item_id=item.id,
            page=item.page,
            section=item.section,
            type=item.type,
            applies_to=item.applies_to,
            data=item.data,
            text=item.text,
            status=item.status
        )

        db_document.items.append(db_item)

        item_ids.append(global_item_id)

    # 문서와 세부 항목을 하나의 트랜잭션으로 저장
    try:

        db.add(db_document)
        db.commit()

    except IntegrityError:

        db.rollback()
        raise

    except Exception:

        db.rollback()
        raise

    valid_items = sum(
        item.status == "ok"
        for item in document.items
    )

    unclear_items = sum(
        item.status == "unclear"
        for item in document.items
    )

    return OfficialDocumentSaveResponse(
        status="success",
        doc_id=document.doc_id,
        total_items=len(document.items),
        valid_items=valid_items,
        unclear_items=unclear_items,
        item_ids=item_ids
    )


# 2. DB 항목을 API 응답 형식으로 변환
def build_item_response(
    item: DocumentItemModel
) -> OfficialDocumentItem:

    return OfficialDocumentItem(
        id=item.original_item_id,
        item_id=item.item_id,
        page=item.page,
        section=item.section,
        type=item.type,
        applies_to=item.applies_to,
        data=item.data,
        text=item.text,
        status=item.status
    )


# 3. 공식 문서 상세 조회
def get_official_document(
    db: Session,
    doc_id: str
) -> OfficialDocumentResponse:

    statement = (
        select(DocumentModel)
        .options(
            selectinload(DocumentModel.items)
        )
        .where(
            DocumentModel.doc_id == doc_id
        )
    )

    document = db.scalar(statement)

    if document is None:

        raise KeyError(doc_id)

    sorted_items = sorted(
        document.items,
        key=lambda item: (
            item.page,
            item.original_item_id
        )
    )

    items = [
        build_item_response(item)
        for item in sorted_items
    ]

    return OfficialDocumentResponse(
        doc_id=document.doc_id,
        doc_category=document.doc_category,
        doc_type=document.doc_type,
        doc_year=document.doc_year,
        source_type=document.source_type,
        source_url=document.source_url,
        created_at=document.created_at,
        updated_at=document.updated_at,
        total_items=len(items),
        items=items
    )


# 4. 공식 문서 목록 조회
def list_official_documents(
    db: Session,
    doc_category: str | None = None
) -> OfficialDocumentListResponse:

    statement = select(DocumentModel)

    if doc_category is not None:

        statement = statement.where(
            DocumentModel.doc_category == doc_category
        )

    statement = statement.order_by(
        DocumentModel.created_at.desc()
    )

    documents = db.scalars(statement).all()

    results = [
        OfficialDocumentListItem(
            doc_id=document.doc_id,
            doc_category=document.doc_category,
            doc_type=document.doc_type,
            doc_year=document.doc_year,
            source_url=document.source_url,
            created_at=document.created_at,
            updated_at=document.updated_at
        )
        for document in documents
    ]

    return OfficialDocumentListResponse(
        total_documents=len(results),
        documents=results
    )


# 5. 고유 항목 ID를 이용한 원본 근거 조회
def get_official_item(
    db: Session,
    item_id: str
) -> OfficialDocumentItem:

    item = db.get(
        DocumentItemModel,
        item_id
    )

    if item is None:

        raise KeyError(item_id)

    return build_item_response(item)
