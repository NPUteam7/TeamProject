"""휴대폰 카메라와 화면을 이어 주는 부분을 시험한다. 휴대폰은 쓰지 않는다."""

import asyncio

import httpx
import pytest

from app.main import app
from app.services import phone_camera as service
from app.services.phone_camera import phone_camera


@pytest.fixture(autouse=True)
def fresh():
    phone_camera.__init__()


def talk(steps):
    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            return await steps(client)
    return asyncio.run(run())


def test_screen_is_told_when_the_phone_is_missing():
    async def steps(client):
        return await client.get("/camera/frame"), await client.post("/camera/photo")
    assert [r.status_code for r in talk(steps)] == [503, 503]


def test_phone_sends_video_only_while_the_screen_watches():
    async def steps(client):
        assert (await client.post("/phone/frame?page=2")).json() == {"watching": False, "shot": None}
        assert (await client.get("/camera/frame")).status_code == 204
        assert (await client.post("/phone/frame?page=2", content=b"video")).json()["watching"]
        assert (await client.get("/camera/frame")).content == b"video"
        phone_camera.watched_at -= service.WATCH_TIMEOUT
        assert not (await client.post("/phone/frame?page=2", content=b"video")).json()["watching"]
        assert phone_camera.frame is None, "보지 않을 때는 영상을 남기지 않는다"
    talk(steps)


def test_only_the_newest_page_is_used():
    async def steps(client):
        await client.get("/camera/frame")
        await client.post("/phone/frame?page=2", content=b"new")
        assert not (await client.post("/phone/frame?page=1", content=b"black")).json()["watching"]
        assert (await client.get("/camera/frame")).content == b"new"
        phone_camera.seen_at -= service.PHONE_TIMEOUT      # 나중 페이지를 닫았다
        assert (await client.post("/phone/frame?page=1", content=b"old")).json()["watching"]
        assert (await client.get("/camera/frame")).content == b"old"
    talk(steps)


def test_button_takes_a_photo_on_the_phone():
    async def steps(client):
        await client.post("/phone/frame?page=2")
        waiting = asyncio.create_task(client.post("/camera/photo"))
        await asyncio.sleep(0.01)
        shot = (await client.post("/phone/frame?page=2")).json()["shot"]
        await client.post(f"/phone/photo/{shot - 1}", content=b"old")      # 늦게 온 지난 사진
        assert not waiting.done()
        await client.post(f"/phone/photo/{shot}", content=b"photo")
        reply = await waiting
        assert reply.content == b"photo" and reply.headers["content-type"] == "image/jpeg"
        assert (await client.post("/phone/frame?page=2")).json()["shot"] is None
        assert phone_camera.shot is None, "전달한 사진은 남기지 않는다"
    talk(steps)


def test_phone_that_never_answers(monkeypatch):
    monkeypatch.setattr(service, "SHOT_TIMEOUT", 0.05)

    async def steps(client):
        await client.post("/phone/frame?page=2")
        return await client.post("/camera/photo")
    assert talk(steps).status_code == 504 and phone_camera.shot is None


def test_phone_page_is_served():
    async def steps(client):
        return await client.get("/phone")
    page = talk(steps)
    assert page.status_code == 200 and "takePhoto" in page.text
