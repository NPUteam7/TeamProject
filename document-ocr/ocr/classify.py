"""노트북 OCR 글자로 등록된 양식을 찾는다. 확실하지 않으면 None을 돌려준다."""

import json
import re
from functools import lru_cache
from pathlib import Path

FORMS = Path(__file__).parent / "forms"


def compact(text: str) -> str:
    return re.sub(r"\s+", "", text)


@lru_cache
def load_forms() -> tuple[dict, ...]:
    return tuple(json.loads(p.read_text(encoding="utf-8")) for p in sorted(FORMS.glob("*.json")))


def classify(pages) -> dict | None:
    """pages: 면마다 OcrLine 목록. 첫 면에 제목 단어가 모두 있는 양식을 찾는다.

    같은 안내문의 옛 양식은 제목 단어가 더 많다. 여럿이 맞으면 단어가 가장 많은 양식을 쓴다.
    """
    text = compact("".join(line.text for line in pages[0]))
    found = [f for f in load_forms() if all(compact(k) in text for k in f["title_keywords"])]
    most = max((len(f["title_keywords"]) for f in found), default=0)
    found = [f for f in found if len(f["title_keywords"]) == most]
    return found[0] if len(found) == 1 else None
