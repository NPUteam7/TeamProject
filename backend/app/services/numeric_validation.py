
import re

from decimal import Decimal

from app.schemas.document import DocumentItem

from app.services.date_validation import (
    KOREAN_DATE_PATTERN,
    NUMERIC_DATE_PATTERN,
    extract_dates,
    find_unsupported_dates
)


NUMERIC_PATTERN = re.compile(
    r"(?P<number>\d[\d,]*(?:\.\d+)?)"
    r"\s*"
    r"(?P<unit>개월|시간|년도|년|월|일|세|살|분|"
    r"초|종|회|번|명|장|매|개|%)"
)


# 금액은 "34만 9,700원"처럼 단위가 섞이므로 통째로 읽는다
MONEY_PATTERN = re.compile(
    r"(?:(?P<eok>\d[\d,]*(?:\.\d+)?)\s*억\s*)?"
    r"(?:(?P<man>\d[\d,]*(?:\.\d+)?)\s*만\s*)?"
    r"(?:(?P<cheon>\d[\d,]*(?:\.\d+)?)\s*천\s*)?"
    r"(?P<won>\d[\d,]*(?:\.\d+)?)?\s*원"
)

MONEY_UNITS = {
    "eok": 100_000_000,
    "man": 10_000,
    "cheon": 1_000,
    "won": 1
}


# 날짜는 별도의 날짜 검증 함수에서 처리
def remove_full_dates(text: str) -> str:

    text = KOREAN_DATE_PATTERN.sub(" ", text)
    text = NUMERIC_DATE_PATTERN.sub(" ", text)

    return text


# 일반 수치 추출
def extract_numeric_values(
    text: str
) -> set[tuple[Decimal, str]]:

    values = set()

    # 법 조문의 "100분의 20"은 20%와 같음
    text = re.sub(r"100분의\s*(\d+)", r"\1%", text)

    # "54, 60, 66세"는 54세, 60세, 66세와 같음
    text = re.sub(
        r"(\d{1,3})(?=(?:\s*[,·]\s*\d{1,3})+\s*세)",
        r"\1세",
        text
    )

    # "07:30"은 7시 30분과 같음
    text = re.sub(r"(\d{1,2}):(\d{2})(?!\d)", r"\1시 \2분", text)

    for match in MONEY_PATTERN.finditer(text):

        parts = [
            Decimal(match.group(name).replace(",", "")) * size
            for name, size in MONEY_UNITS.items()
            if match.group(name)
        ]

        # "지원", "병원"처럼 숫자가 없는 "원"은 금액이 아님
        if parts:
            values.add((sum(parts), "원"))

    text = MONEY_PATTERN.sub(" ", text)

    for match in NUMERIC_PATTERN.finditer(text):

        number = match.group("number")
        unit = match.group("unit")

        number = Decimal(
            number.replace(",", "")
        )

        # 단위 정규화
        if unit == "년도":
            unit = "년"

        elif unit == "살":
            unit = "세"

        elif unit == "매":
            unit = "장"

        values.add((number, unit))

    return values


def extract_prices(text: str) -> set[tuple[Decimal, str]]:

    return {
        value for value in extract_numeric_values(text)
        if value[1] == "원"
    }


# 일반 수치 및 날짜 통합 검증
def find_unsupported_values(
    generated_text: str,
    evidence_text: str
) -> set:

    # 1. 날짜 전체 검증
    unsupported_dates = find_unsupported_dates(
        generated_text=generated_text,
        evidence_text=evidence_text
    )

    # 2. 날짜를 제외한 일반 수치 추출
    generated_without_dates = remove_full_dates(
        generated_text
    )

    evidence_without_dates = remove_full_dates(
        evidence_text
    )

    generated_values = extract_numeric_values(
        generated_without_dates
    )

    evidence_values = extract_numeric_values(
        evidence_without_dates
    )

    # "2026년 12월 31일까지"가 근거면 "2026년"만 말해도 허용
    evidence_values |= {
        (Decimal(year), "년")
        for year, _, _ in extract_dates(evidence_text)
        if year is not None
    }

    # 3. 근거에 없는 일반 수치 확인
    unsupported_values = (
        generated_values - evidence_values
    )

    # "129"를 "129번"이라고 말한 전화번호는 숫자가 근거에 있으면 허용
    unsupported_values = {
        (number, unit)
        for number, unit in unsupported_values
        if not (
            unit == "번"
            and number >= 100
            and re.search(rf"(?<!\d){number}(?!\d)", evidence_text)
        )
    }

    # 4. 잘못된 날짜도 검증 실패 목록에 추가
    for year, month, day in unsupported_dates:

        if year is not None:

            date_text = (
                f"{year:04d}-{month:02d}-{day:02d}"
            )

        else:

            date_text = (
                f"{month:02d}-{day:02d}"
            )

        unsupported_values.add(
            (date_text, "date")
        )

    # 5. 최종 검증 결과 반환
    return unsupported_values


# 인용한 항목의 적용 대상과 구역 이름도 근거로 함께 사용
def build_evidence_text(
    items: list[DocumentItem],
    doc_year: int | None = None
) -> str:

    lines = [
        " ".join([*item.applies_to, item.section, item.text])
        for item in items
    ]

    if doc_year is not None:
        lines.append(f"{doc_year}년")

    return "\n".join(lines)
