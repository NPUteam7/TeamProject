import json
import re
from html import unescape
from pathlib import Path

import pytest
from PIL import Image

from ocr.schema import Document
from samples.make_license import build_pages, target_label

ROOT = Path(__file__).parents[1]
ANSWER = json.loads((ROOT / "samples/answers/license.json").read_text(encoding="utf-8"))
FORM = json.loads((ROOT / "ocr/forms/license.json").read_text(encoding="utf-8"))
ITEMS = ANSWER["document"]["items"]
PAGES = build_pages(ANSWER)


def test_answer_is_valid_and_has_no_private_value():
    Document.model_validate(ANSWER["document"])
    text = json.dumps(ANSWER["document"], ensure_ascii=False)
    assert not [name for name, value in ANSWER["private"].items() if value in text]


def test_form_matches_answer():
    for page in FORM["pages"]:
        items = [i for i in ITEMS if i["page"] == page["page"]]
        assert [s["name"] for s in page["sections"]] == list(dict.fromkeys(i["section"] for i in items))
        for section in page["sections"]:
            rows = [i for i in items if i["section"] == section["name"]]
            if section["kind"] == "table":
                assert len(rows) == section["rows"] == 27
                assert all(list(r["data"]) == section["columns"] for r in rows)
    required = {s["name"] for p in FORM["pages"] for s in p["sections"] if s["required"]}
    assert required == {"준비물", "신청장소", "수수료"}


def test_form_has_no_answer_values():
    text = json.dumps(FORM, ensure_ascii=False)
    assert not re.search(r"\d+원|\d{3,4}-\d{4}|\d{4}년", text)


def test_every_answer_is_printed():
    for item in ITEMS:
        page = unescape(PAGES[item["page"] - 1])
        texts = item["data"].values() if item["data"] else [item["text"]]
        for text in texts:
            assert text.replace("[이름 가림]", ANSWER["private"]["이름"]) in page, item["id"]


def test_printed_target_matches_answer():
    """그림에서 바로 위에 있는 대상 표시가 정답의 적용 대상과 같아야 한다."""
    for item in ITEMS:
        if item["type"] == "table" or item["section"] == "적성검사 기간":
            continue
        for block in PAGES[item["page"] - 1].split("<div class=box>")[1:]:
            block = unescape(block)
            if f"<h2>{item['section']}</h2>" not in block:
                continue
            label = "모두"
            found = []
            needle = next(iter(item["data"].values()), item["text"])
            for part in re.split(r"(?=<div class=(?:g|p|flow)>)", block):
                if match := re.match(r"<div class=g>\[(.+?)\]", part):
                    label = match[1]
                elif needle in part:
                    found.append(label)
            assert (target_label(item) or "모두") in found, item["id"]


@pytest.mark.parametrize("name", ["normal", "blur", "dark", "tilt", "crop"])
def test_photos_exist(name):
    for page in (1, 2):
        with Image.open(ROOT / f"samples/license/{name}{page}.jpg") as image:
            assert min(image.size) > 1000
