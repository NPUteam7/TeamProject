import sys

from pathlib import Path

from app.schemas.chat import QuestionResponse
from app.services.chat import answer_question
from app.services.session import get_session

# A의 STT 코드를 불러온다
sys.path.append(
    str(Path(__file__).resolve().parents[3] / "document-ocr")
)

import stt  # noqa: E402


NO_SPEECH_MESSAGE = (
    "말씀을 듣지 못했어요. "
    "질문하기 버튼을 누르고 다시 말씀해 주세요."
)


# 녹음된 질문을 글자로 바꿔 답변까지 만든다. 녹음은 저장하지 않는다
def answer_recording(
    session_id: str,
    audio: bytes
) -> QuestionResponse:

    # 세션이 없으면 음성을 처리하기 전에 알린다
    get_session(session_id)

    question = stt.transcribe(audio)

    if not question:

        return QuestionResponse(
            status="no_speech",
            question="",
            display_text=NO_SPEECH_MESSAGE,
            speech_text=NO_SPEECH_MESSAGE
        )

    reply = answer_question(session_id, question)

    return QuestionResponse(
        status=reply.status,
        question=reply.question,
        display_text=reply.display_text,
        speech_text=reply.speech_text,
        sources=reply.sources
    )
