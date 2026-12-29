"""기초연금과 건강검진 양식, 정답, 견본, 개인정보 가리기를 확인한다."""

import json
import re
from html import unescape
from pathlib import Path

import pytest
from PIL import Image

from ocr.classify import classify, load_forms
from ocr.decision import decide
from ocr.masking import MaskingError, OcrLine, leaks, mask_pages
from ocr.reader import read_pages
from ocr.schema import BLANK, Document
from samples.make_license import target_label
from samples.make_notices import BUILDERS, load_answer

ROOT = Path(__file__).parents[1]
FORMS = {f["doc_category"]: f for f in load_forms()}
CATEGORIES = list(BUILDERS)


def line(text, x, y, height=20):
    width = height * sum(0.35 if c == " " else 1 if "가" <= c <= "힣" else 0.6 for c in text)
    return OcrLine(text, ((x, y), (x + width, y), (x + width, y + height), (x, y + height)))


def checkup():
    return [
        line("받는 사람", 500, 40), line("서울특별시 마바구 사아로 34", 500, 70), line("김하늘 귀하", 500, 100),
        line("2026년 건강검진 안내문", 300, 220), line("일반건강검진·암검진 검진표", 300, 260),
        line("성명", 60, 320), line("김하늘", 200, 320), line("증번호", 500, 320), line("98765432101", 640, 320),
        line("실시기간", 60, 360), line("2026년 12월 31일까지", 200, 360), line("문의전화", 500, 360), line("1577-1000", 640, 360),
    ]


def masked(lines):
    images, _, changed, secrets = mask_pages([(Image.new("RGB", (1000, 800), "white"), lines)], FORMS["health_checkup"])
    return images[0], secrets


def is_black(image, item):
    left, top, right, bottom = item.box
    return image.getpixel((int((left + right) / 2), int((top + bottom) / 2))) == (0, 0, 0)


@pytest.mark.parametrize("category", CATEGORIES)
def test_answer_form_and_picture_agree(category):
    answer, form = load_answer(category), FORMS[category]
    document = answer["document"]
    Document.model_validate(document)
    text = json.dumps(document, ensure_ascii=False)
    assert not [k for k, v in answer["private"].items() if v in text]
    pages = [unescape(p) for p in BUILDERS[category](answer)]
    assert len(pages) == len(form["pages"])
    for page in form["pages"]:
        items = [i for i in document["items"] if i["page"] == page["page"]]
        assert [s["name"] for s in page["sections"]] == list(dict.fromkeys(i["section"] for i in items))
        for item in items:
            for value in item["data"].values() or [item["text"]]:
                assert value == BLANK or value in pages[page["page"] - 1], item["id"]
    assert not re.search(r"\d+원|\d{3,4}-\d{4}|\d{4}년", json.dumps(form, ensure_ascii=False)), "양식에 정답을 넣지 않는다"


def test_three_kinds_are_told_apart():
    pension = [line("2026년 기초연금 안내문", 300, 40)]
    license_ = [line("운전면허 적성검사 안내문", 300, 40), line("건강검진내역서", 300, 80)]
    assert classify([pension])["doc_category"] == "pension"
    assert classify([checkup()])["doc_category"] == "health_checkup"
    assert classify([license_])["doc_category"] == "license"
    assert classify([[line("건강보험료 고지서", 300, 40)]]) is None


def test_name_and_number_cells_are_masked():
    lines = checkup()
    image, secrets = masked(lines)
    assert secrets == {"김하늘", "98765432101"}
    assert all(is_black(image, lines[i]) for i in (0, 1, 2, 6, 8))
    assert not any(is_black(image, lines[i]) for i in (3, 4, 5, 7, 9, 10, 11, 12)), "기간과 공공 전화는 남긴다"
    assert leaks([line("증번호 98765432101", 60, 320)], secrets)


def test_label_and_value_read_as_one_line():
    lines = [l for l in checkup() if l.text not in ("성명", "김하늘")] + [line("성명 김하늘", 60, 320)]
    image, secrets = masked(lines)
    assert "김하늘" in secrets
    assert image.getpixel((135, 330)) == (0, 0, 0)


@pytest.mark.parametrize("missing", ["성명", "김하늘", "증번호", "98765432101", "김하늘 귀하"])
def test_stops_when_private_cell_is_not_found(missing):
    with pytest.raises(MaskingError) as error:
        masked([l for l in checkup() if l.text != missing])
    assert "김하늘" not in str(error.value)


def perfect(category):
    """정답대로 답하는 가짜 모델."""
    sections = {}
    for item in load_answer(category)["document"]["items"]:
        section = sections.setdefault(item["section"], {"name": item["section"]})
        if item["type"] == "table":
            section.setdefault("rows", []).append(["" if v == BLANK else v for v in item["data"].values()])
            continue
        texts = section.setdefault("texts", [])
        label = target_label(item) or "모두"
        if f"[{label}]" != section.get("_label", "[모두]"):
            texts.append(f"[{label}]")
        section["_label"] = f"[{label}]"
        texts.append("· " + item["text"])

    def ask(model, image, prompt, schema):
        names = [s["properties"]["name"]["enum"][0] for s in schema["properties"]["sections"]["items"]["anyOf"]]
        return {"year": 2026, "sections": [{k: v for k, v in sections[n].items() if k != "_label"} for n in names]}
    return ask


@pytest.mark.parametrize("category", CATEGORIES)
def test_perfect_reading_equals_answer(category):
    form, want = FORMS[category], load_answer(category)["document"]
    count = len(form["pages"])
    pages, year = read_pages(form, [Image.new("RGB", (100, 100))] * count, [[]] * count, perfect(category))
    result = decide(form, pages, year, 0)
    assert result.status == "ok" and result.document.doc_year == 2026
    assert [i.model_dump() for i in result.document.items] == want["items"]


def test_changed_cost_is_not_confirmed():
    right = perfect("health_checkup")

    def ask(model, *args):
        answer = json.loads(json.dumps(right(model, *args)))
        for section in answer["sections"]:
            if "rows" in section and "Qwen" in model:
                section["rows"][2][3] = "없음"
        return answer
    form = FORMS["health_checkup"]
    pages, year = read_pages(form, [Image.new("RGB", (100, 100))] * 2, [[]] * 2, ask)
    items = decide(form, pages, year, 0).document.items
    assert [i.section for i in items if i.status == "unclear"] == ["검진항목·비용"]
    assert not any("위암 (40세 이상)" in i.text for i in items)
