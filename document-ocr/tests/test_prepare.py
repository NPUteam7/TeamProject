"""실제 노트북 OCR까지 돌리는 시험. 약 1분 걸린다."""

import json
import logging
import math
from pathlib import Path

import pytest
from PIL import Image

import ocr.local_ocr as local_ocr
from ocr.classify import compact
from ocr.image_input import load_photo
from ocr.masking import OcrLine
from ocr.pipeline import recognize
from ocr.prepare import prepare, touches_edge
from tests.fake_server import FakeServer

ROOT = Path(__file__).parents[1]
ANSWER = json.loads((ROOT / "samples/answers/license.json").read_text(encoding="utf-8"))
PRIVATE = [compact(v) for v in ANSWER["private"].values()]


def photo(name):
    return load_photo(ROOT / f"samples/license/{name}.jpg")


def turned(path, degrees):
    """기준보다 조금 덜 기울어져, 다시 찍지 않고 서버로 보내는 사진을 만든다."""
    return load_photo(path).rotate(degrees, expand=True, fillcolor=(112, 112, 112),
                                   resample=Image.Resampling.BICUBIC)


@pytest.mark.parametrize("degrees", [0, 3])     # 견본이 이미 1도 기울어 있어 모두 4도가 된다
def test_nothing_private_leaves_the_laptop(degrees, capfd, caplog, tmp_path, monkeypatch):
    """서버로 보내는 모든 사진을 다시 읽어, 가짜 이름과 주소가 없는지 본다."""
    monkeypatch.chdir(tmp_path)
    caplog.set_level(logging.DEBUG)

    def misread(answer):
        answer["수수료"]["texts"][0] = "18,000원"

    server, sent = FakeServer(first=misread, again=lambda answer: None), []

    def ask(model, image, prompt, schema):
        if not any(image is old for old in sent):
            sent.append(image)
        answer = server(model, image, prompt, schema)
        if [s["name"] for s in answer["sections"]] == ["운전면허시험장"]:
            table = answer["sections"][0]       # 오른쪽 조각은 사진의 오른쪽 여백까지 들어가 더 넓다
            table["rows"] = table["rows"][:14] if image.width < 1450 else table["rows"][14:]
            if table["rows"][0][1] == "〃":
                table["rows"][0][1] = "1577-1120"
        return answer

    photos = [turned(ROOT / f"samples/license/normal{n}.jpg", degrees) for n in (1, 2)]
    monkeypatch.setattr("ocr.pipeline.load_photos", lambda _: photos)
    result = recognize(photos, ask=ask)
    assert result.status == "ok"
    assert len(sent) == 5, "두 면, 좌우 표 조각, 다시 읽을 구역"
    again = sent.pop()
    assert again.height < max(i.height for i in sent) * 0.5, "구역만 잘라 보낸다"

    texts = [compact("".join(l.text for l in local_ocr.read_lines(image))) for image in [*sent, again]]
    outside = "".join(texts) + compact("".join(capfd.readouterr()) + caplog.text + result.model_dump_json())
    for value in PRIVATE + ["홍길동", "가나구", "다라로", "0000-1234"]:
        assert value not in outside
    assert any("2023년" in t and "13,000원" in t for t in texts[:4])
    assert any("053-320-2400" in t for t in texts[:4]), "공공 전화는 남긴다"
    assert "13,000원" in texts[4], "수수료 구역이 잘린 사진에 있다"
    assert not list(tmp_path.iterdir()), "파일을 남기지 않는다"


def title(text):
    return [OcrLine(text, ((0, 0), (400, 0), (400, 20), (0, 20)))]


def test_bad_photo_never_reaches_ocr():
    def never(_):
        raise AssertionError("나쁜 사진은 읽지 않는다")

    result = prepare([photo("blur2"), photo("normal2")], never)
    assert (result.reason, result.page, result.images) == ("blurry", 1, ())


def test_bad_back_is_retaken_without_reading_it():
    """뒷면이 있는 문서는 앞면만 읽고, 나쁜 뒷면은 읽지 않고 다시 찍게 한다."""
    read = []

    def reader(image):
        read.append(image)
        return title("운전면허 적성검사 안내문")

    result = prepare([photo("normal1"), photo("blur2")], reader)
    assert (result.reason, result.page, result.images, len(read)) == ("blurry", 2, (), 1)


@pytest.mark.parametrize("back", ["blank", "printed"])
def test_back_of_one_page_notice_is_ignored(back):
    """항상 두 장을 찍으므로, 한 장짜리 기초연금은 뒷면에 무엇이 찍혀도 쓰지 않는다."""
    front, read = load_photo(ROOT / "samples/pension/normal1.jpg"), []
    second = photo("normal2") if back == "printed" else Image.new("RGB", front.size, (225, 222, 215))

    def reader(image):
        assert image is not second, "뒷면은 읽지 않는다"
        read.append(image)
        return title("기초연금 신청 안내문")

    result = prepare([front, second], reader)
    assert (result.reason, result.form["doc_category"], len(result.images)) == (None, "pension", 1)


def test_tilted_photo_is_retaken():
    """많이 기울어진 사진은 서버로 보내지 않고 다시 찍게 한다."""
    def never(*_):
        raise AssertionError("기울어진 사진은 서버로 보내지 않는다")

    result = recognize([ROOT / "samples/license/tilt1.jpg"], ask=never)
    assert (result.status, result.retake_reason, result.retake_page) == ("retake", "tilted", 1)
    assert result.document is None


@pytest.mark.parametrize("degrees,reason", [(-6, "tilted"), (-4, "unknown_form"), (4, "unknown_form"), (6, "tilted")])
def test_tilt_limit(degrees, reason):
    """기준 안쪽은 다음 단계(문서 종류 확인)로 넘어간다."""
    x, y = 400 * math.cos(math.radians(degrees)), 400 * math.sin(math.radians(degrees))
    line = OcrLine("전기요금 고지서", ((0, 0), (x, y), (x, y + 20), (0, 20)))
    assert prepare([photo("normal1")], lambda _: [line]).reason == reason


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


def test_retake_result_without_server():
    def never(*_):
        raise AssertionError("나쁜 사진은 서버로 보내지 않는다")

    result = recognize([ROOT / "samples/license/dark1.jpg"], 1, ask=never)
    assert (result.status, result.retake_reason, result.retake_page) == ("retake", "dark", 1)
    assert (result.retake_count, result.can_retry, result.document) == (1, True, None)


@pytest.mark.parametrize("degrees", [0, 3])
def test_checkup_name_and_number_are_hidden(degrees):
    """건강검진표의 받는 사람, 성명, 증번호가 가린 사진에서 읽히지 않는다."""
    private = json.loads((ROOT / "samples/answers/health_checkup.json").read_text(encoding="utf-8"))["private"]
    ready = prepare([turned(ROOT / "samples/health_checkup/normal1.jpg", degrees)])
    assert ready.reason is None and ready.form["doc_category"] == "health_checkup"
    text = compact("".join(l.text for l in local_ocr.read_lines(ready.images[0])))
    assert not [name for name, value in private.items() if compact(value) in text]
    assert "2026년12월31일까지" in text and "1577-1000" in text


@pytest.mark.parametrize("left,cut", [(10, True), (100, False)])
def test_desk_pattern_is_not_a_cut_off_text(left, cut, monkeypatch):
    """사진 끝에 무늬가 있어도 글자가 끝에 닿지 않았으면 잘린 것이 아니다."""
    line = OcrLine("전기요금 고지서", ((left, 500), (left + 300, 500), (left + 300, 530), (left, 530)))
    assert touches_edge([line], (1000, 1400)) is cut
    monkeypatch.setattr("ocr.prepare.check_photo", lambda _: "cropped")
    assert prepare([Image.new("RGB", (1000, 1400))], lambda _: [line]).reason == ("cropped" if cut else "unknown_form")
