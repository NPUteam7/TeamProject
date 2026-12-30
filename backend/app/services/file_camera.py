import io
import sys

from pathlib import Path

import numpy as np
import pymupdf

from PIL import Image, ImageOps

# A의 사진 검사 코드를 불러온다
sys.path.append(
    str(Path(__file__).resolve().parents[3] / "document-ocr")
)

from ocr.image_input import check_photo  # noqa: E402


# 휴대폰이 보내는 사진과 같은 크기(긴 변)
PHOTO_SIZE = 2800

# 화면에 보여 줄 미리보기의 긴 변
PREVIEW_SIZE = 960

# 문서는 항상 앞뒤 두 장을 찍는다
PAGE_COUNT = 2

BLANK_SIZE = (1980, PHOTO_SIZE)
BLANK_COLOR = (235, 235, 230)

# 여백 없이 스캔한 파일의 둘레에 넣을 여백(긴 변에 대한 비율)
MARGIN = 0.05


class UnreadableFileError(Exception):
    pass


def to_jpeg(image: Image.Image) -> bytes:

    buffer = io.BytesIO()
    image.convert("RGB").save(buffer, "JPEG", quality=92)

    return buffer.getvalue()


def make_preview(photo: bytes) -> bytes:

    with Image.open(io.BytesIO(photo)) as image:

        image.thumbnail((PREVIEW_SIZE, PREVIEW_SIZE))

        return to_jpeg(image)


def render_pdf(data: bytes) -> tuple[list[bytes], int]:

    with pymupdf.open(stream=data, filetype="pdf") as pdf:

        pages = []

        for page in pdf.pages(0, min(len(pdf), PAGE_COUNT)):

            scale = PHOTO_SIZE / max(page.rect.width, page.rect.height)

            pixmap = page.get_pixmap(
                matrix=pymupdf.Matrix(scale, scale),
                alpha=False
            )

            pages.append(pixmap.tobytes("jpg", jpg_quality=92))

        return pages, len(pdf)


def render_photo(data: bytes) -> tuple[list[bytes], int]:

    with Image.open(io.BytesIO(data)) as image:

        # 휴대폰 사진은 돌려서 봐야 하는 방향이 따로 적혀 있다
        photo = ImageOps.exif_transpose(image)
        photo.thumbnail((PHOTO_SIZE, PHOTO_SIZE))

        return [to_jpeg(photo)], 1


# 스캔한 파일은 글자가 끝에 붙어 있어 잘린 사진으로 잘못 막힌다.
# 그런 파일에만 종이색 여백을 두른다. 정말 잘린 파일도 통과하므로 문서 전체가 나온 파일을 써야 한다
def add_margin(photo: bytes) -> bytes:

    with Image.open(io.BytesIO(photo)) as image:

        if check_photo(image) != "cropped":
            return photo

        # 너무 하얀 여백은 빛 반사로 잘못 볼 수 있다
        paper = np.percentile(np.asarray(image.convert("RGB")), 85, axis=(0, 1))
        color = tuple(min(int(level), 250) for level in paper)

        framed = ImageOps.expand(
            image.convert("RGB"),
            int(max(image.size) * MARGIN),
            color
        )
        framed.thumbnail((PHOTO_SIZE, PHOTO_SIZE))

        return to_jpeg(framed)


# 휴대폰으로 찍는 대신 PDF나 사진 파일을 보여 준다.
# 촬영 문제와 그 뒤의 문제를 나눠 확인할 때, 휴대폰을 쓸 수 없을 때 사용한다.
# 파일은 메모리에만 둔다
class FileCamera:

    def __init__(self):

        # 앞면과 뒷면의 (사진, 미리보기)
        self.pages: list[tuple[bytes, bytes]] = []

    @property
    def in_use(self) -> bool:
        return bool(self.pages)

    # 파일에 들어 있는 전체 쪽 수를 반환한다
    def load(self, data: bytes) -> int:

        try:
            render = render_pdf if data[:1024].find(b"%PDF-") >= 0 else render_photo
            photos, total = render(data)
            photos = [add_margin(photo) for photo in photos]

        except Exception as e:
            raise UnreadableFileError from e

        if not photos:
            raise UnreadableFileError

        # 한 쪽짜리 문서의 뒷면은 빈 종이로 채운다
        while len(photos) < PAGE_COUNT:
            photos.append(to_jpeg(Image.new("RGB", BLANK_SIZE, BLANK_COLOR)))

        pages = [(photo, make_preview(photo)) for photo in photos]

        # 화면이 계속 미리보기를 부르므로 모두 준비한 뒤 한 번에 바꾼다
        self.pages = pages

        return total

    def clear(self):

        self.pages = []

    # page는 화면이 찍으려는 사진의 순서(0부터).
    # 서버가 기억하면 창이 여러 개일 때 앞뒤가 섞이므로 화면이 매번 알려 준다
    def watch(self, page: int) -> bytes:
        return self.pages[page][1]

    def take_photo(self, page: int) -> bytes:
        return self.pages[page][0]


file_camera = FileCamera()
