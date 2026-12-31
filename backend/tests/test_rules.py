"""숫자는 맞지만 뜻이 틀린 말을 막는 규칙을 시험한다. 실제 모델에서 나온 틀린 답을 그대로 넣었다."""

import json
from datetime import date
from pathlib import Path

import pytest

from app.schemas.document import Document
from app.services.condition_validation import (
    asks_test_fee, find_problems, find_renewal_fee_errors)
from app.services.numeric_validation import find_unsupported_values
from app.services.summary import build_old_notice, select_summary_items

EXAMPLES = Path(__file__).parents[2] / "document-ocr" / "examples"


def load(name):
    return Document.model_validate(json.loads((EXAMPLES / name).read_text(encoding="utf-8"))["document"])


LICENSE, CHECKUP, PENSION = load("license.json"), load("health_checkup.json"), load("basic_pension.json")


def check(document, text, *ids):
    cited = [item for item in document.items if item.id in ids]
    assert len(cited) == len(ids)
    return find_problems(text, cited, document, "모름" if document is LICENSE else None)


@pytest.mark.parametrize("document, text, ids", [
    (LICENSE, "1종 보통과 70세 이상 2종은 컬러사진 2장이 필요합니다.", ["p1-04"]),
    (LICENSE, "인터넷 접수는 1종 보통만 되고 아침 7시 30분부터입니다.", ["p2-03"]),
    (LICENSE, "면허증을 준비하세요. 잃어버렸으면 신분증이 필요합니다. 1종 보통 기준입니다.", ["p1-03"]),
    (LICENSE, "수수료는 일반 면허증 13,000원입니다.", ["p1-16"]),
    (CHECKUP, "2026년까지 받으세요.", ["p1-01"]),
    (CHECKUP, "위암과 유방암은 10%를 내고, 대장암은 무료입니다.", ["p1-05", "p1-06", "p1-09"]),
    (CHECKUP, "간암 검사는 올해 대상이 아닙니다.", ["p1-07"]),
    (PENSION, "부부가 함께 받으면 두 분을 합해 월 최대 559,520원입니다.", ["p1-06"]),
    (PENSION, "부부는 각각 감액되어 두 분이 월 최대 559,520원을 받습니다.", ["p1-06"]),
])
def test_right_sentences_pass(document, text, ids):
    assert not check(document, text, *ids)


@pytest.mark.parametrize("document, text, ids", [
    (LICENSE, "컬러사진 2장이 필요합니다.", ["p1-04"]),
    (LICENSE, "1종 보통은 운전면허증과 신분증을 가져오세요.", ["p1-03"]),
    (LICENSE, "1종 대형·특수는 건강검진내역서를 내세요.", ["p1-05"]),
    (LICENSE, "1종 보통은 사진 3장이 필요합니다.", ["p1-04"]),
    (LICENSE, "기간이 지나면 벌금을 냅니다.", ["p1-01"]),
    (CHECKUP, "유방암과 자궁경부암은 무료입니다.", ["p1-09", "p1-10"]),
    (CHECKUP, "간암 검사는 올해 두 번 받을 수 있습니다. 고위험군에 해당하지 않으면 못 받습니다.", ["p1-07"]),
    (PENSION, "부부가 각각 월 최대 559,520원을 받습니다.", ["p1-06"]),
])
def test_wrong_sentences_are_stopped(document, text, ids):
    assert check(document, text, *ids)


RENEWAL_FEE = "1종 또는 70세 이상 2종은 16,000원입니다. 2종 면허 갱신은 10,000원입니다."


@pytest.mark.parametrize("question, answer, wrong", [
    ("수수료가 얼마예요?", RENEWAL_FEE, True),
    ("이 종이에 적힌 수수료 말고 지금 수수료는요?", RENEWAL_FEE, True),
    ("2종은 수수료가 얼마예요?", RENEWAL_FEE, False),
    ("이종 수수료는 얼마예요?", RENEWAL_FEE, False),
    ("수수료가 얼마예요?", "적성검사 수수료는 일반 16,000원, 모바일IC 21,000원입니다.", False),
    ("수수료가 얼마예요?", "1종과 70세 이상인 2종은 16,000원입니다.", False),
    ("기간 지나면 벌금 내요?", "1종은 과태료가 30,000원, 2종은 20,000원입니다.", False),
])
def test_renewal_only_fee_is_for_other_people(question, answer, wrong):
    """적성검사기간이 적힌 안내문을 받은 분은 갱신만 하는 2종이 아니다."""
    assert bool(find_renewal_fee_errors(question, answer, LICENSE)) is wrong


def test_recipient_is_not_guessed_when_the_period_is_unread():
    document = LICENSE.model_copy(deep=True)
    assert asks_test_fee("수수료가 얼마예요?", document) and not asks_test_fee("수수료가 얼마예요?", PENSION)
    for item in document.items:
        if item.section == "적성검사 기간":
            item.status = "unclear"
    assert not find_renewal_fee_errors("수수료가 얼마예요?", RENEWAL_FEE, document)


def test_ages_in_a_list_are_ages():
    assert not find_unsupported_values("54세, 60세, 66세 여성", "54, 60, 66세 여성")
    assert find_unsupported_values("56세 여성", "54, 60, 66세 여성")


def test_checkups_for_other_people_are_left_out():
    text = " ".join(item.text for item in select_summary_items(CHECKUP.items, "health_checkup"))
    assert "위암" in text and "간암" not in text and "폐암" not in text


def test_old_notice():
    assert "2023년" in build_old_notice(2023)
    assert build_old_notice(date.today().year) == build_old_notice(None) == ""
