import pytest
from PIL import Image

from ocr import vlm_client
from ocr.checks import compare, critical, valid_format
from ocr.classify import load_forms
from ocr.decision import decide
from ocr.reader import read_pages
from ocr.schema import BLANK, RecognitionResult
from ocr.structure import Entry, make_prompt, parse_answer
from ocr.vlm_client import CHECKER, ServerError, parse_json
from tests.fake_server import ANSWER, FakeServer

FORM = next(f for f in load_forms() if f["doc_category"] == "license")
PAGE = Image.new("RGB", (100, 100), "white")
TABLE = {"name": "표", "kind": "table", "columns": ["시험장", "전화번호", "주소"]}
TEXT = {"name": "글", "kind": "text"}


def run(server, retake_count=0, pages=2) -> RecognitionResult:
    readings, year = read_pages(FORM, [PAGE] * pages, [[]] * pages, server)
    return decide(FORM, readings, year, retake_count)


def replace_text(section, old, new):
    def change(answer):
        for entry in answer[section]["entries"]:
            if "text" in entry:
                entry["text"] = entry["text"].replace(old, new)
    return change


def drop(section):
    return lambda answer: answer.pop(section)


def unclear(result):
    return [i.section for i in result.document.items if i.status == "unclear"]


def test_perfect_reading_equals_answer():
    server = FakeServer()
    result = run(server)
    assert result.status == "ok"
    assert len(server.calls) == 4, "문제가 없으면 다시 읽지 않는다"
    keys = ("page", "section", "type", "data", "text", "status")
    got = [i.model_dump() for i in result.document.items]
    want = ANSWER["document"]["items"]
    assert [[i[k] for k in keys] for i in got] == [[i[k] for k in keys] for i in want]
    assert [set(i["applies_to"]) for i in got] == [set(i["applies_to"]) for i in want]
    assert result.document.doc_year == 2023


@pytest.mark.parametrize("old,new", [
    ("13,000원", "18,000원"),       # 금액
    ("국문: 13,000원, 영문: 15,000원", "국문: 15,000원, 영문: 13,000원"),   # 순서가 바뀐 금액
    ("대체가능", "대체불가"),         # 조건
])
@pytest.mark.parametrize("who", ["first", "second"])
def test_one_model_misreads(who, old, new):
    result = run(FakeServer(**{who: replace_text("수수료", old, new)}))
    assert result.status == "partial"
    assert unclear(result) == ["수수료"]
    assert not any(new in i.text for i in result.document.items)


def test_reread_fixes_mistake():
    server = FakeServer(first=replace_text("수수료", "13,000원", "18,000원"), again=lambda answer: None)
    assert run(server).status == "ok"
    assert len(server.calls) == 6
    assert server.calls[4][1] == ["수수료"], "문제가 있는 구역만 다시 읽는다"


def test_reread_happens_once():
    server = FakeServer(first=replace_text("수수료", "13,000원", "18,000원"))
    run(server)
    assert len(server.calls) == 6


def test_wrong_target_is_unclear():
    def change(answer):
        answer["신청장소"]["entries"][0]["target"] = "1종 대형·특수"
    assert "신청장소" in unclear(run(FakeServer(first=change)))


def test_unknown_target_is_unclear():
    def change(answer):
        answer["신청장소"]["entries"][0]["target"] = "특별한 경우"
    result = run(FakeServer(first=change, second=change))
    assert "신청장소" in unclear(result)


def test_entry_seen_by_one_model_is_reported():
    def change(answer):
        answer["준비물"]["entries"].pop()
    for who in ("first", "second"):
        assert "준비물" in unclear(run(FakeServer(**{who: change})))


def test_required_section_missing():
    server = dict(first=drop("수수료"), second=drop("수수료"))
    result = run(FakeServer(**server))
    assert (result.status, result.retake_reason, result.retake_page) == ("retake", "required_missing", 1)
    assert result.missing == ["수수료"] and result.document is None and result.can_retry
    last = run(FakeServer(**server), retake_count=2)
    assert (last.status, last.can_retry, last.missing) == ("partial", False, ["수수료"])


def test_optional_section_missing():
    name = "적성검사 연기제도"
    result = run(FakeServer(first=drop(name), second=drop(name)))
    assert (result.status, result.missing) == ("partial", [name])


def test_one_page_only_is_partial():
    result = run(FakeServer(), pages=1)
    assert result.status == "partial"
    assert "운전면허시험장" in result.missing


def test_table_problems():
    def lose_row(answer):
        answer["운전면허시험장"]["rows"].pop(3)

    def wrong_phone(answer):
        answer["운전면허시험장"]["rows"][0][1] = "1577-1129"

    both_lose = run(FakeServer(first=lose_row, second=lose_row))
    assert unclear(both_lose) == ["운전면허시험장"], "둘 다 놓쳐도 27줄이 아니면 알린다"
    wrong = run(FakeServer(first=wrong_phone))
    assert wrong.status == "partial"
    assert not any("1577-1129" in i.text for i in wrong.document.items)


def test_second_model_down():
    server = FakeServer()

    def ask(model, image, prompt):
        if model == CHECKER:
            raise ServerError("멈춤")
        return server(model, image, prompt)

    result = run(ask)
    fees = [i for i in result.document.items if i.section == "수수료"] if result.document else []
    assert result.status in ("partial", "retake")
    assert all(i.status == "unclear" for i in fees)


def test_first_model_down():
    def ask(*_):
        raise ServerError("멈춤")
    with pytest.raises(ServerError):
        run(ask)


def test_table_cells():
    rows = [["강남", "1577-1120", "서울"], ["도봉", "〃", ""], ["강서", "읽지 못함", "서울"], ["짧음"]]
    entries = parse_answer(FORM, [TABLE], {"sections": [{"name": "표", "rows": rows}]})["표"]
    assert entries[1].data == {"시험장": "도봉", "전화번호": "1577-1120", "주소": BLANK}
    assert [e.clear for e in entries] == [True, True, False, False]


def test_compare_ignores_notation_only():
    a, b = Entry("수수료 13,000원"), Entry("수수료 13000 원")
    assert compare(TEXT, [a], [b]) == ([a], False)
    assert critical("2023. 5") != critical("2023. 6")


@pytest.mark.parametrize("text", ["13월 1일까지", "2월 35일", "25:10", "13,00원"])
def test_impossible_values(text):
    assert not valid_format(Entry(text))


def test_real_phones_are_valid():
    for item in ANSWER["document"]["items"]:
        assert valid_format(Entry(item["text"], data=item["data"])), item["id"]


def test_prompt_has_no_answer_values():
    prompt = make_prompt(FORM, [s for p in FORM["pages"] for s in p["sections"]])
    for value in ("13,000", "1577-1120", "2023", "강남"):
        assert value not in prompt


@pytest.mark.parametrize("text", ['```json\n{"a": 1}\n```', '설명 {"a": 1} 끝', '<think>{x}</think>{"a": 1}'])
def test_parse_json(text):
    assert parse_json(text) == {"a": 1}


def test_bad_answers_are_server_errors():
    for text in ("", "모르겠습니다", "[1]", '{"a": '):
        with pytest.raises(ServerError):
            parse_json(text)


def test_missing_key(monkeypatch):
    monkeypatch.setenv("NPU_BASE_URL", "http://example.com")
    monkeypatch.setenv("NPU_API_KEY", "비밀값")
    with pytest.raises(ServerError) as error:
        vlm_client.ask(CHECKER, PAGE, "")
    assert "비밀값" not in str(error.value)
