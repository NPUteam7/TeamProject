
from app.services.numeric_validation import (
    find_unsupported_values
)


test_cases = [

    (
        "정상 금액과 날짜",
        "수수료는 13,000원이며 기한은 2026년 12월 31일입니다.",
        "수수료 13,000원, 갱신 기한 2026년 12월 31일",
        True
    ),

    (
        "잘못된 금액",
        "수수료는 15,000원이며 기한은 2026년 12월 31일입니다.",
        "수수료 13,000원, 갱신 기한 2026년 12월 31일",
        False
    ),

    (
        "잘못된 날짜",
        "수수료는 13,000원이며 기한은 2026년 12월 30일입니다.",
        "수수료 13,000원, 갱신 기한 2026년 12월 31일",
        False
    ),

    (
        "잘못된 날짜 조합",
        "신청일은 2026년 1월 20일입니다.",
        "신청 시작일 2026년 1월 10일, 종료일 2026년 2월 20일",
        False
    ),

    (
        "숫자 날짜를 한국어 날짜로 변환",
        "2026년 12월 31일까지 신청하세요.",
        "신청 기한 2026-12-31",
        True
    ),

    (
        "한국어 날짜를 숫자 날짜로 변환",
        "신청 기한은 2026-12-31입니다.",
        "신청 기한 2026년 12월 31일",
        True
    ),

    (
        "날짜와 사진 수량 정상",
        "12월 31일까지 사진 2장을 준비하세요.",
        "2026년 12월 31일까지 사진 2장 준비",
        True
    ),

    (
        "날짜 정상 및 사진 수량 오류",
        "12월 31일까지 사진 3장을 준비하세요.",
        "2026년 12월 31일까지 사진 2장 준비",
        False
    ),

    (
        "존재하지 않는 날짜",
        "2026년 2월 30일까지 신청하세요.",
        "2026년 2월 30일까지 신청",
        False
    ),

    (
        "건강검진 금식 시간 정상",
        "검진 전 8시간 금식하세요.",
        "검진 전 8시간 금식",
        True
    ),

    (
        "건강검진 금식 시간 오류",
        "검진 전 12시간 금식하세요.",
        "검진 전 8시간 금식",
        False
    ),

    (
        "연금 신청 나이 오류",
        "70세 이상 신청 가능합니다.",
        "65세 이상 신청 가능",
        False
    )
]


for name, generated, evidence, expected in test_cases:

    unsupported = find_unsupported_values(
        generated_text=generated,
        evidence_text=evidence
    )

    passed = not unsupported

    assert passed == expected, (
        f"{name} 테스트 실패"
    )

    print(f"[PASS] {name}")
    print(f"원본: {evidence}")
    print(f"생성: {generated}")
    print(f"근거 없는 값: {unsupported}")
    print(f"검증 결과: {passed}")
    print("-" * 40)


print("모든 통합 검증 테스트 성공!")
