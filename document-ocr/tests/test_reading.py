import threading

import pytest
from PIL import Image

from ocr import vlm_client
from ocr.checks import compare, critical, valid_format
from ocr.classify import load_forms
from ocr.decision import decide
from ocr.masking import OcrLine
from ocr.reader import read_pages
from ocr.schema import BLANK, RecognitionResult
from ocr.structure import Entry, find_year, make_prompt, make_schema, parse_answer, _fill_merged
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
        answer[section]["texts"] = [line.replace(old, new) for line in answer[section]["texts"]]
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
        answer["신청장소"]["texts"][0] = "[1종 대형·특수]"
    assert "신청장소" in unclear(run(FakeServer(first=change)))


def test_unknown_target_is_unclear():
    def change(answer):
        answer["신청장소"]["texts"][0] = "[특별한 경우]"
    result = run(FakeServer(first=change, second=change))
    assert "신청장소" in unclear(result)


def test_entry_seen_by_one_model_is_reported():
    def change(answer):
        answer["준비물"]["texts"].pop()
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

    def ask(model, image, prompt, schema):
        if model == CHECKER:
            raise ServerError("멈춤")
        return server(model, image, prompt, schema)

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


def test_merged_cells_written_as_blank():
    table = TABLE | {"merged": ["전화번호"]}
    rows = [["강남", "1577-1120", "서울"], ["도봉", "", ""]]
    entries = parse_answer(FORM, [table], {"sections": [{"name": "표", "rows": rows}]})["표"]
    assert entries[1].data == {"시험장": "도봉", "전화번호": "1577-1120", "주소": BLANK}


def test_side_by_side_tables_and_centered_merged_cells():
    """실제 모델이 좌우 표를 한 줄에 붙이고, 합쳐진 값을 가운데 줄에만 적은 경우."""
    table = TABLE | {"merged": ["전화번호"]}
    rows = [["강남", "", "가", "강릉", "1577-1120", "바"], ["도봉", "1577-1120", "나", "원주", "", "사"],
            ["대구", "053-320-2400", "다"], ["울산", "", "라"], ["대전", "1577-1120", "마"]]
    entries = parse_answer(FORM, [table], {"sections": [{"name": "표", "rows": rows}]})["표"]
    assert [e.data.get("시험장") for e in entries] == ["강남", "도봉", "대구", None, "대전", "강릉", "원주"]
    assert entries[0].data["전화번호"] == entries[6].data["전화번호"] == "1577-1120"
    assert not entries[3].clear, "위아래 값이 다르면 추측하지 않는다"


def test_copied_example_label_is_not_trusted():
    """실제 표시 대신 "[대상]"이라고 적었으면 누구에게 해당하는지 알 수 없다."""
    entries = parse_answer(FORM, [TEXT], {"sections": [{"name": "글", "texts": ["[대상]", "· 문장"]}]})["글"]
    assert not entries[0].clear
    assert "[대상]" not in make_prompt(FORM, [TEXT])


def test_note_in_brackets_belongs_to_the_sentence_above():
    lines = ["· 문장입니다.", "(단, 예외 있음)", "· 다음 문장"]
    entries = parse_answer(FORM, [TEXT], {"sections": [{"name": "글", "texts": lines}]})["글"]
    assert [e.text for e in entries] == ["문장입니다. (단, 예외 있음)", "다음 문장"]


def test_target_lost_on_retry_is_unclear():
    """처음에는 한 모델이 대상을 읽었는데, 다시 읽을 때 두 모델이 모두 빠뜨린 경우."""
    def lose(answer):
        answer["신청장소"]["texts"] = [t for t in answer["신청장소"]["texts"] if not t.startswith("[")]
    assert "신청장소" in unclear(run(FakeServer(second=lose, again=lose)))


def test_lines_in_different_styles():
    """실제 모델이 섞어 쓴 표기: 대상을 문장 앞에 붙이기, 글머리표를 한 줄에 합치기."""
    plain = ["[1종 보통]", "· 사진 2매", "· 신분증", "[모두]", "· [이름 가림] 님"]
    mixed = ["[1종보통] 사진 2매, · 신분증", "[모두] [이름 가림] 님"]
    first, second = (parse_answer(FORM, [TEXT], {"sections": [{"name": "글", "texts": x}]})["글"]
                     for x in (plain, mixed))
    assert first == second
    assert [e.applies_to for e in first] == [("1종", "1종 보통")] * 2 + [("전체",)]
    assert first[2].text == "[이름 가림] 님"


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


@pytest.mark.parametrize("text", ['```json\n{"a": 1}\n```', '설명 {"a": 1} 끝', '<think>{x}</think>{"a": 1}', '{"a": 1}}'])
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
        vlm_client.ask(CHECKER, PAGE, "", {})
    assert "비밀값" not in str(error.value)


def test_stuck_request_is_sent_again(monkeypatch):
    monkeypatch.setattr(vlm_client, "SLOW", 0.05)
    stuck, calls = threading.Event(), []

    def send():
        calls.append(1)
        if len(calls) == 1:
            stuck.wait(5)
        return len(calls)
    assert vlm_client._first_answer(send) == 2
    stuck.set()


def test_slow_first_answer_is_kept_when_the_second_fails(monkeypatch):
    monkeypatch.setattr(vlm_client, "SLOW", 0.05)
    calls, failed = [], threading.Event()

    def send():
        calls.append(1)
        if len(calls) == 1:
            failed.wait(5)
            return "늦은 답"
        failed.set()
        raise ServerError("서버 오류 500")
    assert vlm_client._first_answer(send) == "늦은 답"


def test_quick_error_is_not_sent_again():
    calls = []

    def send():
        calls.append(1)
        raise ServerError("서버 오류 500")
    with pytest.raises(ServerError):
        vlm_client._first_answer(send)
    assert len(calls) == 1


@pytest.mark.parametrize("text", ['{"a": [["나}"]]', '{"a": [["나}"]]}', '{"a": [["나}"]]}}', '{"a": [["나}"'])
def test_missing_or_extra_closing_brackets(text):
    assert vlm_client.parse_json(text) == {"a": [["나}"]]}


@pytest.mark.parametrize("text", ['{"a": [["나', '{"a": [["나",', '{"a"', '{"a": ["나"}'])
def test_answer_cut_in_the_middle_is_an_error(text):
    with pytest.raises(vlm_client.ServerError):
        vlm_client.parse_json(text)


def side_by_side(change=None):
    """좌우 표를 잘라 읽는 가짜 모델. 사진 크기로 왼쪽(넓음)과 오른쪽을 구별한다."""
    section = {"name": "표", "kind": "table", "required": False, "columns": ["시험장", "전화번호"],
               "rows": 3, "parts": [2, 1]}
    form = {**FORM, "pages": [{"page": 1, "sections": [section]}]}
    heads = [("시험장", 10), ("전화번호", 200), ("시험장", 610), ("전화번호", 700)]
    lines = [OcrLine(text, ((x, 100), (x + 60, 100), (x + 60, 120), (x, 120))) for text, x in heads]
    calls = []

    def ask(model, image, prompt, schema):
        left = image.width > image.height * 10
        calls.append((model, left))
        rows = [["강남", "1577-1120"], ["대구", "053-320-2400"]] if left else [["제주", "1577-1120"]]
        if change:
            change(model, left, calls.count((model, left)), rows)
        return {"year": None, "sections": [{"name": "표", "rows": rows}]}

    pages, _ = read_pages(form, [Image.new("RGB", (900, 400))], [lines], ask)
    return pages[0].sections["표"], calls


def test_side_by_side_tables_are_read_separately():
    entries, calls = side_by_side()
    assert [e.data["시험장"] for e in entries] == ["강남", "대구", "제주"]
    assert len(calls) == 4


def test_only_the_wrong_side_is_read_again_and_rows_are_combined():
    def change(model, left, count, rows):
        if model == CHECKER and left:
            rows[count - 1][1] = "1577-9999"      # 처음에는 강남, 다시 읽을 때는 대구를 틀린다
    entries, calls = side_by_side(change)
    assert all(e.clear for e in entries) and len(calls) == 6


def test_row_confirmed_with_two_different_values_is_unclear():
    def change(model, left, count, rows):
        if left and count == 2:
            rows[0][1] = "1577-9999"
        if model == CHECKER and left and count == 1:
            rows[1][1] = "053-320-2499"
    entries, _ = side_by_side(change)
    assert [e.clear for e in entries] == [False, True, True]


def test_missing_row_in_one_side_is_unclear():
    entries, _ = side_by_side(lambda model, left, count, rows: rows.pop() if left else None)
    assert [e.clear for e in entries] == [True, False, True]


def test_section_name_comes_before_its_content():
    """서버는 키를 알파벳순으로 만든다. 이름이 뒤에 오면 구역이 한 칸씩 밀린다."""
    for section in make_schema([TABLE, TEXT])["properties"]["sections"]["items"]["anyOf"]:
        assert sorted(section["properties"])[0] == "name"


def test_titles_and_sample_mark_are_not_content():
    lines = ["시연용 견본 (실제 안내문이 아닙니다)", FORM["doc_type"], "인터넷 접수", "· 문장"]
    assert parse_answer(FORM, [TEXT], {"sections": [{"name": "글", "texts": lines}]})["글"] == [Entry("문장")]


A, B = "1577-1120", "055-240-8100"


@pytest.mark.parametrize("cells, expected", [
    ([""] * 5 + [A] + [""] * 5 + [B, A], [A] * 10 + [None, B, A]),  # 가운데 줄에만 적음. 경계 줄은 알 수 없음
    (["", A, "", B, A], [A, A, None, B, A]),
    ([A, A, B, A, ""], [A, A, B, A, A]),
    ([A, "〃", B], [A, A, B]),
    ([A, "", B], [A, None, B]),                                     # 위인지 아래인지 알 수 없음
    (["", "", ""], [None] * 3),
])
def test_merged_cells(cells, expected):
    assert _fill_merged(cells) == expected


def test_header_row_is_not_an_entry():
    rows = [["시현장", "전화번호", "주소"], ["강남", A, "가"]]
    entries = parse_answer(FORM, [TABLE], {"sections": [{"name": "표", "rows": rows}]})["표"]
    assert [e.data["시험장"] for e in entries] == ["강남"]


def test_retry_ignores_text_of_the_next_section():
    """잘라 낸 사진에 옆 구역이 함께 찍혀도 이 구역의 내용으로 넣지 않는다."""
    def change(answer):
        answer["수수료"]["texts"] += answer["적성검사 연기제도"]["texts"]
    server = FakeServer(first=replace_text("수수료", "13,000원", "18,000원"), again=change)
    fees = [i for i in run(server).document.items if i.section == "수수료"]
    right = [i for i in ANSWER["document"]["items"] if i["section"] == "수수료"]
    assert [i.text for i in fees] == [i["text"] for i in right]


@pytest.mark.parametrize("who", ["first", "second"])
def test_misread_place_is_not_confirmed(who):
    """한 모델이 "경찰서"를 "검찰서"로 읽으면 확정하지 않는다."""
    result = run(FakeServer(**{who: replace_text("신청장소", "경찰서", "검찰서")}))
    assert not any("검찰서" in i.text for i in result.document.items if i.status == "ok")


@pytest.mark.parametrize("who", ["first", "second"])
def test_misread_region_is_not_confirmed(who):
    """한 모델이 "광양"을 "공양"으로 읽으면 확정하지 않는다. 갈 수 없는 시험장이 바뀐다."""
    result = run(FakeServer(**{who: replace_text("준비물 > 관련 유의사항", "광양", "공양")}))
    section = [i for i in result.document.items if i.section == "준비물 > 관련 유의사항"]
    assert not any("공양" in i.text for i in section if i.status == "ok")
    assert any(i.status == "unclear" for i in section)


@pytest.mark.parametrize("text,year,want", [
    ("적성검사기간은 2017. 04. 26 부터", 2017, 2017),
    ("2017-04-26까지", 2017, 2017),
    ("2023년은 적성검사기간입니다", 2023, 2023),
    ("적성검사기간은 2017. 04. 26 부터", 2026, None),     # 모델이 지어낸 연도
    ("문의 1577-2017, 수수료 2017원", 2017, None),        # 연도가 아닌 숫자
])
def test_year_needs_a_date_in_the_text(text, year, want):
    assert find_year([{"year": year}], [{"글": [Entry(text)]}]) == want


def test_section_written_in_pieces_is_joined():
    def read(*pieces):
        answer = {"sections": [{"name": "글", "texts": list(texts)} for texts in pieces]}
        return [e.text for e in parse_answer(FORM, [TEXT], answer)["글"]]
    assert read(["가 문장"], ["나 문장", "다 문장"]) == ["가 문장", "나 문장", "다 문장"]
    assert read(["가 문장"], ["가 문장"], ["가 문장"]) == ["가 문장"], "똑같이 되풀이한 것은 한 번만 쓴다"
