"""휴대폰 대신 PDF나 사진 파일을 쓰는 부분을 시험한다. 모델은 쓰지 않는다."""

import io

import pymupdf
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.main import app
from app.routers import session as session_router
from app.schemas.photos import PhotosResponse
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


def test_pages_follow_the_session(monkeypatch):
    replies = [PhotosResponse(status="add", display_text="", speech_text=""),
               PhotosResponse(status="retake", photo_index=1, display_text="", speech_text=""),
               PhotosResponse(status="retake", photo_index=0, display_text="", speech_text=""),
               PhotosResponse(status="complete", display_text="", speech_text="")]
    monkeypatch.setattr(session_router, "process_photos", lambda *_: replies.pop(0))
    assert client.post("/camera/file", content=pdf((1, 0, 0), (0, 0, 1))).json() == {"pages": 2}
    red, blue = (255, 0, 0), (0, 0, 255)
    seen = [shoot()[1]]
    for count in (1, 2, 2, 2):
        assert client.post("/session/s/photos", json={"photos": ["data:image/jpeg;base64,"] * count}).status_code == 200
        seen.append(shoot()[1])
    # 앞면 → 뒷면 → 뒷면 다시 → 앞면 다시 → 다음 문서의 앞면
    assert all(is_close(*pair) for pair in zip(seen, (red, blue, blue, red, red), strict=True)), seen


def test_going_home_opens_the_front_again():
    client.post("/camera/file", content=pdf((1, 0, 0), (0, 0, 1)))
    file_camera.turn_to(1)
    client.delete(f"/session/{client.post('/session').json()['session_id']}")
    assert file_camera.page == 0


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
    file_camera.turn_to(1)
    assert is_close(shoot()[1], (235, 235, 230))


def test_only_the_first_two_pages_are_kept():
    assert client.post("/camera/file", content=pdf(*[(1, 0, 0)] * 5)).json() == {"pages": 5}
    assert len(file_camera.pages) == 2


def test_photo_file_is_turned_upright_and_shrunk():
    exif = Image.Exif()
    exif[0x0112] = 6      # 휴대폰을 세워 찍은 사진
    client.post("/camera/file", content=picture((4000, 3000), exif))
    assert shoot()[0] == (2100, 2800)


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
