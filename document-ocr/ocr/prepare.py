"""사진을 검사하고 개인정보를 가린다. 여기를 통과한 사진만 서버로 보낼 수 있다."""

from dataclasses import dataclass

from PIL import Image

from ocr.classify import classify
from ocr.image_input import check_photo
from ocr.masking import MaskingError, leaks, mask_pages


@dataclass(frozen=True)
class Prepared:
    """reason이 있으면 다시 찍어야 하며, 이때 images는 비어 있다."""

    reason: str | None = None
    page: int | None = None
    form: dict | None = None
    images: tuple[Image.Image, ...] = ()


def prepare(photos, read_lines=None) -> Prepared:
    if read_lines is None:
        from ocr.local_ocr import read_lines
    for number, photo in enumerate(photos, 1):
        if reason := check_photo(photo):
            return Prepared(reason, number)
    pages = [(photo, read_lines(photo)) for photo in photos]
    form = classify([lines for _, lines in pages])
    if form is None:
        return Prepared("unknown_form", 1)
    try:
        images, changed, names = mask_pages(pages, form)
    except MaskingError as error:
        return Prepared("name_not_found", error.page, form)
    for number, (image, is_changed, (_, lines)) in enumerate(zip(images, changed, pages), 1):
        # 가린 면은 다시 읽어 확인한다. 가릴 것이 없던 면은 처음 읽은 결과로 확인한다.
        if leaks(read_lines(image) if is_changed else lines, names):
            return Prepared("name_not_found", number, form)
    return Prepared(form=form, images=tuple(images))
