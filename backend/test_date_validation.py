
from app.services.date_validation import (
    find_unsupported_dates
)


test_cases = [

    (
        "정상 날짜",
        "2026년 12월 31일",
        "2026년 12월 31일",
        True
    ),

    (
        "날짜 형식 변환",
        "2026-12-31",
        "2026년 12월 31일",
        True
    ),

    (
        "점으로 구분된 날짜",
        "2026.12.31",
        "2026년 12월 31일",
        True
    ),

    (
        "슬래시 날짜",
        "2026/12/31",
        "2026년 12월 31일",
        True
    ),

    (
        "연도 생략",
        "12월 31일",
        "2026년 12월 31일",
        True
    ),

    (
        "잘못된 날짜",
        "2026년 12월 30일",
        "2026년 12월 31일",
        False
    ),

    (
        "잘못된 연도",
        "2027년 12월 31일",
        "2026년 12월 31일",
        False
    ),

    (
        "잘못된 날짜 조합",
        "2026년 1월 20일",
        "2026년 1월 10일, 2026년 2월 20일",
        False
    ),

    (
        "존재하지 않는 날짜",
        "2026년 2월 30일",
        "2026년 2월 30일",
        False
    ),

    (
        "정상 윤년 날짜",
        "2028년 2월 29일",
        "2028년 2월 29일",
        True
    ),

    (
        "잘못된 윤년 날짜",
        "2026년 2월 29일",
        "2026년 2월 29일",
        False
    ),

    (
        "근거 없는 연도 추가",
        "2026년 12월 31일",
        "12월 31일",
        False
    ),

    (
        "날짜가 없는 문장",
        "운전면허증을 준비하세요.",
        "운전면허증을 준비하세요.",
        True
    )
]


for name, generated, evidence, expected in test_cases:

    unsupported_dates = find_unsupported_dates(
        generated_text=generated,
        evidence_text=evidence
    )

    passed = not unsupported_dates

    assert passed == expected, (
        f"{name} 테스트 실패"
    )

    print(f"[PASS] {name}")
    print(f"원본: {evidence}")
    print(f"생성: {generated}")
    print(f"검증 결과: {passed}")
    print("-" * 40)


print("모든 날짜 검증 테스트 성공!")
