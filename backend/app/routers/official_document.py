
from typing import Literal

from fastapi import (
    APIRouter,
    Depends,
    HTTPException
)

from sqlalchemy.orm import Session

from sqlalchemy.exc import (
    IntegrityError,
    SQLAlchemyError
)

from app.database import get_db

from app.schemas.document import Document

from app.schemas.official_document import (
    OfficialDocumentItem,
    OfficialDocumentResponse,
    OfficialDocumentListResponse,
    OfficialDocumentSaveResponse
)

from app.services.official_document import (
    save_official_document,
    get_official_document,
    list_official_documents,
    get_official_item,
    DocumentAlreadyExistsError
)


router = APIRouter(
    prefix="/official",
    tags=["Official Document"]
)


# 1. 공식 문서 등록
@router.post(
    "/documents",
    response_model=OfficialDocumentSaveResponse,
    status_code=201
)
def create_document(
    document: Document,
    db: Session = Depends(get_db)
):

    try:

        return save_official_document(
            db=db,
            document=document
        )

    except DocumentAlreadyExistsError as e:

        raise HTTPException(
            status_code=409,
            detail=str(e)
        )

    except ValueError as e:

        raise HTTPException(
            status_code=400,
            detail=str(e)
        )

    except IntegrityError:

        raise HTTPException(
            status_code=409,
            detail="데이터 중복 또는 제약조건 오류입니다."
        )

    except SQLAlchemyError:

        raise HTTPException(
            status_code=503,
            detail="데이터베이스 저장에 실패했습니다."
        )


# 2. 공식 문서 목록 조회
@router.get(
    "/documents",
    response_model=OfficialDocumentListResponse
)
def get_documents(
    doc_category: Literal[
        "license",
        "pension",
        "health_checkup"
    ] | None = None,
    db: Session = Depends(get_db)
):

    try:

        return list_official_documents(
            db=db,
            doc_category=doc_category
        )

    except SQLAlchemyError:

        raise HTTPException(
            status_code=503,
            detail="데이터베이스 조회에 실패했습니다."
        )


# 3. 공식 문서 상세 조회
@router.get(
    "/documents/{doc_id}",
    response_model=OfficialDocumentResponse
)
def get_document(
    doc_id: str,
    db: Session = Depends(get_db)
):

    try:

        return get_official_document(
            db=db,
            doc_id=doc_id
        )

    except KeyError:

        raise HTTPException(
            status_code=404,
            detail="등록된 공식 문서를 찾을 수 없습니다."
        )

    except SQLAlchemyError:

        raise HTTPException(
            status_code=503,
            detail="데이터베이스 조회에 실패했습니다."
        )


# 4. 공식 문서 세부 항목 조회
@router.get(
    "/items/{item_id}",
    response_model=OfficialDocumentItem
)
def get_item(
    item_id: str,
    db: Session = Depends(get_db)
):

    try:

        return get_official_item(
            db=db,
            item_id=item_id
        )

    except KeyError:

        raise HTTPException(
            status_code=404,
            detail="공식 문서의 근거 항목을 찾을 수 없습니다."
        )

    except SQLAlchemyError:

        raise HTTPException(
            status_code=503,
            detail="데이터베이스 조회에 실패했습니다."
        )
