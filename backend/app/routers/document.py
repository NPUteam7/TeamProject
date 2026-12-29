# A(김상준) 팀원이 전달한 JSON을 수신.
# 데이터 구조 검증
# 정상 인식된 항목과 그렇지 못한 항목 분리
# 문서 정보와 인식 결과 반환

from fastapi import APIRouter
from app.schemas.document import Document

router = APIRouter(
    prefix="/document",
    tags=["Document"]
)


@router.post("")
def receive_document(document: Document):

    valid_items = [
        item for item in document.items
        if item.status == "ok"
    ]
    # unclear 항목은 AI가 임의로 추측해서 답변하지 않도록 별도 관리할 예정입니다
    unclear_items = [
        item for item in document.items
        if item.status == "unclear"
    ]

    return {
        "status": "success",
        "doc_id": document.doc_id,
        "doc_type": document.doc_type,
        "doc_year": document.doc_year,
        "source_type": document.source_type,
        "total_items": len(document.items),
        "valid_items": len(valid_items),
        "unclear_items": len(unclear_items),
        "unclear_ids": [
            item.id for item in unclear_items
        ]
    }
