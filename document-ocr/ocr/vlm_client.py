"""NPU 서버의 이미지 모델을 부른다. 개인정보를 가린 사진만 넘겨야 한다."""

import base64
import io
import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image

READER = "furiosa-ai/Qwen3-VL-32B-Instruct"
CHECKER = "furiosa-ai/EXAONE-4.5-33B-FP8"
TIMEOUT = 120
MAX_TOKENS = 8192


class ServerError(Exception):
    """서버에서 쓸 수 있는 답을 받지 못했다. 문서 내용과 키는 메시지에 넣지 않는다."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None     # 키가 다른 주소로 전달되지 않게 한다


def settings():
    values = {}
    path = Path(__file__).parents[1] / ".env"
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            name, separator, value = line.partition("=")
            if separator and not name.lstrip().startswith("#"):
                values[name.strip()] = value.strip().strip("\"'")
    url = os.environ.get("NPU_BASE_URL") or values.get("NPU_BASE_URL", "")
    key = os.environ.get("NPU_API_KEY") or values.get("NPU_API_KEY", "")
    if not url.startswith("https://") or not key:
        raise ServerError(".env에 NPU_BASE_URL과 NPU_API_KEY를 넣어야 합니다")
    return url.rstrip("/"), key


def _image_url(image: Image.Image) -> str:
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=90)
    return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode()


def parse_json(text: str) -> dict:
    """설명이나 코드 표시가 섞여 있어도 JSON 부분만 꺼낸다."""
    text = re.sub(r"(?s)^.*</think>|<thought>.*?</thought>", "", text)
    start, end = text.find("{"), text.rfind("}")
    try:
        value = json.loads(text[start:end + 1])
    except ValueError:
        raise ServerError("모델의 답이 JSON 형식이 아닙니다") from None
    if not isinstance(value, dict):
        raise ServerError("모델의 답이 JSON 형식이 아닙니다")
    return value


def ask(model: str, image: Image.Image, prompt: str) -> dict:
    url, key = settings()
    body = {
        "model": model, "temperature": 0, "max_tokens": MAX_TOKENS,
        "messages": [{"role": "user", "content": [
            {"type": "image_url", "image_url": {"url": _image_url(image)}},
            {"type": "text", "text": prompt}]}],
    }
    if model == CHECKER:
        body["chat_template_kwargs"] = {"enable_thinking": False}
    request = urllib.request.Request(
        url + "/chat/completions", json.dumps(body).encode(),
        {"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    try:
        with urllib.request.build_opener(_NoRedirect).open(request, timeout=TIMEOUT) as response:
            choice = json.load(response)["choices"][0]
    except urllib.error.HTTPError as error:
        raise ServerError(f"서버 오류 {error.code}") from None
    except (OSError, ValueError, KeyError, IndexError, TypeError) as error:
        raise ServerError(f"서버에 연결하지 못했습니다 ({type(error).__name__})") from None
    if choice.get("finish_reason") == "length":
        raise ServerError("답이 너무 길어 중간에 끊겼습니다")
    return parse_json(choice.get("message", {}).get("content") or "")
