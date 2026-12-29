
import re

from datetime import date


# 한국어 날짜 형식
# 예: 2026년 12월 31일, 12월 31일
KOREAN_DATE_PATTERN = re.compile(
    r"(?:(?P<year>\d{4})\s*년\s*)?"
    r"(?P<month>\d{1,2})\s*월\s*"
    r"(?P<day>\d{1,2})\s*일"
)


# 숫자 날짜 형식
# 예: 2026-12-31, 2026.12.31, 2026/12/31
NUMERIC_DATE_PATTERN = re.compile(
    r"(?<!\d)"
    r"(?P<year>\d{4})\s*[-./]\s*"
    r"(?P<month>\d{1,2})\s*[-./]\s*"
    r"(?P<day>\d{1,2})"
    r"(?!\d)"
)


DateValue = tuple[int | None, int, int]


def is_valid_date(
    year: int | None,
    month: int,
    day: int
) -> bool:

    try:

        # 연도가 없는 경우 윤년을 기준으로 검사
        check_year = year if year is not None else 2000

        date(check_year, month, day)

        return True

    except ValueError:

        return False


def extract_dates(text: str) -> set[DateValue]:

    dates = set()

    patterns = [
        KOREAN_DATE_PATTERN,
        NUMERIC_DATE_PATTERN
    ]

    for pattern in patterns:

        for match in pattern.finditer(text):

            year_text = match.group("year")

            year = (
                int(year_text)
                if year_text is not None
                else None
            )

            month = int(match.group("month"))
            day = int(match.group("day"))

            dates.add((year, month, day))

    return dates


def find_unsupported_dates(
    generated_text: str,
    evidence_text: str
) -> set[DateValue]:

    generated_dates = extract_dates(
        generated_text
    )

    evidence_dates = extract_dates(
        evidence_text
    )

    unsupported_dates = set()

    for generated_date in generated_dates:

        year, month, day = generated_date

        # 1. 실제로 존재하지 않는 날짜 차단
        if not is_valid_date(year, month, day):

            unsupported_dates.add(generated_date)
            continue

        # 2. 연도까지 완전히 일치하는 날짜
        if generated_date in evidence_dates:

            continue

        # 3. 생성 결과에서 연도가 생략된 경우
        if year is None:

            matched = any(
                evidence_month == month
                and evidence_day == day
                and is_valid_date(
                    evidence_year,
                    evidence_month,
                    evidence_day
                )
                for (
                    evidence_year,
                    evidence_month,
                    evidence_day
                ) in evidence_dates
            )

            if matched:

                continue

        # 4. 근거에서 확인할 수 없는 날짜
        unsupported_dates.add(generated_date)

    return unsupported_dates
