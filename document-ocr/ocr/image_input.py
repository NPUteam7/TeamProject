"""사진 파일을 읽고, 인식해도 될 상태인지 검사한다.

기준값은 프로그램으로 만든 사진으로 정한 임시값이다. 실제로 찍은 사진으로 다시 맞춰야 한다.
"""

import base64
import binascii
import io
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

MAX_PAGES = 2
WORK_SIZE = 1600        # 검사할 때 맞추는 긴 변의 길이
MIN_SHORT_SIDE = 700    # 이보다 작으면 작은 글씨를 읽기 어렵다
MIN_PAPER_LEVEL = 110   # 종이 밝기 (0~255)
MIN_SHARPNESS = 0.010
CELL = 16
EDGE_WINDOW = 61        # 가장자리에서 주변 종이 밝기를 구하는 범위 (홀수)


def load_photo(photo: str | Path | bytes | Image.Image) -> Image.Image:
    """파일 경로, 사진 데이터, 화면(D)이 보내는 data URL, 이미 연 사진을 받는다.

    한글 경로에서도 열리도록 파일을 먼저 읽는다. 촬영 정보(EXIF)는 남기지 않는다.
    """
    if isinstance(photo, Image.Image):
        return photo.convert("RGB")
    try:
        if isinstance(photo, str) and photo.startswith("data:"):
            photo = base64.b64decode(photo.partition(",")[2], validate=True)
        image = Image.open(io.BytesIO(photo if isinstance(photo, bytes) else Path(photo).read_bytes()))
        return ImageOps.exif_transpose(image).convert("RGB")
    except (UnidentifiedImageError, binascii.Error):
        raise ValueError("사진 파일이 아니거나 열 수 없는 형식입니다") from None


def load_photos(paths) -> list[Image.Image]:
    paths = list(paths)
    if not 1 <= len(paths) <= MAX_PAGES:
        raise ValueError(f"사진은 1~{MAX_PAGES}장이어야 합니다")
    return [load_photo(path) for path in paths]


def _gray(image):
    small = image.convert("L")
    small.thumbnail((WORK_SIZE, WORK_SIZE))
    return np.asarray(small, dtype=np.float32)


def _cells(gray):
    height, width = (n // CELL * CELL for n in gray.shape)
    blocks = gray[:height, :width].reshape(height // CELL, CELL, width // CELL, CELL)
    return blocks.swapaxes(1, 2).reshape(height // CELL, width // CELL, -1)


def sharpness(gray, paper):
    """글자가 있는 칸의 경계가 얼마나 뚜렷한지 잰다."""
    edge = np.abs(4 * gray[1:-1, 1:-1] - gray[:-2, 1:-1] - gray[2:, 1:-1]
                  - gray[1:-1, :-2] - gray[1:-1, 2:]) / paper
    return float(np.percentile(np.square(_cells(edge)).mean(axis=2), 90))


def has_glare(gray):
    """주변 종이보다 갑자기 하얗게 날아간 덩어리를 찾는다."""
    level = np.percentile(_cells(gray), 90, axis=2)
    white = level >= 252
    if not 0.01 <= white.mean() <= 0.5:
        return False
    near = white.copy()
    for _ in range(4):
        grown = near.copy()
        grown[1:] |= near[:-1]
        grown[:-1] |= near[1:]
        grown[:, 1:] |= near[:, :-1]
        grown[:, :-1] |= near[:, 1:]
        near = grown
    ring = level[near & ~white]
    ring = ring[ring > 130]     # 종이 밖의 책상은 뺀다
    return bool(ring.size) and float(np.median(ring)) < 225


def is_cropped(gray, paper):
    """사진 가장자리에서 글자나 선이 끊기는지 본다."""
    for edge in (gray[2], gray[-3], gray[:, 2], gray[:, -3]):
        # 그늘진 가장자리를 글자로 잘못 보지 않게, 바로 옆 종이의 밝기와 비교한다.
        near = np.lib.stride_tricks.sliding_window_view(np.pad(edge, EDGE_WINDOW // 2, mode="edge"), EDGE_WINDOW)
        level = np.percentile(near, 80, axis=1)
        on_paper = level > paper * 0.4
        ink = on_paper & (edge < level * 0.75)
        changes = int(np.count_nonzero(ink[1:] != ink[:-1]))
        if on_paper.mean() > 0.3 and changes >= 8:
            return True
    return False


def check_photo(image: Image.Image) -> str | None:
    """문제가 있으면 retake_reason, 없으면 None을 돌려준다."""
    gray = _gray(image)
    paper = float(np.percentile(gray, 85))
    if paper < MIN_PAPER_LEVEL:
        return "dark"
    if min(image.size) < MIN_SHORT_SIDE or sharpness(gray, paper) < MIN_SHARPNESS:
        return "blurry"
    if has_glare(gray):
        return "glare"
    if is_cropped(gray, paper):
        return "cropped"
    return None
