"""사진을 받아 요약까지 이어지는 흐름을 시험한다. 실제 모델은 부르지 않는다.

실행: backend 폴더에서 .venv\\Scripts\\python -m pytest tests
"""

import json
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from typing import get_args

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.schemas.document import Document
from app.services import current_info, photos, summary
from app.services.session import sessions
from ocr.schema import RecognitionResult, RetakeReason
from ocr.vlm_client import ServerError

EXAMPLES = Path(__file__).parents[2] / "document-ocr" / "examples"
PHOTO = "data:image/jpeg;base64,AAAA"
client = TestClient(app)


def example(name):
    return RecognitionResult.model_validate_json((EXAMPLES / name).read_text(encoding="utf-8"))


def retake(reason="blurry", page=2, can_retry=True):
    return SimpleNamespace(status="retake", retake_reason=reason, retake_page=page, can_retry=can_retry)


@pytest.fixture
def flow(monkeypatch):
    """가짜 인식 결과와 가짜 요약. results와 answers를 앞에서부터 하나씩 쓴다."""
    log = SimpleNamespace(results=[], answers=[], counts=[], asked=0)

    def recognize(_, retake_count):
        log.counts.append(retake_count)
        result = log.results.pop(0)
        if isinstance(result, Exception):
            raise result
        return result

    def generate(messages, schema):
        log.given = messages
        log.asked += 1
        return log.answers.pop(0)

    monkeypatch.setattr(photos, "recognize", recognize)
    monkeypatch.setattr(summary, "generate_answer", generate)
    log.id = client.post("/session").json()["session_id"]
    log.send = lambda *shots: client.post(f"/session/{log.id}/photos", json={"photos": list(shots)})
    return log


def answer(speech, source="p1-05"):
    return json.dumps({
        "display_title": "기초연금 안내", "speech_items": [{"text": speech, "source_ids": [source]}],
        "display_items": [{"label": "지급액", "value": "월 최대 349,700원", "source_ids": [source]}]})


GOOD = answer("월 최대 34만 9,700원을 받습니다.")
WRONG = answer("월 최대 35만 9,700원을 받습니다.")


def test_first_photo_asks_for_the_back(flow):
    body = flow.send(PHOTO).json()
    assert body["status"] == "add" and "뒷면" in body["speech_text"]
    assert not flow.counts, "한 장일 때는 인식하지 않는다"


def test_two_photos_give_a_summary(flow):
    flow.results, flow.answers = [example("basic_pension.json")], [GOOD]
    body = flow.send(PHOTO, PHOTO).json()
    assert body["status"] == "complete" and body["photo_index"] is None
    assert "349,700원" in body["display_text"] and "34만 9,700원" in body["speech_text"]


def test_wrong_amount_is_summarized_again(flow):
    flow.results, flow.answers = [example("basic_pension.json")], [WRONG, GOOD]
    assert "34만 9,700원" in flow.send(PHOTO, PHOTO).json()["speech_text"]
    assert "359700원" in flow.given[-1]["content"], "막힌 이유를 모델에게 알려 준다"


def test_wrong_amount_is_never_shown(flow):
    flow.results, flow.answers = [example("basic_pension.json")], [WRONG, WRONG]
    reply = flow.send(PHOTO, PHOTO)
    assert reply.status_code == 502 and "35만" not in reply.text


def test_retake_points_to_the_bad_photo(flow):
    flow.results, flow.answers = [retake(), example("basic_pension.json")], [GOOD]
    body = flow.send(PHOTO, PHOTO).json()
    assert body["status"] == "retake" and body["photo_index"] == 1 and "흐려요" in body["speech_text"]
    assert flow.send(PHOTO, PHOTO).json()["status"] == "complete"
    assert flow.counts == [0, 1]


def test_last_retake_suggests_asking_for_help(flow):
    flow.results = [retake(), retake(), retake(can_retry=False), retake(can_retry=False)]
    replies = [flow.send(PHOTO, PHOTO).json()["speech_text"] for _ in range(4)]
    assert ["직원" in text for text in replies] == [False, False, True, True]
    assert flow.counts == [0, 1, 2, 2]


def test_every_retake_reason_has_a_message():
    assert set(photos.RETAKE_MESSAGES) == set(get_args(RetakeReason))


def test_new_document_clears_the_old_one(flow):
    flow.results, flow.answers = [retake(), example("basic_pension.json")], [GOOD]
    flow.send(PHOTO, PHOTO)
    flow.send(PHOTO, PHOTO)
    assert sessions[flow.id].document
    flow.send(PHOTO)
    assert sessions[flow.id].document is None and sessions[flow.id].retake_count == 0


@pytest.mark.parametrize("error, code", [(ValueError(), 400), (ServerError(), 502)])
def test_errors(flow, error, code):
    flow.results = [error]
    assert flow.send(PHOTO, PHOTO).status_code == code


def test_only_photos_from_the_screen_are_accepted(flow):
    assert flow.send("C:/secret.jpg", PHOTO).status_code == 422
    assert flow.send(PHOTO, PHOTO, PHOTO).status_code == 422
    assert client.post("/session/none/photos", json={"photos": [PHOTO]}).status_code == 404


def read_old_notice(flow, monkeypatch, reply="지금은 월 최대 400,000원입니다.", year=2023, status="success", url="https://a.kr"):
    """지난 연도 안내문을 읽고, 공식 자료에서 reply를 찾았다고 했을 때의 화면 글과 음성."""
    asked = []

    def answer_question(session_id, question):
        asked.append(question)
        sessions[session_id].history.append(SimpleNamespace())
        return SimpleNamespace(status=status, display_text=reply + "\n\n출처: 공식 자료", speech_text=reply,
                               sources=[SimpleNamespace(url=url)])

    monkeypatch.setattr(current_info, "answer_question", answer_question)
    result = example("basic_pension.json")
    result.document.doc_year = year
    flow.results, flow.answers = [result], [GOOD]
    return flow.send(PHOTO, PHOTO).json(), asked


def test_old_notice_also_tells_the_current_amount(flow, monkeypatch):
    body, _ = read_old_notice(flow, monkeypatch)
    assert "2023년에 나온" in body["speech_text"] and body["speech_text"].endswith("지금은 월 최대 400,000원입니다.")
    assert "출처" in body["display_text"] and "출처" not in body["speech_text"]
    assert not sessions[flow.id].history, "어르신이 하지 않은 질문은 대화에 남기지 않는다"


def test_this_years_notice_is_not_checked_again(flow, monkeypatch):
    body, asked = read_old_notice(flow, monkeypatch, year=date.today().year)
    assert not asked and current_info.CURRENT_INFO_INTRO not in body["speech_text"]


@pytest.mark.parametrize("change", [
    {"status": "no_evidence"},
    {"status": "validation_failed"},
    {"url": None},                              # 찍은 안내문만 보고 한 답
    {"reply": "월 최대 349,700원입니다."},       # 안내문과 같은 금액
])
def test_nothing_is_added_without_a_new_official_amount(flow, monkeypatch, change):
    body, asked = read_old_notice(flow, monkeypatch, **change)
    assert asked and body["status"] == "complete"
    assert current_info.CURRENT_INFO_INTRO not in body["speech_text"] + body["display_text"]


@pytest.mark.parametrize("same_for_all", [True, False])
def test_license_types_are_not_suggested_when_the_notice_has_none(monkeypatch, same_for_all):
    """대상을 나누지 않은 안내문에 예시를 주면 모델이 "70세 이상 2종"을 지어낸다."""
    given = []

    def generate(messages, schema):
        given.append(messages[0]["content"])
        raise ServerError()

    monkeypatch.setattr(summary, "generate_answer", generate)
    document = Document.model_validate(example("license.json").document.model_dump())
    if same_for_all:
        for item in document.items:
            item.applies_to = ["전체"]
    summary.summarize_document(document, license_type="모름")
    assert ("70세 이상 2종" in given[0]) is not same_for_all
