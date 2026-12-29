
import json

from app.services.validation import (
    validate_answer,
    AnswerValidationError
)


valid_source_ids = ["p1-01", "p1-02"]

test_cases = [
    (
        "정상 답변",
        {
            "status": "success",
            "answer": "신분증을 준비해 주세요.",
            "source_ids": ["p1-01"]
        },
        True
    ),
    (
        "존재하지 않는 근거",
        {
            "status": "success",
            "answer": "신분증을 준비해 주세요.",
            "source_ids": ["p9-99"]
        },
        False
    ),
    (
        "근거 없는 성공 답변",
        {
            "status": "success",
            "answer": "신분증을 준비해 주세요.",
            "source_ids": []
        },
        False
    ),
    (
        "정상적인 근거 부족 답변",
        {
            "status": "no_evidence",
            "answer": "문서에서 확인하지 못했습니다.",
            "source_ids": []
        },
        True
    ),
    (
        "빈 답변",
        {
            "status": "success",
            "answer": " ",
            "source_ids": ["p1-01"]
        },
        False
    ),
    (
        "잘못된 JSON",
        "JSON 형식이 아닌 답변",
        False
    )
]


for name, data, expected in test_cases:

    raw_answer = (
        json.dumps(data, ensure_ascii=False)
        if isinstance(data, dict)
        else data
    )

    try:
        result = validate_answer(
            raw_answer,
            valid_source_ids
        )

        passed = True
        detail = result.answer

    except AnswerValidationError as e:
        passed = False
        detail = str(e)

    assert passed == expected, f"{name} 테스트 실패"

    print(f"[PASS] {name}")
    print(f"결과: {detail}")
    print("-" * 40)


print("모든 검증 테스트 성공!")
