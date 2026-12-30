"""휴대폰 대신 PDF나 사진 파일을 쓰는 부분을 시험한다. 모델은 쓰지 않는다."""

import io

import pymupdf
import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from app.main import app
from app.services import file_camera as service
from app.services.file_camera import file_camera
from app.services.phone_camera import phone_camera

client = TestClient(app)      # with를 쓰지 않으면 음성 모델과 공식 자료를 불러오지 않는다


@pytest.fixture(autouse=True)
def fresh():
    file_camera.clear()
    phone_camera.__init__()
    yield
    file_camera.clear()


def pdf(*colors):
    document = pymupdf.open()
    for color in colors:
        page = document.new_page(width=595, height=842)
        page.draw_rect(page.rect, fill=color, color=color)
    return document.tobytes()


def picture(size, exif=None):
    buffer = io.BytesIO()
    Image.new("RGB", size, "red").save(buffer, "JPEG", **({"exif": exif} if exif else {}))
    return buffer.getvalue()


def shoot(path="/camera/photo", method="POST"):
    reply = client.request(method, path)
    assert reply.status_code == 200 and reply.headers["content-type"] == "image/jpeg"
    image = Image.open(io.BytesIO(reply.content)).convert("RGB")
    return image.size, image.getpixel((image.width // 2, image.height // 2))


def is_close(color, expected):
    return all(abs(a - b) < 12 for a, b in zip(color, expected))


def test_screen_chooses_the_page():
    """서버는 쪽을 기억하지 않는다. 창 두 개가 번갈아 불러도 앞뒤가 섞이지 않는다."""
    assert client.post("/camera/file", content=pdf((1, 0, 0), (0, 0, 1))).json() == {"pages": 2}
    red, blue = (255, 0, 0), (0, 0, 255)
    for page, color in ((0, red), (1, blue), (0, red), (1, blue)):
        assert is_close(shoot(f"/camera/photo?page={page}")[1], color)
        assert is_close(shoot(f"/camera/frame?page={page}", "GET")[1], color)
    assert is_close(shoot()[1], red)
    assert client.post("/camera/photo?page=2").status_code == 422


def test_photo_is_large_and_preview_is_small():
    client.post("/camera/file", content=pdf((1, 0, 0)))
    assert max(shoot()[0]) == 2800 and max(shoot("/camera/frame", "GET")[0]) == 960


def test_screen_can_ask_while_the_file_is_being_prepared(monkeypatch):
    client.post("/camera/file", content=pdf((1, 0, 0)))
    make_preview, seen = service.make_preview, []

    def slow(photo):
        seen.append(is_close(shoot("/camera/frame", "GET")[1], (255, 0, 0)))      # 준비하는 동안에는 앞의 파일
        return make_preview(photo)
    monkeypatch.setattr(service, "make_preview", slow)
    file_camera.load(pdf((0, 0, 1), (0, 0, 1)))
    assert seen == [True, True] and is_close(shoot("/camera/frame", "GET")[1], (0, 0, 255))


def test_single_page_gets_a_blank_back():
    assert client.post("/camera/file", content=pdf((1, 0, 0))).json() == {"pages": 1}
    assert is_close(shoot("/camera/photo?page=1")[1], (235, 235, 230))


def test_only_the_first_two_pages_are_kept():
    assert client.post("/camera/file", content=pdf(*[(1, 0, 0)] * 5)).json() == {"pages": 5}
    assert len(file_camera.pages) == 2


def test_photo_file_is_turned_upright_and_shrunk():
    exif = Image.Exif()
    exif[0x0112] = 6      # 휴대폰을 세워 찍은 사진
    client.post("/camera/file", content=picture((4000, 3000), exif))
    assert shoot()[0] == (2100, 2800)


def scan(gap):
    """글줄이 종이 끝에서 gap만큼 떨어진 스캔 파일."""
    image = Image.new("RGB", (1000, 1400), (244, 244, 240))
    draw = ImageDraw.Draw(image)
    for y in range(gap, 1400 - gap, 24):
        for x in range(gap, 1000 - gap, 16):
            draw.rectangle((x, y, min(x + 8, 999 - gap), min(y + 11, 1399 - gap)), fill="black")
    return image


def test_scan_without_margin_is_not_mistaken_for_cropped():
    assert service.check_photo(scan(0)) == "cropped"
    as_pdf = io.BytesIO()
    scan(0).save(as_pdf, "PDF", resolution=100)
    for data in (service.to_jpeg(scan(0)), as_pdf.getvalue()):
        file_camera.load(data)
        with Image.open(io.BytesIO(file_camera.take_photo(0))) as image:
            assert service.check_photo(image) is None and max(image.size) <= 2800


def test_file_with_margin_is_not_changed():
    before = service.render_photo(service.to_jpeg(scan(100)))[0][0]
    file_camera.load(service.to_jpeg(scan(100)))
    assert file_camera.take_photo(0) == before


def test_unreadable_file_keeps_the_last_one():
    client.post("/camera/file", content=pdf((1, 0, 0)))
    for data in (b"", b"hello", b"%PDF-1.7 broken"):
        assert client.post("/camera/file", content=data).status_code == 400, data
    assert is_close(shoot()[1], (255, 0, 0))


def test_phone_is_used_again_after_stopping():
    client.post("/camera/file", content=pdf((1, 0, 0)))
    assert client.get("/camera/file").json() == {"in_use": True}
    assert client.delete("/camera/file").json() == {"in_use": False}
    assert client.get("/camera/file").json() == {"in_use": False}
    assert client.get("/camera/frame").status_code == 503
