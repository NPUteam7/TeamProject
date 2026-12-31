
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
    ("만과 원이 섞인 금액", "34만 9,700원", "349,700원", True),
    ("만과 원 사이 띄어쓰기", "2,470,000원", "247만 원", True),
    ("천 단위 금액", "1만 3천원", "13,000원", True),
    ("만 앞자리가 틀린 금액", "35만 9,700원", "349,700원", False),
    ("만 앞자리만 다른 금액", "200만 2,000원", "395만 2,000원", False),
    ("만을 빠뜨린 금액", "247원", "247만 원", False),
    ("전화번호를 번으로 읽음", "129번으로 전화", "보건복지상담센터: 129", True),
    ("잘못된 전화번호", "128번으로 전화", "보건복지상담센터: 129", False),
    ("전화번호가 아닌 횟수", "2번 방문", "사진 2장", False),
    ("법 조문의 비율", "20% 감액", "100분의 20에 해당하는 금액", True),
    ("잘못된 비율", "30% 감액", "100분의 20에 해당하는 금액", False),
    ("금액이 아닌 원", "병원 지원", "신청 안내", True),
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
