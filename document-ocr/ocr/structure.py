"""모델에게 할 질문을 만들고, 답을 구역별 항목으로 정리한다."""

import json
import re
from dataclasses import dataclass, field
from itertools import islice

from ocr.classify import compact
from ocr.schema import BLANK, UNREADABLE

SAME = "〃"
SAMPLE_MARK = "시연용견본"      # 우리가 만든 견본에 찍힌 표시. 안내문의 내용이 아니다
ARROW = re.compile(r"\s*(?:→|➔|➜|⇒|->)\s*")


@dataclass(frozen=True)
class Entry:
    text: str
    applies_to: tuple[str, ...] = ("전체",)
    data: dict = field(default_factory=dict)
    clear: bool = True


UNCLEAR = Entry(UNREADABLE, clear=False)


def make_prompt(form: dict, sections: list[dict]) -> str:
    wanted, notes = [], []
    for section in sections:
        if section["kind"] == "table":
            row = ["칸"] * len(section["columns"])
            wanted.append({"name": section["name"], "columns": section["columns"], "rows": [row, row]})
        else:
            wanted.append({"name": section["name"], "texts": ["· 첫째 문장", "· 둘째 문장"]})
        for name in section.get("merged", ()):
            notes.append(f'- "{section["name"]}" 표의 "{name}" 열은 여러 줄이 한 칸으로 합쳐져 있고 빈칸이 없습니다. '
                         "모든 줄에 그 줄이 속한 칸의 값을 빠짐없이 적으세요.")
        if "hint" in section:
            notes.append(f'- "{section["name"]}" 구역: {section["hint"]}')
    labels = ", ".join(f"[{name}]" for name in form["targets"])
    example = json.dumps({"year": 2000, "sections": wanted}, ensure_ascii=False)
    return f"""사진은 "{form['doc_type']}"의 한 면입니다. 보이는 글자를 위에서부터 그대로 옮겨 적으세요.

규칙:
- 문서 제목과 "시연용 견본" 표시는 적지 마세요.
- 요약하거나 고치거나 추측하지 마세요. 사진에 없는 내용은 적지 마세요.
- 아래 구역만 읽고, 구역 이름은 그대로 쓰세요. 사진에 없는 구역은 빼세요.
- texts에는 글머리표(·) 하나를 반드시 한 줄로 따로 적으세요. 여러 문장을 쉼표로 합치지 마세요. 줄이 바뀌어도 같은 글머리표의 글이면 이어서 적으세요.
- 글 위에 대괄호로 적힌 대상 표시가 보이면, 그 위치에 보이는 글자 그대로 한 줄로 따로 적으세요. 이 문서에 나올 수 있는 표시는 {labels}입니다. 보이지 않으면 적지 마세요.
- 화살표로 이어진 네모 칸들은 "첫 칸 → 둘째 칸"처럼 한 줄로 적으세요.
- 표는 한 줄을 rows의 한 줄로 적으세요. 표가 좌우로 나뉘어 있으면 왼쪽 표를 끝까지 적은 뒤 오른쪽 표를 새로운 줄들로 이어서 적으세요. 좌우를 한 줄에 붙이지 마세요.
- 세로로 합쳐진 칸의 값은 그 칸에 걸친 모든 줄에 똑같이 반복해서 적으세요. 원래 비어 있는 칸은 ""로 적으세요.
- 검은 칸으로 가려진 이름은 "[이름 가림]"으로 적으세요.
- 흐리거나 잘려서 읽을 수 없는 줄이나 칸은 "{UNREADABLE}"으로 적으세요.
- year에는 문서에 적힌 안내 연도를 숫자로 적고, 없으면 null로 적으세요.
{chr(10).join(notes)}

아래 모양의 JSON만 답하세요. 줄바꿈과 들여쓰기 없이 한 줄로 적으세요. 값은 모양을 보여주는 예시입니다.
{example}"""


def make_schema(sections: list[dict]) -> dict:
    """서버가 이 모양의 JSON만 만들게 한다. 칸 수와 구역 이름도 정해 둔다.

    서버는 키를 알파벳순으로 만든다. 구역 이름을 먼저 정하고 내용을 적도록
    내용의 키(rows, texts)는 name보다 뒤에 오는 말로 지었다.
    """
    def item(section):
        text = {"type": "string"}
        if section["kind"] == "table":
            width = len(section["columns"])
            row = {"type": "array", "items": text, "minItems": width, "maxItems": width}
            key, value = "rows", {"type": "array", "items": row}
        else:
            key, value = "texts", {"type": "array", "items": text}
        return {"type": "object", "properties": {"name": {"type": "string", "enum": [section["name"]]}, key: value},
                "required": ["name", key], "additionalProperties": False}

    return {"type": "object", "properties": {
        "year": {"type": ["integer", "null"]},
        "sections": {"type": "array", "items": {"anyOf": [item(s) for s in sections]},
                     "maxItems": len(sections)},      # 상한이 없으면 같은 구역을 끝없이 되풀이한다
    }, "required": ["year", "sections"], "additionalProperties": False}


def _targets(form, label):
    """대상 표시를 정해 둔 값으로 바꾼다. 모르는 대상이면 None."""
    def key(text):
        return re.sub(r"[\s·ㆍ・.]", "", text)

    known = {key(name): values for name, values in form["targets"].items()}
    found = []
    for part in re.split(r"[,/]", label):
        if key(part) not in known:
            return None
        found += known[key(part)]
    return tuple(dict.fromkeys(found))


def _lines(form, section, lines):
    """옮겨 적은 줄을 항목으로 나눈다. 대상은 바로 위에 나온 표시를 따른다."""
    titles = {compact(form["doc_type"])}
    for name in (s["name"] for page in form["pages"] for s in page["sections"]):
        titles |= {compact(name), compact(name.split(">")[-1])}
    applies_to, entries = ("전체",), []
    pieces = []
    for line in lines if isinstance(lines, list) else []:
        if not isinstance(line, str):
            pieces.append(UNREADABLE)
            continue
        if pieces and line.lstrip().startswith("(") and not re.search(r"\]\s*$", pieces[-1]):
            pieces[-1] += " " + line.strip()        # 앞 문장에 딸린 괄호 설명
            continue
        pieces += [p for p in re.split(r"(?:^|(?<=[\s,]))[·•ㆍ▪■]\s+", line) if p.strip(" ,")]
    for piece in pieces:
        text = re.sub(r"^\s*[·•ㆍ▪■]\s*", "", " ".join(piece.split())).rstrip(",")
        if compact(text) in titles or compact(text).startswith(SAMPLE_MARK):
            continue        # 제목만 옮겨 적은 줄
        label = re.match(r"\[([^\]]+)\]\s*", text)
        if label and "가림" not in label[1]:
            found = _targets(form, label[1])
            rest = text[label.end():]
            if found or not rest:
                applies_to, text = found, rest
            if not text:
                continue
        if UNREADABLE in text or applies_to is None:
            entries.append(UNCLEAR)
            continue
        data = {}
        if section["kind"] == "steps":
            steps = [s for s in ARROW.split(text) if s]
            if len(steps) > 1:
                data = {f"단계{n}": step for n, step in enumerate(steps, 1)}
                text = " → ".join(steps)
        entries.append(Entry(text, applies_to, data))
    return entries


def _split_tables(rows, width):
    """좌우로 붙은 표를 한 줄로 이어 적었으면 왼쪽 표, 오른쪽 표 순서로 나눈다."""
    if not rows or any(not isinstance(r, list) or len(r) % width for r in rows):
        return [rows]
    count = max(len(r) for r in rows) // width
    return [[r[i * width:(i + 1) * width] for r in rows if len(r) > i * width] for i in range(count)]


def _groups(cells, start=0):
    """값이 합쳐진 칸의 가운데 줄에 적혔다고 볼 때, 줄 수가 꼭 맞는 모든 나누기."""
    if start == len(cells):
        yield []
        return
    at = next((i for i in range(start, len(cells)) if cells[i]), None)
    if at is None:
        return
    before = at - start
    for size in {2 * before + 1, 2 * before + 2, max(1, 2 * before)}:
        end = start + size
        if at < end <= len(cells) and not any(cells[at + 1:end]):
            for rest in _groups(cells, end):
                yield [cells[at]] * size + rest


def _fill_same(cells):
    known = []
    for cell in cells:
        known.append((known[-1] or None if known else None) if cell == SAME else cell)
    return known


def _fill_merged(cells):
    """합쳐진 칸의 값을 모든 줄에 채운다. 하나로 정해지지 않는 줄은 추측하지 않고 None."""
    known = _fill_same(cells)
    if None in known or UNREADABLE in known:
        return [cell or None for cell in known]
    ways = list(islice(_groups(known), 1000))
    if len(ways) == 1000:
        return [cell or None for cell in known]
    if known and known[0]:      # 값을 칸의 첫 줄에 적었을 수도 있다
        down = []
        for cell in known:
            down.append(cell or down[-1])
        ways.append(down)
    if ways:
        return [values[0] if len(set(values)) == 1 else None for values in zip(*ways)]
    result = []
    for i, cell in enumerate(known):
        near = {next((c for c in reversed(known[:i]) if c), None), next((c for c in known[i + 1:] if c), None)}
        near.discard(None)
        result.append(cell or (near.pop() if len(near) == 1 else None))
    return result


def _is_header(row, columns):
    """머리글 줄인지 본다. 한 칸쯤 잘못 읽어도 알아본다."""
    return sum(compact(c) == compact(n) for c, n in zip(row, columns)) * 2 > len(columns)


def _rows(section, rows):
    columns, entries = section["columns"], []
    merged = section.get("merged", ())
    for table in _split_tables(rows if isinstance(rows, list) else [], len(columns)):
        good = [[c.strip() for c in r] if isinstance(r, list) and len(r) == len(columns)
                and all(isinstance(c, str) for c in r) else None for r in table]
        good = [r for r in good if r is None or (any(r) and not _is_header(r, columns))]
        for i, name in enumerate(columns):
            fill = _fill_merged if name in merged else _fill_same
            for row, cell in zip(good, fill([r[i] if r else UNREADABLE for r in good])):
                if row:
                    row[i] = cell
        for cells in good:
            if cells is None:
                entries.append(UNCLEAR)
                continue
            if not cells[0] or any(c is None or UNREADABLE in c for c in cells):
                entries.append(UNCLEAR)
                continue
            data = {name: cell or BLANK for name, cell in zip(columns, cells)}
            # "위암 (40세 이상)"처럼 끝의 괄호에 대상이 적힌 열이 있는 표
            target = re.search(r"\(([^()]*\d+세[^()]*)\)$", data.get(section.get("target_column"), ""))
            entries.append(Entry(", ".join(f"{k}: {v}" for k, v in data.items()),
                                 (" ".join(target[1].split()),) if target else ("전체",), data))
    return entries


def parse_answer(form: dict, sections: list[dict], answer: dict) -> dict[str, list[Entry]]:
    """구역 이름별 항목 목록. 답에 없는 구역은 빈 목록이다."""
    raw = answer.get("sections")
    given = {}
    for item in raw if isinstance(raw, list) else []:
        if isinstance(item, dict) and isinstance(item.get("name"), str):
            before = given.setdefault(compact(item["name"]), item)
            # 한 구역을 여러 번 나눠 적었으면 이어 붙인다. 똑같이 되풀이한 것은 뺀다.
            texts, more = before.get("texts"), item.get("texts")
            if before is not item and isinstance(texts, list) and isinstance(more, list) and more != texts[-len(more):]:
                given[compact(item["name"])] = dict(before, texts=texts + more)
    result = {}
    for section in sections:
        item = given.get(compact(section["name"]), {})
        if section["kind"] == "table":
            result[section["name"]] = _rows(section, item.get("rows"))
        else:
            result[section["name"]] = _lines(form, section, item.get("texts"))
    return result


def find_year(answers: list[dict], readings: list[dict[str, list[Entry]]]) -> int | None:
    """모델이 말한 연도가 읽은 글에도 있을 때만 쓴다."""
    text = compact(" ".join(e.text for r in readings for entries in r.values() for e in entries))
    for answer in answers:
        year = answer.get("year")
        # "2017년"처럼 적기도 하고 "2017. 04. 26"처럼 적기도 한다.
        if isinstance(year, int) and 1900 <= year <= 2100 and re.search(
                rf"(?<!\d){year}(?:년|[.\-/]\d{{1,2}}[.\-/]\d)", text):
            return year
    return None
