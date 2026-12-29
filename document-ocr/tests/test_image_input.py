from pathlib import Path

import pytest
from PIL import Image, ImageDraw, ImageFilter

from ocr.image_input import check_photo, load_photo, load_photos

SAMPLES = Path(__file__).parents[1] / "samples/license"


@pytest.mark.parametrize("page", [1, 2])
@pytest.mark.parametrize("name,reason", [
    ("normal", None), ("tilt", None), ("blur", "blurry"), ("dark", "dark"), ("crop", "cropped"),
])
def test_sample_photos(name, reason, page):
    assert check_photo(load_photo(SAMPLES / f"{name}{page}.jpg")) == reason


def test_scan_without_background_is_ok():
    assert check_photo(load_photo(SAMPLES / "page1.png")) is None


def test_glare():
    photo = load_photo(SAMPLES / "normal1.jpg")
    width, height = photo.size
    mask = Image.new("L", photo.size)
    ImageDraw.Draw(mask).ellipse((width * .3, height * .3, width * .6, height * .5), fill=255)
    dim = photo.point(lambda v: int(v * 0.8))
    white = Image.new("RGB", photo.size, "white")
    assert check_photo(dim) is None
    assert check_photo(Image.composite(white, dim, mask.filter(ImageFilter.GaussianBlur(25)))) == "glare"


def test_small_photo_is_unreadable():
    assert check_photo(load_photo(SAMPLES / "normal1.jpg").resize((500, 720))) == "blurry"


def test_korean_path_and_rotation(tmp_path):
    path = tmp_path / "안내문 사진" / "앞면.jpg"
    path.parent.mkdir()
    exif = Image.Exif()
    exif[274] = 6
    Image.new("RGB", (40, 20), "white").save(path, exif=exif)
    photo = load_photo(path)
    assert photo.size == (20, 40)
    assert not photo.getexif()


def test_bad_inputs(tmp_path):
    bad = tmp_path / "bad.jpg"
    bad.write_text("사진이 아님", encoding="utf-8")
    with pytest.raises(ValueError):
        load_photo(bad)
    photo = SAMPLES / "normal1.jpg"
    with pytest.raises(ValueError):
        load_photos([])
    with pytest.raises(ValueError):
        load_photos([photo] * 3)
