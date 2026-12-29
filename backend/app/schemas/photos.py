from typing import Annotated, Literal

from pydantic import BaseModel, Field


# 서버의 파일 경로가 들어오지 못하게 화면이 찍은 사진만 받는다
PhotoData = Annotated[
    str,
    Field(pattern=r"^data:image/")
]


class PhotosRequest(BaseModel):

    # 앞면, 뒷면 순서로 지금까지 찍은 사진 전체
    photos: list[PhotoData] = Field(
        min_length=1,
        max_length=2
    )


class PhotosResponse(BaseModel):

    status: Literal["add", "retake", "complete"]

    # 다시 찍을 사진의 순서 (0부터 시작)
    photo_index: int | None = None

    display_text: str
    speech_text: str
