
import json
from copy import deepcopy

from app.services.validation import (
    validate_summary,
    AnswerValidationError
)


valid_source_ids = [
    "p1-01",
    "p1-04"
]


normal_summary = {
    "display_title": "운전면허 갱신 안내",

    "display_items": [
        {
            "label": "준비물",
            "value": "운전면허증, 사진",
            "source_ids": ["p1-01"]
        },
        {
            "label": "수수료",
            "value": "13,000원",
            "source_ids": ["p1-04"]
        }
    ],

    "speech_items": [
        {
            "text": "운전면허증과 사진을 준비해 주세요.",
            "source_ids": ["p1-01"]
        },
        {
            "text": "수수료는 13,000원입니다.",
            "source_ids": ["p1-04"]
        }
    ]
}


# 존재하지 않는 근거
invalid_source = deepcopy(normal_summary)

invalid_source["display_items"][0]["source_ids"] = [
    "p9-99"
]


# 개별 항목의 근거 누락
missing_source = deepcopy(normal_summary)

missing_source["display_items"][0]["source_ids"] = []


# 빈 음성 안내
empty_speech = deepcopy(normal_summary)

empty_speech["speech_items"][0]["text"] = " "


# 화면 항목 누락
empty_items = deepcopy(normal_summary)

empty_items["display_items"] = []


# 음성 문장의 근거 누락
missing_speech_source = deepcopy(normal_summary)

missing_speech_source["speech_items"][1]["source_ids"] = []


test_cases = [
    ("정상 요약", normal_summary, True),
    ("잘못된 근거 ID", invalid_source, False),
    ("항목 근거 누락", missing_source, False),
    ("빈 음성 안내", empty_speech, False),
    ("화면 항목 누락", empty_items, False),
    ("음성 근거 누락", missing_speech_source, False)
]


for name, data, expected in test_cases:

    raw_summary = json.dumps(
        data,
        ensure_ascii=False
    )

    try:

        result = validate_summary(
            raw_summary,
            valid_source_ids
        )

        passed = True
        detail = result.display_title

    except AnswerValidationError as e:

        passed = False
        detail = str(e)

    assert passed == expected, f"{name} 테스트 실패"

    print(f"[PASS] {name}")
    print(f"결과: {detail}")
    print("-" * 40)


print("모든 요약 검증 테스트 성공!")
