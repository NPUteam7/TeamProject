"""사진을 검사하고 개인정보를 가린다. 여기를 통과한 사진만 서버로 보낼 수 있다."""

import math
from dataclasses import dataclass

from PIL import Image

from ocr.classify import classify, compact
from ocr.image_input import check_photo
from ocr.masking import MaskingError, leaks, mask_pages, tilt

MAX_TILT = 5    # 이보다 많이 기울면(도) 다시 찍는다. 카메라를 고정하므로 큰 각도는 읽지 않는다. 임시값


def is_sideways(lines) -> bool:
    """긴 글이 대부분 세로로 서 있으면 문서가 옆으로 누운 것이다. 그대로 읽으면 몇 분이 걸려도 끝나지 않는다."""
    boxes = [line.box for line in lines if len(compact(line.text)) >= 4]
    return sum(y2 - y1 > 1.5 * (x2 - x1) for x1, y1, x2, y2 in boxes) * 2 > len(boxes)


@dataclass(frozen=True)
class Prepared:
    """reason이 있으면 다시 찍어야 하며, 이때 images는 비어 있다."""

    reason: str | None = None
    page: int | None = None
    form: dict | None = None
    images: tuple[Image.Image, ...] = ()
    lines: tuple = ()       # 가린 사진의 글자 위치. 다시 읽을 곳을 자를 때만 쓴다


def prepare(photos, read_lines=None) -> Prepared:
    if read_lines is None:
        from ocr.local_ocr import read_lines
    form, pages = None, []
    for number, photo in enumerate(photos, 1):
        # 항상 앞뒤 두 장을 받는다. 한 장짜리 문서의 뒷면은 비어 있으므로 검사하지 않고 버린다.
        if form and number > len(form["pages"]):
            break
        if reason := check_photo(photo):
            return Prepared(reason, number)
        lines = read_lines(photo)
        if is_sideways(lines) or abs(math.degrees(tilt(lines))) > MAX_TILT:
            return Prepared("tilted", number)
        pages.append((photo, lines))
        form = form or classify([lines])
        if form is None:
            return Prepared("unknown_form", 1)
    try:
        images, all_lines, changed, names = mask_pages(pages, form)
    except MaskingError as error:
        return Prepared("name_not_found", error.page, form)
    for number, (image, is_changed) in enumerate(zip(images, changed), 1):
        # 가린 면은 다시 읽어 확인한다. 가릴 것이 없던 면은 처음 읽은 결과로 확인한다.
        if is_changed:
            all_lines[number - 1] = read_lines(image)
        if leaks(all_lines[number - 1], names):
            return Prepared("name_not_found", number, form)
    return Prepared(form=form, images=tuple(images), lines=tuple(all_lines))
