"""실제 노트북 OCR까지 돌리는 시험. 약 1분 걸린다."""

import json
import logging
from pathlib import Path

import pytest

import ocr.local_ocr as local_ocr
from ocr.classify import compact
from ocr.image_input import load_photo
from ocr.masking import OcrLine
from ocr.prepare import prepare

ROOT = Path(__file__).parents[1]
ANSWER = json.loads((ROOT / "samples/answers/license.json").read_text(encoding="utf-8"))
PRIVATE = [compact(v) for v in ANSWER["private"].values()]


def photo(name):
    return load_photo(ROOT / f"samples/license/{name}.jpg")


@pytest.mark.parametrize("names", [("normal1", "normal2"), ("tilt1", "tilt2")])
def test_private_values_are_gone(names, capfd, caplog, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    caplog.set_level(logging.DEBUG)
    result = prepare([photo(n) for n in names])
    assert result.reason is None
    assert result.form["doc_category"] == "license"
    texts = [compact("".join(l.text for l in local_ocr.read_lines(i))) for i in result.images]
    logs = compact("".join(capfd.readouterr()) + caplog.text)
    for value in PRIVATE + ["홍길동", "가나구", "다라로", "0000-1234"]:
        assert value not in texts[0] + texts[1]
        assert value not in logs
    assert "2023년" in texts[0] and "13,000원" in texts[0]
    assert "053-320-2400" in texts[1], "공공 전화는 남긴다"
    assert not list(tmp_path.iterdir()), "파일을 남기지 않는다"


def test_bad_photo_never_reaches_ocr():
    def never(_):
        raise AssertionError("나쁜 사진은 읽지 않는다")

    result = prepare([photo("normal1"), photo("blur2")], never)
    assert (result.reason, result.page, result.images) == ("blurry", 2, ())


def test_unknown_form_stops():
    line = OcrLine("전기요금 고지서", ((0, 0), (200, 0), (200, 20), (0, 20)))
    assert prepare([photo("normal1")], lambda _: [line]).reason == "unknown_form"


def test_leak_after_masking_stops():
    """가린 뒤에도 이름이 읽히면 사진을 내보내지 않는다."""
    def box(text, y):
        return OcrLine(text, ((100, y), (900, y), (900, y + 40), (100, y + 40)))

    lines = [box("홍길동 귀하", 100), box("운전면허 적성검사 안내문", 400),
             box("2023년은 홍길동 님의 적성검사기간 입니다.", 500)]
    result = prepare([photo("normal1")], lambda _: lines)
    assert (result.reason, result.images) == ("name_not_found", ())
