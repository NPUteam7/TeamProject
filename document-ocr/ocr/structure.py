"""모델에게 할 질문을 만들고, 답을 구역별 항목으로 정리한다."""

import json
import re
from dataclasses import dataclass, field

from ocr.classify import compact
from ocr.schema import BLANK, UNREADABLE

SAME = "〃"


@dataclass(frozen=True)
class Entry:
    text: str
    applies_to: tuple[str, ...] = ("전체",)
    data: dict = field(default_factory=dict)
    clear: bool = True


UNCLEAR = Entry(UNREADABLE, clear=False)


def make_prompt(form: dict, sections: list[dict]) -> str:
    shapes = {
        "text": {"entries": [{"target": "대상 표시", "text": "문장"}]},
        "steps": {"entries": [{"target": "대상 표시", "text": "문장"}, {"target": "대상 표시", "steps": ["첫 칸", "둘째 칸"]}]},
    }
    wanted = []
    for section in sections:
        if section["kind"] == "table":
            shape = {"columns": section["columns"], "rows": [["칸"] * len(section["columns"])]}
        else:
            shape = shapes[section["kind"]]
        wanted.append({"name": section["name"], **shape})
    example = json.dumps({"year": 2000, "sections": wanted}, ensure_ascii=False)
    targets = ", ".join(form["targets"])
    return f"""사진은 "{form['doc_type']}"의 한 면입니다. 보이는 글자를 그대로 옮겨 적으세요.

규칙:
- 요약하거나 고치거나 추측하지 마세요. 사진에 없는 내용은 적지 마세요.
- 아래 구역만 읽고, 구역 이름은 그대로 쓰세요. 사진에 없는 구역은 빼세요.
- 문장 하나(글머리표 하나)를 entries의 항목 하나로 적으세요. 맨 앞의 글머리표는 빼세요. 여러 줄로 이어진 문장은 한 줄로 합치세요.
- target에는 그 문장에 적용되는 대상 표시를 적으세요. 대상 표시는 바로 위에 있는 [ ] 안의 글자입니다. 표시가 없으면 "모두"로 적으세요. 가능한 대상: {targets}
- 화살표로 이어진 네모 칸들은 steps에 순서대로 적으세요. 문장 안의 화살표는 text에 그대로 두세요.
- 표는 한 줄을 rows의 한 줄로 적으세요. 표가 좌우로 나뉘어 있으면 왼쪽 표를 다 읽은 뒤 오른쪽 표를 이어서 적으세요.
- 세로로 합쳐진 칸은 첫 줄에만 값을 적고 아래 줄에는 "{SAME}"을 적으세요. 원래 비어 있는 칸은 ""로 적으세요.
- 검은 칸으로 가려진 이름은 "[이름 가림]"으로 적으세요.
- 흐리거나 잘려서 읽을 수 없는 문장이나 칸은 "{UNREADABLE}"으로 적으세요.
- year에는 문서에 적힌 안내 연도를 숫자로 적고, 없으면 null로 적으세요.

아래 모양의 JSON만 답하세요. 값은 모양을 보여주는 예시입니다.
{example}"""


def _targets(form, label):
    """대상 표시를 정해 둔 값으로 바꾼다. 모르는 대상이면 None."""
    def key(text):
        return re.sub(r"[\s·ㆍ・.\[\]()]", "", text)

    known = {key(name): values for name, values in form["targets"].items()}
    found = []
    for part in re.split(r"[,/]|\]\s*\[", label or "모두"):
        if key(part) not in known:
            return None
        found += known[key(part)]
    return tuple(dict.fromkeys(found))


def _entry(form, raw):
    if not isinstance(raw, dict):
        return UNCLEAR
    target = raw.get("target") or "모두"
    applies_to = _targets(form, target) if isinstance(target, str) else None
    steps, text = raw.get("steps"), raw.get("text")
    data = {}
    if steps:
        if not isinstance(steps, list) or not all(isinstance(s, str) and s.strip() for s in steps):
            return UNCLEAR
        steps = [s.strip() for s in steps]
        data = {f"단계{n}": step for n, step in enumerate(steps, 1)}
        text = " → ".join(steps)
    if not isinstance(text, str):
        return UNCLEAR
    text = re.sub(r"^\s*[·•ㆍ▪■\-]\s*", "", " ".join(text.split()))
    if not text or UNREADABLE in text or applies_to is None:
        return UNCLEAR
    return Entry(text, applies_to, data)


def _rows(section, rows):
    columns, entries, above = section["columns"], [], None
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, list) or len(row) != len(columns) or not all(isinstance(c, str) for c in row):
            entries.append(UNCLEAR)
            above = None
            continue
        cells = [c.strip() for c in row]
        if SAME in cells:
            if above is None:
                entries.append(UNCLEAR)
                continue
            cells = [above[i] if c == SAME else c for i, c in enumerate(cells)]
        above = cells
        if any(UNREADABLE in c for c in cells) or not cells[0]:
            entries.append(UNCLEAR)
            continue
        data = {name: cell or BLANK for name, cell in zip(columns, cells)}
        entries.append(Entry(", ".join(f"{k}: {v}" for k, v in data.items()), ("전체",), data))
    return entries


def parse_answer(form: dict, sections: list[dict], answer: dict) -> dict[str, list[Entry]]:
    """구역 이름별 항목 목록. 답에 없는 구역은 빈 목록이다."""
    raw = answer.get("sections")
    given = {}
    for item in raw if isinstance(raw, list) else []:
        if isinstance(item, dict) and isinstance(item.get("name"), str):
            given.setdefault(compact(item["name"]), item)
    result = {}
    for section in sections:
        item = given.get(compact(section["name"]), {})
        if section["kind"] == "table":
            result[section["name"]] = _rows(section, item.get("rows"))
        else:
            entries = item.get("entries")
            result[section["name"]] = [_entry(form, e) for e in entries] if isinstance(entries, list) else []
    return result


def find_year(answers: list[dict], readings: list[dict[str, list[Entry]]]) -> int | None:
    """모델이 말한 연도가 읽은 글에도 있을 때만 쓴다."""
    text = compact(" ".join(e.text for r in readings for entries in r.values() for e in entries))
    for answer in answers:
        year = answer.get("year")
        if isinstance(year, int) and 1900 <= year <= 2100 and f"{year}년" in text:
            return year
    return None
