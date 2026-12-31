"""녹음된 질문을 글자로 바꾼다. 노트북에서만 실행하고 소리는 저장하지 않는다."""

import io
from functools import lru_cache

import av
from faster_whisper import WhisperModel, decode_audio

MODEL = "small"     # 컴퓨터 목소리로는 base도 정확도가 같고 약 3배 빨랐다. 실제 목소리로 시험한 뒤 정한다
# 안내문에 나오는 말을 미리 알려 주면 "위암 검진"을 "위험 검지"로 잘못 듣지 않는다.
# 단어만 늘어놓는 것보다 실제 질문처럼 적어 주는 쪽이 더 잘 듣는다(녹음 14개 중 9개 → 12개).
HINT = ("어르신이 안내문을 보고 질문합니다. 기초연금은 얼마 받아요? 신청할 때 뭐 가져가야 해요? "
        "운전면허 적성검사는 어디서 해요? 수수료는 얼마예요? 과태료 내요? 건강검진은 언제까지예요? "
        "위암, 간암, 대장암, 유방암, 자궁경부암 검사는 돈 내요?")


@lru_cache
def load() -> WhisperModel:
    """서버를 켤 때 한 번 부르면 첫 질문이 느려지지 않는다. 처음에는 모델을 내려받는다."""
    return WhisperModel(MODEL, device="cpu", compute_type="int8")


def transcribe(audio: bytes) -> str:
    """브라우저가 녹음한 파일(webm 등)을 받아 질문 글을 돌려준다. 말소리가 없으면 빈 글이다."""
    try:
        sound = decode_audio(io.BytesIO(audio))
    except av.FFmpegError:
        raise ValueError("음성 파일이 아니거나 열 수 없는 형식입니다") from None
    parts, _ = load().transcribe(sound, language="ko", vad_filter=True, initial_prompt=HINT)
    return " ".join(part.text.strip() for part in parts).strip()
