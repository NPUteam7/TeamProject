
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from app.services.npu import generate_answer
from app.routers.document import router as document_router
from app.routers.summary import router as summary_router
from app.routers.rag import router as rag_router
from app.routers.session import router as session_router
from app.routers import official_document
from app.routers.camera import router as camera_router
from app.services.question import stt
from app.services.rag import load_index


# 첫 질문이 느려지지 않게 서버를 켤 때 미리 준비한다
@asynccontextmanager
async def lifespan(_: FastAPI):

    try:
        load_index()

    except Exception as e:
        print(
            "공식 자료를 불러오지 못했습니다. "
            f"b_official/data를 확인하세요. ({type(e).__name__})"
        )

    stt.load()

    yield


app = FastAPI(
    lifespan=lifespan,
    title="다정이, 말벗 API",
    description="어르신을 위한 NPU 기반 RAG 문서 안내 서비스",
    version="0.1.0"
)

app.include_router(document_router)
app.include_router(summary_router)
app.include_router(rag_router)
app.include_router(session_router)
app.include_router(official_document.router)
app.include_router(camera_router)

class TestRequest(BaseModel):
    question: str


@app.get("/")
def root():
    return {
        "message": "다정이, 말벗 백엔드 서버입니다."
    }


@app.get("/health")
def health_check():
    return {
        "status": "ok"
    }


@app.post("/test/npu")
def test_npu(request: TestRequest):
    try:
        
        messages = [
    {
        "role": "system",
        "content": (
            "당신은 어르신을 위한 AI 문서 안내 도우미 다정이입니다. "
            "다음 규칙을 지켜 답변하세요.\n"
            "1. 쉽고 친절한 한국어 존댓말을 사용하세요.\n"
            "2. 핵심 결론부터 설명하세요.\n"
            "3. 일반적인 답변은 2~3문장으로 작성하세요.\n"
            "4. 어려운 행정 용어는 쉬운 말로 풀어 설명하세요.\n"
            "5. 불필요한 예시, 인사말, 반복 설명은 생략하세요.\n"
            "6. 마크다운, 특수기호, 이모지를 사용하지 마세요.\n"
            "7. 확실하지 않은 정보는 추측하지 마세요.\n"
            "8. 중요한 날짜, 금액, 조건은 생략하거나 변경하지 마세요."
        )
    },
    {
        "role": "user",
        "content": request.question
    }
]


        answer = generate_answer(messages)

        return {
            "status": "success",
            "question": request.question,
            "answer": answer
        }

    except Exception as e:
        print(f"NPU error: {type(e).__name__}")
        print(f"Error detail: {e}")

        raise HTTPException(
            status_code=502,
            detail="NPU 모델 호출에 실패했습니다."
        )