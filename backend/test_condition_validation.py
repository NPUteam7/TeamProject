
from app.schemas.document import DocumentItem

from app.services.condition_validation import (
    find_license_condition_errors
)


# 1. 테스트용 문서 근거 생성

license_1_item = DocumentItem(
    id="p1-01",
    page=1,
    section="1종 수수료",
    type="table",
    applies_to=["1종"],
    data={"금액": 13000},
    text="1종 면허 수수료는 13,000원입니다.",
    status="ok"
)


license_2_item = DocumentItem(
    id="p1-02",
    page=1,
    section="2종 수수료",
    type="table",
    applies_to=["2종"],
    data={"금액": 15000},
    text="2종 면허 수수료는 15,000원입니다.",
    status="ok"
)


common_item = DocumentItem(
    id="p1-03",
    page=1,
    section="공통 준비물",
    type="text",
    applies_to=["전체"],
    data={"사진": 2},
    text="운전면허증과 사진 2장을 준비하세요.",
    status="ok"
)


unclear_item = DocumentItem(
    id="p2-01",
    page=2,
    section="수수료",
    type="table",
    applies_to=["1종"],
    data={"금액": 20000},
    text="1종 면허 수수료는 20,000원입니다.",
    status="unclear"
)


all_items = [
    license_1_item,
    license_2_item,
    common_item
]


# 2. 테스트 케이스 정의

test_cases = [

    (
        "1종 정상 수수료",
        "1종 면허 수수료는 13,000원입니다.",
        all_items,
        "1종",
        True
    ),

    (
        "2종 정상 수수료",
        "2종 면허 수수료는 15,000원입니다.",
        all_items,
        "2종",
        True
    ),

    (
        "1종 수수료에 2종 금액 적용",
        "1종 면허 수수료는 15,000원입니다.",
        all_items,
        "1종",
        False
    ),

    (
        "2종 수수료에 1종 금액 적용",
        "2종 면허 수수료는 13,000원입니다.",
        all_items,
        "2종",
        False
    ),

    (
        "선택하지 않은 면허 종류 안내",
        "2종 면허 수수료는 15,000원입니다.",
        all_items,
        "1종",
        False
    ),

    (
        "선택한 면허 종류 생략",
        "수수료는 13,000원입니다.",
        all_items,
        "1종",
        True
    ),

    (
        "면허 종류 생략 및 잘못된 금액",
        "수수료는 15,000원입니다.",
        all_items,
        "1종",
        False
    ),

    (
        "공통 준비물 정상 안내",
        "사진 2장을 준비하세요.",
        [common_item],
        "1종",
        True
    ),

    (
        "공통 준비물 수량 오류",
        "사진 3장을 준비하세요.",
        [common_item],
        "1종",
        False
    ),

    (
        "면허 모름 상태에서 종류별 정상 안내",
        "1종 수수료는 13,000원입니다. "
        "2종 수수료는 15,000원입니다.",
        all_items,
        "모름",
        True
    ),

    (
        "면허 모름 상태에서 금액 뒤바뀜",
        "1종 수수료는 15,000원입니다. "
        "2종 수수료는 13,000원입니다.",
        all_items,
        "모름",
        False
    ),

    (
        "면허 모름 상태에서 적용 대상 누락",
        "수수료는 13,000원입니다.",
        all_items,
        "모름",
        False
    ),

    (
        "면허 모름 상태에서 공통 정보 안내",
        "사진 2장을 준비하세요.",
        [common_item],
        "모름",
        True
    ),

    (
        "한 문장에 여러 면허 종류 포함",
        "1종은 13,000원이고 2종은 15,000원입니다.",
        all_items,
        "모름",
        False
    ),

    (
        "해당 면허의 근거 없음",
        "1종 면허 수수료는 13,000원입니다.",
        [license_2_item],
        "1종",
        False
    ),

    (
        "판독 실패 항목 사용 차단",
        "1종 면허 수수료는 20,000원입니다.",
        [license_1_item, unclear_item],
        "1종",
        False
    )
]


# 3. 테스트 실행

for (
    name,
    generated,
    cited_items,
    selected_license,
    expected
) in test_cases:

    errors = find_license_condition_errors(
        generated_text=generated,
        cited_items=cited_items,
        selected_license=selected_license
    )

    passed = not errors

    assert passed == expected, (
        f"{name} 테스트 실패: {errors}"
    )

    print(f"[PASS] {name}")
    print(f"선택 면허: {selected_license}")
    print(f"생성 답변: {generated}")
    print(f"검증 오류: {errors}")
    print(f"검증 결과: {passed}")
    print("-" * 50)


print("모든 적용 조건 검증 테스트 성공!")
