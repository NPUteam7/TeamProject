"""두 모델의 결과를 비교하고 값의 형식을 검사한다."""

import re
import unicodedata
from dataclasses import replace
from difflib import SequenceMatcher

from ocr.classify import compact
from ocr.schema import BLANK
from ocr.structure import UNCLEAR, Entry

CONDITIONS = ("제외", "불가", "가능", "필수", "이내", "이상", "이하", "이전", "이후", "초과", "미만",
              "한함", "한하여", "면제", "무료", "별도", "대체", "아님", "않", "없")
# 잘못 읽으면 엉뚱한 곳을 안내하게 되는 기관 이름. 실제로 "경찰서"를 "검찰서"로 읽은 적이 있다.
PLACES = ("경찰서", "시험장", "민원실", "공단", "지사", "센터", "보건소", "검진기관", "병원", "의원")
# 시도와 운전면허시험장이 있는 지역. 실제로 "광양"을 "공양"으로 읽은 적이 있다.
REGIONS = ("서울", "부산", "대구", "인천", "광주", "대전", "울산", "세종", "경기", "강원", "충북", "충남",
           "전북", "전남", "경북", "경남", "제주", "강남", "도봉", "강서", "용인", "안산", "의정부", "춘천",
           "강릉", "원주", "태백", "청주", "충주", "예산", "전주", "나주", "광양", "문경", "포항", "마산", "창원")
PHONE = re.compile(r"(?:0\d{1,2}-\d{3,4}-\d{4}|1\d{3}-\d{4})(?:[-~]\d{1,4})?|1\d{2,3}")
SIMILAR = 0.6


def normalize(text: str) -> str:
    text = compact(unicodedata.normalize("NFKC", text))
    return re.sub(r"(?<=\d),(?=\d{3})", "", text)


def critical(text: str):
    """금액, 날짜, 전화번호에 들어가는 숫자와 조건을 나타내는 말, 기관과 지역 이름만 뽑는다."""
    text = normalize(text)
    return re.findall(r"\d+(?:\.\d+)?", text), [text.count(word) for word in CONDITIONS + PLACES + REGIONS]


def has_critical(entry: Entry) -> bool:
    numbers, words = critical(entry.text)
    return bool(numbers or any(words) or entry.applies_to != ("전체",))


def valid_format(entry: Entry) -> bool:
    """있을 수 없는 날짜, 시각, 전화번호, 금액을 찾는다."""
    text = normalize(entry.text)
    if any(not 1 <= int(m) <= 12 for m in re.findall(r"(\d+)월", text)):
        return False
    if any(not 1 <= int(d) <= 31 for d in re.findall(r"월(\d+)일", text)):
        return False
    if any(int(h) > 24 or int(m) > 59 for h, m in re.findall(r"(\d{1,2}):(\d{2})(?!\d)", text)):
        return False
    if re.search(r"\d{1,3},\d{1,2}(?!\d)원|\d,\d{4,}원", entry.text):
        return False
    phone = entry.data.get("전화번호")
    return phone in (None, BLANK) or bool(PHONE.fullmatch(normalize(phone)))


def same(a: Entry, b: Entry, table: bool) -> bool:
    if table:
        return {k: normalize(v) for k, v in a.data.items()} == {k: normalize(v) for k, v in b.data.items()}
    return (set(a.applies_to) == set(b.applies_to) and critical(a.text) == critical(b.text)
            and len(a.data) == len(b.data))


def _pair(first, second, key):
    """같은 문장끼리 짝을 짓는다. 짝이 없으면 None을 붙인다.

    key: 표에서 줄을 구별하는 열의 이름. 글이면 None.
    """
    left = list(range(len(second)))
    pairs = []
    for a in first:
        best, score = None, SIMILAR
        for i in left:
            b = second[i]
            if key:
                value = float(normalize(a.data.get(key, a.text)) == normalize(b.data.get(key, b.text)))
            else:
                value = SequenceMatcher(None, normalize(a.text), normalize(b.text), autojunk=False).ratio()
                value += 0.01 * (set(a.applies_to) == set(b.applies_to))
            if value > score:
                best, score = i, value
        if best is not None:
            left.remove(best)
        pairs.append((a, second[best] if best is not None else None))
    return pairs, [second[i] for i in left]


def compare(section: dict, first: list[Entry], second: list[Entry] | None):
    """첫 번째 모델의 결과를 검사해 (항목, 문제가 있는지)를 돌려준다.

    second가 None이면 두 번째 모델이 답하지 못한 것이다.
    """
    table = section["kind"] == "table"
    result = []
    if second is None:
        for a in first:
            result.append(a if a.clear and valid_format(a) and not has_critical(a) else UNCLEAR)
        extra = []
    else:
        pairs, extra = _pair(first, second, section.get("key", section["columns"][0]) if table else None)
        for a, b in pairs:
            good = a.clear and b is not None and b.clear and same(a, b, table) and valid_format(a)
            result.append(replace(a) if good else UNCLEAR)
    # 한쪽에만 있는 항목도 빠진 내용으로 보고 남긴다.
    result += [UNCLEAR for _ in extra]
    if table and "rows" in section and len(first) != section["rows"] and UNCLEAR not in result:
        result.append(UNCLEAR)
    return result, not result or any(not e.clear for e in result)
