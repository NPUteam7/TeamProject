import sys
import time

from pathlib import Path

from app.schemas.document import Document
from app.schemas.photos import PhotosResponse
from app.services import session as session_service
from app.services.current_info import find_current_info

# A의 문서 인식 코드를 불러온다
sys.path.append(
    str(Path(__file__).resolve().parents[3] / "document-ocr")
)

from ocr.pipeline import recognize  # noqa: E402
from ocr.schema import MAX_RETAKES  # noqa: E402


ADD_MESSAGE = "뒷면도 찍어 주세요. 비어 있어도 괜찮아요."

HELP_MESSAGE = " 계속 안 되면 직원에게 도움을 요청해 주세요."

RETAKE_MESSAGES = {
    "blurry": "사진이 흐려요. 문서를 움직이지 말고 다시 찍어 주세요.",
    "dark": "사진이 어두워요. 밝은 곳에서 다시 찍어 주세요.",
    "glare": "빛이 반사됐어요. 위치를 조금 옮겨 다시 찍어 주세요.",
    "cropped": "글자가 잘렸어요. 문서가 모두 보이게 다시 찍어 주세요.",
    "tilted": "문서가 기울었어요. 반듯하게 놓고 다시 찍어 주세요.",
    "name_not_found": (
        "문서를 잘 읽지 못했어요. "
        "문서 전체가 보이게 다시 찍어 주세요."
    ),
    "unknown_form": (
        "어떤 안내문인지 알 수 없어요. "
        "제목이 있는 앞면부터 다시 찍어 주세요."
    ),
    "required_missing": (
        "중요한 내용을 읽지 못했어요. 다시 한 번 찍어 주세요."
    )
}


class SummaryFailedError(Exception):
    pass


# 사진을 받아 추가 촬영, 재촬영, 요약 중 하나를 반환
def process_photos(
    session_id: str,
    photos: list[str]
) -> PhotosResponse:

    # 1. 첫 사진이면 새 문서로 시작하고 뒷면을 요청
    if len(photos) == 1:

        session_service.reset_session(session_id)

        return PhotosResponse(
            status="add",
            display_text=ADD_MESSAGE,
            speech_text=ADD_MESSAGE
        )

    # 2. A의 문서 인식
    session = session_service.get_session(session_id)

    started = time.perf_counter()
    result = recognize(photos, session.retake_count)
    recognized = time.perf_counter()

    # 3. 다시 찍어야 하는 경우
    if result.status == "retake":

        # 문서 내용 없이 이유만 남긴다
        print(
            f"{time.strftime('%H:%M:%S')} "
            f"Retake: {result.retake_reason}, photo {result.retake_page}, "
            f"{recognized - started:.0f}s"
        )

        session.retake_count = min(
            session.retake_count + 1,
            MAX_RETAKES
        )

        message = RETAKE_MESSAGES[result.retake_reason]

        if not result.can_retry:
            message += HELP_MESSAGE

        return PhotosResponse(
            status="retake",
            photo_index=result.retake_page - 1,
            display_text=message,
            speech_text=message
        )

    # 4. 문서 저장 및 요약
    session_service.save_document(
        session_id,
        Document.model_validate(result.document.model_dump())
    )

    if result.document.doc_category == "license":

        # 면허 종류는 묻지 않기로 했으므로 종류별로 나눠 안내
        summary = session_service.set_license_and_summarize(
            session_id,
            "모름"
        )

    else:

        summary = session_service.generate_session_summary(
            session_id
        )

    summarized = time.perf_counter()

    if summary.status == "success":

        display_text = summary.display_text
        speech_text = summary.speech_text

        # 5. 지난 연도 안내문이면 지금 금액도 함께 안내
        current_info = find_current_info(session_id)

        if current_info:
            display_text += f"\n\n{current_info[0]}"
            speech_text += f" {current_info[1]}"

        # 느릴 때 까닭을 찾을 수 있게 단계별 시간만 남긴다
        print(
            f"{time.strftime('%H:%M:%S')} "
            f"Photos: {result.document.doc_category}, "
            f"read {recognized - started:.0f}s, "
            f"summary {summarized - recognized:.0f}s, "
            f"current {time.perf_counter() - summarized:.0f}s"
        )

        return PhotosResponse(
            status="complete",
            display_text=display_text,
            speech_text=speech_text
        )

    raise SummaryFailedError(summary.status)
