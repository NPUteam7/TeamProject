
from app.services.numeric_validation import (
    find_unsupported_values
)


test_cases = [
    ("정상 금액", "13,000원", "13,000원", True),
    ("쉼표 차이", "13000원", "13,000원", True),
    ("잘못된 금액", "15,000원", "13,000원", False),
    ("정상 시간", "8시간", "8시간", True),
    ("잘못된 시간", "12시간", "8시간", False),
    ("정상 나이", "65살", "65세", True),
    ("잘못된 나이", "70세", "65세", False),
    ("정상 날짜", "12월 31일", "12월 31일", True),
    ("잘못된 날짜", "12월 30일", "12월 31일", False),
    ("정상 수량", "사진 2장", "사진 2장", True),
    ("잘못된 수량", "사진 3장", "사진 2장", False),
    ("금액 단위 변환", "2만원", "20,000원", True),
]


for name, generated, evidence, expected in test_cases:

    unsupported = find_unsupported_values(
        generated_text=generated,
        evidence_text=evidence
    )

    passed = not unsupported

    assert passed == expected, f"{name} 테스트 실패"

    print(f"[PASS] {name}")
    print(f"원본: {evidence}")
    print(f"생성: {generated}")
    print(f"검증 결과: {passed}")
    print("-" * 40)


print("모든 수치 검증 테스트 성공!")
