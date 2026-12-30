"""질문에서 검색, 답변, 출처까지 이어지는 흐름을 시험한다. 실제 모델은 부르지 않는다."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.schemas.document import Document
from app.schemas.rag import RetrievedChunk
from app.schemas.summary import SummaryResponse
from app.services import chat, grounding, question
from app.services.session import create_session, save_document, sessions

EXAMPLE = Path(__file__).parents[2] / "document-ocr" / "examples" / "basic_pension.json"
client = TestClient(app)

LAW = RetrievedChunk(
    chunk_id="PE-R9", doc_id="u", title="기초연금법 시행규칙", section="제9조(지급방법) 제1항",
    agency="법제처", text="매월 25일에 입금한다.", source_type="official", source_url="https://law", score=0.6)
NEWS = RetrievedChunk(
    chunk_id="PE-06", doc_id="u2", title="아주 길고 긴 제목이 붙어 있는 기초연금 온라인 신청 보도자료", section="추후 제출",
    agency="보건복지부", text="서류는 추후 제출할 수 있다.", source_type="official", source_url="https://news", score=0.5)


def judge(verdict, claim="문장"):
    return json.dumps({"checks": [{"claim": claim, "quote": "", "verdict": verdict}]})


def answer(text, *ids, status="success"):
    return json.dumps({"status": status, "answer": text, "source_ids": list(ids)})


@pytest.fixture
def talk(monkeypatch):
    """가짜 검색과 가짜 모델. 무엇을 검색하고 모델에 무엇을 줬는지 기록한다."""
    log = SimpleNamespace(chunks=[LAW, NEWS], answers=[], searched=[], given=[], heard="", verdicts=[])

    def search(text, category, is_current):
        log.searched.append((text, category, is_current()))
        if isinstance(log.chunks, Exception):
            raise log.chunks
        return log.chunks

    def generate(messages):
        log.given.append(json.loads(messages[1]["content"]))
        log.last = messages[-1]["content"]
        reply = log.answers.pop(0)
        return reply() if callable(reply) else reply

    monkeypatch.setattr(chat, "search_official", search)
    monkeypatch.setattr(chat, "generate_answer", generate)
    monkeypatch.setattr(grounding, "generate_answer", lambda *_: log.verdicts.pop(0) if log.verdicts else judge("일치"))
    monkeypatch.setattr(question.stt, "transcribe", lambda audio: log.heard)
    document = Document.model_validate(json.loads(EXAMPLE.read_text(encoding="utf-8"))["document"])
    session = create_session()
    save_document(session.session_id, document)
    session.summary = SummaryResponse(
        status="success", doc_id="d", doc_type="t", summary="", source_ids=[], unclear_ids=[], warnings=[])
    log.id = session.session_id
    log.ask = lambda text: client.post(f"/session/{log.id}/chat", json={"question": text})
    log.say = lambda: client.post(f"/session/{log.id}/question", content=b"audio", headers={"Content-Type": "audio/webm"})
    return log


def test_voice_is_searched_and_answered_with_a_source(talk):
    talk.heard, talk.answers = "연금은 며칠에 들어와요?", [answer("매월 25일에 들어옵니다.", "PE-R9")]
    body = talk.say().json()
    assert body["status"] == "success" and body["question"] == talk.heard
    assert talk.searched == [(talk.heard, "pension", True)]
    assert body["display_text"] == "매월 25일에 들어옵니다.\n\n출처: 기초연금법 시행규칙 제9조"
    assert body["speech_text"] == "매월 25일에 들어옵니다.", "출처는 소리로 읽지 않는다"
    assert body["sources"] == [{"title": "기초연금법 시행규칙 제9조", "url": "https://law"}]


def test_silence_is_not_searched(talk):
    body = talk.say().json()
    assert body["status"] == "no_speech" and not talk.searched


def test_model_gets_the_document_and_the_official_data(talk):
    talk.answers = [answer("신분증을 가져가세요.", "p1-11")]
    body = talk.ask("뭐 가져가요?").json()
    assert {i["id"] for i in talk.given[0]["official_items"]} == {"PE-R9", "PE-06"}
    assert "p1-11" in {i["id"] for i in talk.given[0]["document_items"]}
    assert body["display_text"].endswith("출처: 찍으신 안내문")


def test_long_title_is_shortened_only_on_the_screen(talk):
    talk.answers = [answer("나중에 내도 됩니다.", "PE-06")]
    body = talk.ask("나중에 내도 돼요?").json()
    assert "… (보건복지부)" in body["display_text"] and NEWS.title in body["sources"][0]["title"]


def test_relative_year_is_searched_as_a_number(talk):
    talk.answers = [answer("", status="no_evidence")] * 2
    talk.ask("작년에는 얼마였어요?")
    assert "작년" not in talk.searched[0][0] and "년에는 얼마였어요?" in talk.searched[0][0]


def test_wrong_number_is_never_shown(talk):
    talk.answers = [answer("매월 20일에 들어옵니다.", "PE-R9")] * 3
    body = talk.ask("며칠에 들어와요?").json()
    assert body["status"] == "validation_failed" and "20일" not in body["display_text"] and not body["sources"]


def test_unknown_source_is_refused(talk):
    talk.answers = [answer("됩니다.", "made-up"), answer("매월 25일입니다.", "PE-R9")]
    assert talk.ask("며칠이에요?").json()["status"] == "success"
    assert len(talk.given) == 2, "근거가 없는 답은 버리고 한 번 다시 만든다"


def test_made_up_words_are_refused_and_the_reason_is_given(talk):
    talk.answers = [answer("예약은 필요 없습니다.", "PE-R9"), answer("모름", status="no_evidence")]
    talk.verdicts = [judge("없음", "예약은 필요 없습니다.")]
    assert talk.ask("예약해야 돼요?").json()["status"] == "no_evidence"
    talk.answers, talk.verdicts = [answer("예약은 필요 없습니다.", "PE-R9")] * 3, [judge("반대", "예약은 필요 없습니다.")] * 3
    assert talk.ask("예약해야 돼요?").json()["status"] == "validation_failed"
    assert "예약은 필요 없습니다." in talk.last


def test_introduction_is_not_a_claim(talk):
    talk.answers = [answer("매월 25일입니다.", "PE-R9")]
    talk.verdicts = [judge("없음", "준비물은 면허 종류에 따라 다릅니다.")]
    assert talk.ask("뭐가 필요해요?").json()["status"] == "success"


def test_broken_check_does_not_let_the_answer_through(talk):
    talk.answers, talk.verdicts = [answer("매월 25일입니다.", "PE-R9")], ["깨진 답"]
    assert talk.ask("며칠이에요?").json()["status"] == "generation_failed"


def test_old_price_is_replaced_by_the_official_one(talk):
    sessions[talk.id].document.doc_year = 2023
    talk.answers = [answer("월 최대 349,700원입니다.", "p1-05")]
    assert "2023년 안내문에 적힌 것" in talk.ask("얼마예요?").json()["speech_text"], "공식 금액이 없으면 다를 수 있다고 알린다"
    talk.chunks = [LAW.model_copy(update={"text": "월 최대 360,000원을 준다."})]
    talk.answers = [answer("월 최대 360,000원입니다.", "PE-R9")]
    assert "2023년" not in talk.ask("얼마예요?").json()["speech_text"]
    assert not any("원" in i["text"] and "349,700" in i["text"] for i in talk.given[-1]["document_items"])


def test_no_evidence(talk):
    talk.answers = [json.dumps({"status": "no_evidence", "answer": "모름", "source_ids": []})]
    body = talk.ask("날씨 어때요?").json()
    assert body["status"] == "no_evidence" and "공식 자료" in body["speech_text"] and "출처" not in body["display_text"]


def test_search_failure_uses_the_document_only(talk):
    talk.chunks = RuntimeError()
    talk.answers = [answer("신분증입니다.", "p1-11"), json.dumps({"status": "no_evidence", "answer": "x", "source_ids": []})]
    body = talk.ask("뭐 가져가요?").json()
    assert body["status"] == "success" and "공식 자료를 확인하지 못했습니다." in body["warnings"]
    assert "공식 자료" not in talk.ask("날씨 어때요?").json()["speech_text"], "찾아보지 못한 자료를 찾아봤다고 하지 않는다"


def test_answer_is_dropped_when_the_document_changed(talk):
    def leave():
        sessions.pop(talk.id)
        return answer("매월 25일입니다.", "PE-R9")
    talk.answers = [leave]
    assert talk.ask("며칠이에요?").status_code == 404


def test_errors(talk, monkeypatch):
    assert client.post("/session/none/question", content=b"a").status_code == 404

    def broken(_):
        raise ValueError("음성 파일이 아닙니다")
    monkeypatch.setattr(question.stt, "transcribe", broken)
    assert talk.say().status_code == 400
