"""음성 파일을 여는 부분과 결과를 합치는 부분만 시험한다. 실제 모델은 부르지 않는다."""

import io
from types import SimpleNamespace

import av
import numpy as np
import pytest

import stt


def browser_recording(seconds=1):
    """D의 화면(크롬)이 보내는 것과 같은 webm/opus 소리를 만든다."""
    tone = (np.sin(np.arange(48000 * seconds) / 20) * 8000).astype(np.int16)
    out = io.BytesIO()
    with av.open(out, "w", format="webm") as file:
        stream = file.add_stream("libopus", rate=48000, layout="mono")
        frame = av.AudioFrame.from_ndarray(tone[None], format="s16", layout="mono")
        frame.sample_rate = 48000
        file.mux(stream.encode(frame))
        file.mux(stream.encode(None))
    return out.getvalue()


@pytest.fixture
def heard(monkeypatch):
    """가짜 모델. 받은 소리를 기록하고 정해 둔 글을 돌려준다."""
    log = SimpleNamespace(sound=None, texts=[])

    def transcribe(sound, **_):
        log.sound = sound
        return (SimpleNamespace(text=t) for t in log.texts), None

    monkeypatch.setattr(stt, "load", lambda: SimpleNamespace(transcribe=transcribe))
    return log


def test_browser_recording_is_read(heard):
    heard.texts = [" 준비물이", " 뭐예요? "]
    assert stt.transcribe(browser_recording()) == "준비물이 뭐예요?"
    assert abs(len(heard.sound) - 16000) < 1600, "모델에 맞게 1초를 16,000칸으로 바꾼다"


def test_silence_returns_empty_text(heard):
    assert stt.transcribe(browser_recording()) == ""


@pytest.mark.parametrize("data", [b"", b"not audio"])
def test_broken_file_is_refused(heard, data):
    with pytest.raises(ValueError, match="음성 파일"):
        stt.transcribe(data)
