import asyncio
import time


# 이 시간(초) 안에 소식이 없으면 휴대폰 연결이 끊긴 것으로 본다
PHONE_TIMEOUT = 5

# 화면이 영상을 달라고 한 뒤 이 시간(초) 동안만 휴대폰이 영상을 보낸다
WATCH_TIMEOUT = 2

# 사진을 찍고 받을 때까지 기다리는 시간(초)
SHOT_TIMEOUT = 15


class PhoneNotConnectedError(Exception):
    pass


# 휴대폰의 카메라 페이지와 노트북 화면을 이어 준다.
# 영상과 사진은 메모리에만 두고, 전달하면 바로 지운다
class PhoneCamera:

    def __init__(self):

        self.page = 0
        self.frame: bytes | None = None
        self.seen_at = 0.0
        self.watched_at = 0.0
        self.shot_id = 0
        self.shot: asyncio.Future | None = None

    @property
    def connected(self) -> bool:
        return time.monotonic() - self.seen_at < PHONE_TIMEOUT

    # 휴대폰이 영상을 보내면 할 일을 알려 준다.
    # page는 카메라 페이지를 연 시각. 여러 개 열려 있으면 가장 나중 것만 쓴다.
    # 나중 것이 닫혀 소식이 끊기면 남아 있는 것을 쓴다
    def report(self, frame: bytes, page: int) -> dict:

        if page < self.page and self.connected:
            return {"watching": False, "shot": None}

        self.page = page

        now = time.monotonic()
        watching = now - self.watched_at < WATCH_TIMEOUT

        self.seen_at = now
        self.frame = frame if frame and watching else None

        return {
            "watching": watching,
            "shot": self.shot_id if self.shot else None
        }

    # 화면에 보여 줄 가장 최근 영상
    def watch(self) -> bytes | None:

        self.watched_at = time.monotonic()

        if not self.connected:
            self.frame = None
            raise PhoneNotConnectedError

        return self.frame

    # 휴대폰에 사진을 찍게 하고 도착할 때까지 기다린다
    async def take_photo(self) -> bytes:

        if not self.connected:
            raise PhoneNotConnectedError

        # 이미 찍는 중이면 같은 사진을 함께 기다린다
        if self.shot is None:
            self.shot_id += 1
            self.shot = asyncio.get_running_loop().create_future()

        shot = self.shot

        try:
            return await asyncio.wait_for(
                asyncio.shield(shot),
                SHOT_TIMEOUT
            )

        finally:
            if self.shot is shot:
                self.shot = None

    # 휴대폰이 찍은 사진을 받는다. 늦게 온 사진은 버린다
    def deliver(self, shot_id: int, photo: bytes):

        if (
            self.shot
            and shot_id == self.shot_id
            and not self.shot.done()
        ):
            self.shot.set_result(photo)


phone_camera = PhoneCamera()
