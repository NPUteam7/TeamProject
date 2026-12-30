
from fastapi import APIRouter, HTTPException, Request
from fastapi.concurrency import run_in_threadpool

from app.schemas.document import Document
from app.schemas.session import SessionResponse
from app.services import session as session_service
from app.schemas.session import (
    LicenseRequest,
    LicenseSummaryResponse
)
from app.schemas.chat import (
    ChatRequest,
    ChatResponse,
    QuestionResponse
)
from app.services.chat import answer_question
from app.services.question import answer_recording
from app.schemas.photos import PhotosRequest, PhotosResponse
from app.services.photos import process_photos
from app.services.file_camera import file_camera


router = APIRouter(
    prefix="/session",
    tags=["Session"]
)


# 세션 생성
@router.post("", response_model=SessionResponse)
def create_session():

    session = session_service.create_session()

    return session_service.build_session_response(
        session
    )


# 세션 상태 조회
@router.get(
    "/{session_id}",
    response_model=SessionResponse
)
def get_session(session_id: str):

    try:
        session = session_service.get_session(
            session_id
        )

        return session_service.build_session_response(
            session
        )

    except KeyError:
        raise HTTPException(
            status_code=404,
            detail="세션을 찾을 수 없습니다."
        )


# 촬영 문서 저장
@router.post(
    "/{session_id}/document",
    response_model=SessionResponse
)
def save_document(
    session_id: str,
    document: Document
):

    try:
        session = session_service.save_document(
            session_id,
            document
        )

        return session_service.build_session_response(
            session
        )

    except KeyError:
        raise HTTPException(
            status_code=404,
            detail="세션을 찾을 수 없습니다."
        )

    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )


# 촬영한 사진 인식 및 요약
@router.post(
    "/{session_id}/photos",
    response_model=PhotosResponse
)
def send_photos(
    session_id: str,
    request: PhotosRequest
):

    try:
        response = process_photos(
            session_id,
            request.photos
        )

        # 파일을 쓰는 중이면 다음에 찍을 쪽을 펼친다
        file_camera.turn_to({
            "add": len(request.photos),
            "retake": response.photo_index or 0,
            "complete": 0
        }[response.status])

        return response

    except KeyError:
        raise HTTPException(
            status_code=404,
            detail="세션을 찾을 수 없습니다."
        )

    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="사진을 열 수 없습니다. 다시 찍어 주세요."
        )

    except Exception as e:
        print(f"Photos error: {type(e).__name__}")

        raise HTTPException(
            status_code=502,
            detail="문서를 읽지 못했습니다. 다시 시도해 주세요."
        )


# 세션 초기화
@router.post(
    "/{session_id}/reset",
    response_model=SessionResponse
)
def reset_session(session_id: str):

    try:
        session = session_service.reset_session(
            session_id
        )

        return session_service.build_session_response(
            session
        )

    except KeyError:
        raise HTTPException(
            status_code=404,
            detail="세션을 찾을 수 없습니다."
        )


# 세션 삭제
@router.delete("/{session_id}")
def delete_session(session_id: str):

    try:
        session_service.delete_session(session_id)
        file_camera.turn_to(0)

        return {
            "status": "success",
            "session_id": session_id,
            "message": "세션이 삭제되었습니다."
        }

    except KeyError:
        raise HTTPException(
            status_code=404,
            detail="세션을 찾을 수 없습니다."
        )


# 면허 종류 선택 및 자동 요약
@router.post(
    "/{session_id}/license",
    response_model=LicenseSummaryResponse
)
def select_license(
    session_id: str,
    request: LicenseRequest
):

    try:
        session = session_service.get_session(
            session_id
        )

    except KeyError:
        raise HTTPException(
            status_code=404,
            detail="세션을 찾을 수 없습니다."
        )

    if session.document is None:
        raise HTTPException(
            status_code=400,
            detail="먼저 문서를 촬영해 주세요."
        )
    if session.document.doc_category != "license":
        raise HTTPException(
            status_code=400,
            detail="운전면허 문서에서만 면허 종류를 선택할 수 있습니다."
    )     
        

    try:
        return session_service.set_license_and_summarize(
            session_id,
            request.license_type
        )

    except Exception as e:
        print(f"Summary error: {type(e).__name__}")

        raise HTTPException(
            status_code=502,
            detail="문서 요약에 실패했습니다. 다시 시도해 주세요."
        )


# 저장된 요약 결과 조회
@router.get(
    "/{session_id}/summary",
    response_model=LicenseSummaryResponse
)
def get_summary(session_id: str):

    try:
        session = session_service.get_session(
            session_id
        )

        return session_service.build_license_summary_response(
            session
        )

    except KeyError:
        raise HTTPException(
            status_code=404,
            detail="세션을 찾을 수 없습니다."
        )

    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="아직 생성된 요약이 없습니다."
        )

# 음성 질문. 녹음 파일을 본문에 그대로 담아 보낸다
@router.post(
    "/{session_id}/question",
    response_model=QuestionResponse
)
async def ask_by_voice(
    session_id: str,
    request: Request
):

    audio = await request.body()

    try:
        return await run_in_threadpool(
            answer_recording,
            session_id,
            audio
        )

    except KeyError:
        raise HTTPException(
            status_code=404,
            detail="세션을 찾을 수 없습니다."
        )

    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )

    except Exception as e:
        print(f"Question error: {type(e).__name__}")

        raise HTTPException(
            status_code=502,
            detail="답변 생성에 실패했습니다. 다시 시도해 주세요."
        )


# 글자 질문. 음성 없이 답변만 시험할 때 사용한다
@router.post(
    "/{session_id}/chat",
    response_model=ChatResponse
)
def chat(
    session_id: str,
    request: ChatRequest
):

    try:
        return answer_question(
            session_id=session_id,
            question=request.question
        )

    except KeyError:
        raise HTTPException(
            status_code=404,
            detail="세션을 찾을 수 없습니다."
        )

    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )

    except Exception as e:
        print(f"Chat error: {type(e).__name__}")

        raise HTTPException(
            status_code=502,
            detail="답변 생성에 실패했습니다. 다시 시도해 주세요."
        )


@router.post(
    "/{session_id}/summary",
    response_model=LicenseSummaryResponse
)
def create_session_summary(session_id: str):

    try:
        session = session_service.get_session(
            session_id
        )

    except KeyError:
        raise HTTPException(
            status_code=404,
            detail="세션을 찾을 수 없습니다."
        )

    if session.document is None:
        raise HTTPException(
            status_code=400,
            detail="먼저 문서를 촬영해 주세요."
        )

    if (
        session.document.doc_category == "license"
        and session.license_type is None
    ):
        raise HTTPException(
            status_code=400,
            detail="먼저 면허 종류를 선택해 주세요."
        )

    try:
        return session_service.generate_session_summary(
            session_id
        )

    except Exception as e:
        print(f"Summary error: {type(e).__name__}")

        raise HTTPException(
            status_code=502,
            detail="문서 요약에 실패했습니다. 다시 시도해 주세요."
        )
