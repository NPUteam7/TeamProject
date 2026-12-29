
from uuid import uuid4
from datetime import datetime, timezone

from app.schemas.document import Document
from app.schemas.session import (
    SessionData,
    SessionResponse
)
from app.services.summary import summarize_document
from app.schemas.session import LicenseSummaryResponse


# 서버 메모리에 세션 임시 저장
sessions: dict[str, SessionData] = {}


def current_time():
    return datetime.now(timezone.utc)


# 새로운 세션 생성
def create_session() -> SessionData:

    now = current_time()

    session = SessionData(
        session_id=str(uuid4()),
        created_at=now,
        updated_at=now
    )

    sessions[session.session_id] = session

    return session


# 기존 세션 조회
def get_session(session_id: str) -> SessionData:

    if session_id not in sessions:
        raise KeyError("세션을 찾을 수 없습니다.")

    return sessions[session_id]


# 기존 문서 및 대화 초기화
def reset_session(session_id: str) -> SessionData:

    session = get_session(session_id)

    session.document = None
    session.license_type = None
    session.summary = None
    session.retake_count = 0
    session.history.clear()

    session.updated_at = current_time()

    return session


# 촬영 문서 저장
def save_document(
    session_id: str,
    document: Document
) -> SessionData:

    if document.source_type != "captured":
        raise ValueError("촬영 문서만 저장할 수 있습니다.")

    # 이전 문서 및 대화 초기화
    session = reset_session(session_id)

    session.document = document
    session.updated_at = current_time()

    return session


# 세션 전체 삭제
def delete_session(session_id: str):

    session = reset_session(session_id)

    del sessions[session.session_id]


# 외부에 반환할 세션 상태 생성

def build_session_response(
    session: SessionData
) -> SessionResponse:

    doc_category = (
        session.document.doc_category
        if session.document
        else None
    )

    return SessionResponse(
        status="success",
        session_id=session.session_id,
        created_at=session.created_at,
        updated_at=session.updated_at,

        has_document=session.document is not None,

        doc_id=(
            session.document.doc_id
            if session.document
            else None
        ),

        doc_category=doc_category,

        requires_license_selection=(
            doc_category == "license"
            and session.license_type is None
        ),

        license_type=session.license_type,

        has_summary=session.summary is not None,

        history_count=len(session.history)
    )


def filter_document(
    document: Document,
    license_type: str
) -> Document:

    filtered_items = []

    for item in document.items:

        targets = item.applies_to

        # 면허 종류를 모르면 모든 항목 유지
        if license_type == "모름":
            filtered_items.append(item)

        # 모든 면허에 적용되는 항목
        elif "전체" in targets:
            filtered_items.append(item)

        # 선택한 면허 종류에 적용되는 항목
        elif license_type in targets:
            filtered_items.append(item)

        # 면허 종류 외의 조건이 있는 항목
        elif not any(
            target in ["1종", "2종"]
            for target in targets
        ):
            filtered_items.append(item)

    return document.model_copy(
        update={"items": filtered_items}
    )


def set_license_and_summarize(
    session_id: str,
    license_type: str
) -> LicenseSummaryResponse:

    session = get_session(session_id)

    if session.document is None:
        raise ValueError("저장된 문서가 없습니다.")

    if session.document.doc_category != "license":
        raise ValueError(
            "운전면허 문서에서만 면허 종류를 선택할 수 있습니다."
        )

    session.license_type = license_type
    session.summary = None
    session.history.clear()
    session.updated_at = current_time()

    filtered_document = filter_document(
        session.document,
        license_type
    )

    result = summarize_document(
        filtered_document,
        license_type=license_type
    )

    session.summary = result
    session.updated_at = current_time()

    return build_license_summary_response(session)



def build_license_summary_response(
    session: SessionData
) -> LicenseSummaryResponse:

    # 1. 문서 및 요약 존재 여부 확인
    if session.document is None:
        raise ValueError("저장된 문서가 없습니다.")

    if session.summary is None:
        raise ValueError("생성된 요약이 없습니다.")

    result = session.summary

    # 2. 화면 및 음성 출력 데이터 분리
    warnings = list(result.warnings)

    display_text = result.display_text
    speech_text = result.speech_text

    # 3. 면허 종류를 모르는 경우 추가 안내
    if (
        session.document.doc_category == "license"
        and session.license_type == "모름"
    ):

        license_warning = (
            "면허 종류에 따라 안내 내용이 다를 수 있습니다."
        )

        warnings.append(license_warning)

        display_text += f"\n{license_warning}"
        speech_text += f" {license_warning}"

    # 4. 최종 세션 요약 응답 반환
    return LicenseSummaryResponse(
        status=result.status,
        session_id=session.session_id,
        doc_category=session.document.doc_category,
        license_type=session.license_type,

        # 화면 출력용
        display_title=result.display_title,
        display_items=result.display_items,
        display_text=display_text,

        # 음성 안내용
        speech_text=speech_text,

        # 근거 및 경고 정보
        source_ids=result.source_ids,
        unclear_ids=result.unclear_ids,
        warnings=warnings
    )

def generate_session_summary(
    session_id: str
) -> LicenseSummaryResponse:

    session = get_session(session_id)

    if session.document is None:
        raise ValueError("먼저 문서를 촬영해 주세요.")

    if session.document.doc_category == "license":

        if session.license_type is None:
            raise ValueError(
                "먼저 면허 종류를 선택해 주세요."
            )

        document = filter_document(
            session.document,
            session.license_type
        )

    else:

        document = session.document

    session.summary = None
    session.history.clear()
    session.updated_at = current_time()

    result = summarize_document(
        document,
        license_type=session.license_type
    )

    session.summary = result
    session.updated_at = current_time()

    return build_license_summary_response(session)
