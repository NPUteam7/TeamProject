import io

import pymupdf

from PIL import Image, ImageOps


# 휴대폰이 보내는 사진과 같은 크기(긴 변)
PHOTO_SIZE = 2800

# 화면에 보여 줄 미리보기의 긴 변
PREVIEW_SIZE = 960

# 문서는 항상 앞뒤 두 장을 찍는다
PAGE_COUNT = 2

BLANK_SIZE = (1980, PHOTO_SIZE)
BLANK_COLOR = (235, 235, 230)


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


# 휴대폰으로 찍는 대신 PDF나 사진 파일을 보여 준다.
# 촬영 문제와 그 뒤의 문제를 나눠 확인할 때, 휴대폰을 쓸 수 없을 때 사용한다.
# 파일은 메모리에만 둔다
class FileCamera:

    def __init__(self):

        # 앞면과 뒷면의 (사진, 미리보기)
        self.pages: list[tuple[bytes, bytes]] = []
        self.page = 0

    @property
    def in_use(self) -> bool:
        return bool(self.pages)

    # 파일에 들어 있는 전체 쪽 수를 반환한다
    def load(self, data: bytes) -> int:

        try:
            render = render_pdf if data[:1024].find(b"%PDF-") >= 0 else render_photo
            photos, total = render(data)

        except Exception as e:
            raise UnreadableFileError from e

        if not photos:
            raise UnreadableFileError

        # 한 쪽짜리 문서의 뒷면은 빈 종이로 채운다
        while len(photos) < PAGE_COUNT:
            photos.append(to_jpeg(Image.new("RGB", BLANK_SIZE, BLANK_COLOR)))

        pages = [(photo, make_preview(photo)) for photo in photos]

        # 화면이 계속 미리보기를 부르므로 모두 준비한 뒤 한 번에 바꾼다
        self.page = 0
        self.pages = pages

        return total

    def clear(self):

        self.pages = []
        self.page = 0

    # 화면이 다음에 찍을 쪽을 펼친다
    def turn_to(self, page: int):

        self.page = page if 0 <= page < PAGE_COUNT else 0

    def watch(self) -> bytes:
        return self.pages[self.page][1]

    def take_photo(self) -> bytes:
        return self.pages[self.page][0]


file_camera = FileCamera()
