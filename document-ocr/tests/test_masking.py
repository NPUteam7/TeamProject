import math

import pytest
from PIL import Image

from ocr.classify import classify, load_forms
from ocr.masking import MaskingError, OcrLine, leaks, mask_pages, straighten
from ocr.prepare import is_sideways

FORM = next(f for f in load_forms() if f["doc_category"] == "license")


def line(text, x, y, height=20):
    width = height * sum(0.35 if c == " " else 1 if "가" <= c <= "힣" else 0.6 for c in text)
    return OcrLine(text, ((x, y), (x + width, y), (x + width, y + height), (x, y + height)))


def front(period="2023년은 홍길동 님의 적성검사기간 입니다."):
    return [
        line("받는 사람", 500, 40), line("서울특별시 가나구 다라로 12", 500, 70),
        line("홍길동 귀하", 500, 100), line("NO. 0000-1234-5678", 500, 130),
        line("운전면허 적성검사 안내문", 300, 260, 30), line(period, 200, 320),
        line("준비물", 60, 400), line("상세한 내용은 1577-1120 문의", 200, 400),
    ]


BACK = [line("인터넷 접수", 60, 40), line("053-320-2400-1", 300, 300), line("서울 강남구 테헤란로114번길 23", 500, 300)]


def paper():
    return Image.new("RGB", (1000, 800), "white")


def is_black(image, x, y):
    return image.getpixel((int(x), int(y))) == (0, 0, 0)


def center(item):
    left, top, right, bottom = item.box
    return (left + right) / 2, (top + bottom) / 2


def test_masks_only_private_parts():
    lines = front()
    (first, second), _, changed, names = mask_pages([(paper(), lines), (paper(), BACK)], FORM)
    assert names == {"홍길동"}
    assert changed == [True, False]
    for private in lines[:4]:
        assert is_black(first, *center(private))
    assert is_black(first, 520, 170), "바코드 자리"
    period = lines[5]
    unit = (period.box[2] - period.box[0]) / (len("년은홍길동님의적성검사기간입니다") + 5 * 0.6 + 4 * 0.35)
    assert is_black(first, 200 + unit * 6.25, 330), "이름"
    assert not is_black(first, 210, 330), "연도는 남긴다"
    for public in lines[4:5] + lines[6:]:
        assert not is_black(first, *center(public))
    assert not any(is_black(second, *center(l)) for l in BACK), "공공 전화와 주소는 남긴다"


def test_name_in_separate_box():
    lines = [l for l in front() if "적성검사기간" not in l.text]
    lines += [line("2023년은", 100, 320), line("홍길동", 200, 320), line("님의 적성검사기간 입니다.", 275, 320)]
    (first, _), _, _, names = mask_pages([(paper(), lines), (paper(), BACK)], FORM)
    assert names == {"홍길동"}
    assert is_black(first, 230, 330)
    assert not is_black(first, 120, 330)


@pytest.mark.parametrize("missing", ["적성검사기간", "귀하"])
def test_stops_when_name_is_not_found(missing):
    lines = [l for l in front() if missing not in l.text]
    with pytest.raises(MaskingError) as error:
        mask_pages([(paper(), lines), (paper(), BACK)], FORM)
    assert "홍길동" not in str(error.value)


def test_same_name_elsewhere_and_numbers_are_masked():
    extra = [line("홍길동 님 안내", 60, 500), line("연락처 010-1234-5678", 60, 540),
             line("900101-1234567", 60, 580), line("계좌 123-456-789012", 60, 620)]
    (_, second), _, _, _ = mask_pages([(paper(), front()), (paper(), BACK + extra)], FORM)
    assert is_black(second, 80, 510)
    assert is_black(second, 200, 550)
    assert is_black(second, 100, 590)
    assert is_black(second, 160, 630)


def test_leaks():
    assert not leaks(BACK, {"홍길동"})
    assert leaks([line("홍 길동 님", 0, 0)], {"홍길동"})
    assert leaks([line("NO. 0000-1234", 0, 0)], set())
    assert leaks([line("010-1234-5678", 0, 0)], set())


@pytest.mark.parametrize("degrees", [-12, 0, 12])
def test_straighten(degrees):
    angle = math.radians(degrees)

    def turn(x, y):
        x, y = x - 500, y - 400
        return x * math.cos(angle) - y * math.sin(angle) + 500, x * math.sin(angle) + y * math.cos(angle) + 400

    lines = [OcrLine(l.text, tuple(turn(*p) for p in l.points)) for l in front()]
    _, moved = straighten(paper(), lines)
    for item in moved:
        assert abs(item.points[0][1] - item.points[1][1]) < 1


def test_classify():
    assert classify([front(), BACK])["doc_category"] == "license"
    assert classify([[line("전기요금 고지서", 0, 0)]]) is None
    assert classify([BACK]) is None


def test_classify_old_license_form():
    """2017년 양식은 칸 구성이 달라서 따로 알아본다."""
    old = classify([front() + [line("근무시간", 60, 460)]])
    assert old["doc_category"] == "license" and len(old["pages"]) == 1
    assert "근무시간" in [s["name"] for s in old["pages"][0]["sections"]]
    assert len(classify([front()])["pages"]) == 2


def test_sideways_page_is_found():
    lines = front()
    turned = [OcrLine(l.text, tuple((800 - y, x) for x, y in l.points)) for l in lines]
    assert is_sideways(turned)
    assert not is_sideways(lines)
    assert not is_sideways([])
