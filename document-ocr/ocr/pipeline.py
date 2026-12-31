"""안내문 사진을 받아 판단 결과와 문서 JSON을 돌려준다."""

from ocr import vlm_client
from ocr.decision import decide, retake
from ocr.image_input import load_photos
from ocr.prepare import prepare
from ocr.reader import read_pages
from ocr.schema import MAX_RETAKES, RecognitionResult


def recognize(photos, retake_count: int = 0, *, ask=None, read_lines=None) -> RecognitionResult:
    """photos: 사진 1~2장. 파일 경로, 사진 데이터(bytes), data URL, PIL 사진을 받는다. retake_count: 지금까지 다시 찍은 횟수.

    서버를 쓸 수 없으면 vlm_client.ServerError를 낸다. 추측한 결과를 만들지 않는다.
    """
    if not 0 <= retake_count <= MAX_RETAKES:
        raise ValueError(f"retake_count는 0~{MAX_RETAKES}이어야 합니다")
    if ask is None:
        vlm_client.settings()   # 설정이 없으면 사진을 처리하기 전에 알린다
    ready = prepare(load_photos(photos), read_lines)
    if ready.reason:
        return retake(ready.reason, ready.page, retake_count)
    pages, year = read_pages(ready.form, ready.images, ready.lines, ask)
    return decide(ready.form, pages, year, retake_count)
