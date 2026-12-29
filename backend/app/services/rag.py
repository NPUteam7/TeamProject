import sys

from datetime import date
from functools import lru_cache
from pathlib import Path

import httpx

from app.config import NPU_API_KEY
from app.schemas.rag import RetrievedChunk

# B의 공식 자료 검색 코드를 불러온다. b_official 안의 파일은 고치지 않는다
B_OFFICIAL = Path(__file__).resolve().parents[3] / "b_official"
sys.path.append(str(B_OFFICIAL))

import example_c41 as b_search  # noqa: E402
from dajeongi_knowledge.embedding import BASE_URL, MODEL  # noqa: E402


DOMAINS = {
    "license": "driving_license",
    "pension": "basic_pension",
    "health_checkup": "health_screening"
}


# 공식 자료를 메모리에 한 번만 올린다. b_official/data가 없으면 오류가 난다
@lru_cache
def load_index():

    index = b_search.api.Portable(B_OFFICIAL / "data")
    index.start_db()

    return index


def _describe_change(change: dict) -> str:

    parts = [
        f"{change['effective_from']}부터: {change['change']}",
        f"이전: {change['previous']}" if change["previous"] else "",
        change["transition"] or ""
    ]

    return " ".join(part for part in parts if part)


# 질문과 관련된 공식 자료를 찾는다. 찍은 문서의 내용은 보내지 않는다
def search_official(
    question: str,
    doc_category: str,
    is_current=lambda: True
) -> list[RetrievedChunk]:

    index = load_index()
    domain = DOMAINS[doc_category]

    with httpx.Client(
        base_url=BASE_URL,
        headers={"Authorization": f"Bearer {NPU_API_KEY}"},
        follow_redirects=False
    ) as client:

        record, packet = b_search.search(
            index,
            # focus를 빼면 B의 코드가 멈추므로 빈 목록을 넣는다
            [dict(ref="q", domain=domain, query=question, focus=[])],
            as_of=date.today(),
            current=is_current,
            rights=lambda key: key in index.cards,
            authorize=lambda row: (
                row["domain"] == domain
                and row["clause"] == question
            ),
            authorize_batch=lambda request: (
                request["body"] == {"model": MODEL, "input": [question]}
            ),
            client=client,
            compact=True
        )

    scores = record["clauses"][0].get("scores", {})

    return [
        RetrievedChunk(
            chunk_id=card["evidence_id"],
            doc_id=card["url"],
            title=card["title"],
            section=card["section"],
            agency=card["agency"],
            text=card["content"],
            changes=[
                _describe_change(change)
                for change in card["change_meta"]["changes"]
                if change["status"] == "current"
            ],
            source_type="official",
            source_url=card["url"],
            page=card["page"] if type(card["page"]) is int else None,
            score=scores[card["evidence_id"]]
        )
        for card in packet["evidence"]
    ]
