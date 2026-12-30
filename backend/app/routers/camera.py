import asyncio

from pathlib import Path

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse

from app.services.file_camera import UnreadableFileError, file_camera
from app.services.phone_camera import (
    PhoneNotConnectedError,
    phone_camera
)


router = APIRouter(tags=["Camera"])

STATIC = Path(__file__).parents[1] / "static"

NOT_CONNECTED = HTTPException(
    status_code=503,
    detail="휴대폰 카메라가 연결되지 않았습니다."
)


# ── 휴대폰이 부르는 주소 ──────────────────────────

@router.get("/phone", include_in_schema=False)
def get_phone_page():

    return FileResponse(
        STATIC / "phone.html",
        headers={"Cache-Control": "no-store"}
    )


# 영상을 받고, 계속 보낼지와 사진을 찍을지를 알려 준다
@router.post("/phone/frame")
async def receive_frame(request: Request, page: int):

    return phone_camera.report(await request.body(), page)


@router.post("/phone/photo/{shot_id}", status_code=204)
async def receive_photo(shot_id: int, request: Request):

    phone_camera.deliver(shot_id, await request.body())


# ── 휴대폰 대신 파일을 쓸 때 부르는 주소 ──────────

@router.get("/file", include_in_schema=False)
def get_file_page():

    return FileResponse(
        STATIC / "file.html",
        headers={"Cache-Control": "no-store"}
    )


@router.get("/camera/file")
def get_file_state():

    return {"in_use": file_camera.in_use}


# PDF나 사진 파일을 본문에 그대로 담아 보낸다
@router.post("/camera/file")
async def use_file(request: Request):

    data = await request.body()

    try:
        pages = await run_in_threadpool(file_camera.load, data)

    except UnreadableFileError:
        raise HTTPException(
            status_code=400,
            detail="이 파일은 열 수 없어요."
        )

    return {"pages": pages}


@router.delete("/camera/file", status_code=204)
def stop_file():

    file_camera.clear()


# ── 화면이 부르는 주소 ────────────────────────────

# 영상이 아직 없으면 204
@router.get("/camera/frame")
async def get_frame():

    try:
        frame = (
            file_camera.watch()
            if file_camera.in_use
            else phone_camera.watch()
        )

    except PhoneNotConnectedError:
        raise NOT_CONNECTED

    if frame is None:
        return Response(status_code=204)

    return Response(
        frame,
        media_type="image/jpeg",
        headers={"Cache-Control": "no-store"}
    )


@router.post("/camera/photo")
async def take_photo():

    try:
        photo = (
            file_camera.take_photo()
            if file_camera.in_use
            else await phone_camera.take_photo()
        )

    except PhoneNotConnectedError:
        raise NOT_CONNECTED

    except asyncio.TimeoutError:
        raise HTTPException(
            status_code=504,
            detail="휴대폰에서 사진을 받지 못했습니다."
        )

    return Response(photo, media_type="image/jpeg")
