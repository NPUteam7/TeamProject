
import json
from pathlib import Path

from app.schemas.rag import RetrievedChunk


BASE_DIR = Path(__file__).resolve().parents[2]

MOCK_DATA_PATH = (
    BASE_DIR / "data" / "mock_knowledge.json"
)

IS_MOCK = True


def search_documents(
    question: str,
    top_k: int = 3
) -> list[RetrievedChunk]:

    question = question.strip().lower()

    if not question:
        return []

    with open(
        MOCK_DATA_PATH,
        "r",
        encoding="utf-8"
    ) as file:
        documents = json.load(file)

    results = []

    for document in documents:

        keywords = document["keywords"]

        matched_count = sum(
            1 for keyword in keywords
            if keyword.lower() in question
        )

        # 관련 키워드가 없는 문서는 제외
        if matched_count == 0:
            continue

        score = matched_count / len(keywords)

        chunk = RetrievedChunk(
            chunk_id=document["chunk_id"],
            doc_id=document["doc_id"],
            title=document["title"],
            text=document["text"],
            source_type=document["source_type"],
            source_url=document["source_url"],
            doc_year=document["doc_year"],
            page=document["page"],
            score=score
        )

        results.append(chunk)

    # 관련도 점수가 높은 순서로 정렬
    results.sort(
        key=lambda item: item.score,
        reverse=True
    )

    return results[:top_k]
