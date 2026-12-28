
from fastapi import APIRouter

from app.schemas.rag import (
    SearchRequest,
    SearchResponse
)

from app.services.rag import (
    search_documents,
    IS_MOCK
)


router = APIRouter(
    prefix="/rag",
    tags=["RAG"]
)


@router.post(
    "/search",
    response_model=SearchResponse
)
def search(request: SearchRequest):

    results = search_documents(
        question=request.question,
        top_k=request.top_k
    )

    return SearchResponse(
        status="success" if results else "no_evidence",
        question=request.question,
        total_results=len(results),
        is_mock=IS_MOCK,
        results=results
    )
