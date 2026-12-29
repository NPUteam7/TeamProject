
from fastapi import APIRouter, HTTPException

from app.schemas.document import Document
from app.schemas.summary import SummaryResponse
from app.services.summary import summarize_document


router = APIRouter(
    prefix="/summarize",
    tags=["Summary"]
)

# response_model=SummaryResponse -> API 응답을 정의햔 형식에 맞도록 검증해 주는 기능
@router.post("", response_model=SummaryResponse)
def create_summary(document: Document):

    try:
        return summarize_document(document)

    except Exception as e:
        print(f"Summary error: {type(e).__name__}")
    print(f"Error detail: {e}")

    raise HTTPException(
        status_code=502,
        detail="문서 요약 생성에 실패했습니다."
    )
