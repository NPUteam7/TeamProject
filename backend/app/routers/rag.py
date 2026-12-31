
from fastapi import APIRouter

from app.schemas.rag import (
    SearchRequest,
    SearchResponse
)

from app.services.rag import search_official


router = APIRouter(
    prefix="/rag",
    tags=["RAG"]
)


# 검색 결과만 확인하는 용도. 실제 답변은 /session/{id}/question에서 만든다
@router.post(
    "/search",
    response_model=SearchResponse
)
def search(request: SearchRequest):

    results = search_official(
        request.question,
        request.doc_category
    )

    return SearchResponse(
        status="success" if results else "no_evidence",
        question=request.question,
        total_results=len(results),
        results=results
    )
