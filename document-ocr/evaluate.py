"""시연용 견본을 실제 서버로 읽고 정답과 비교한다.

실행: .venv\\Scripts\\python evaluate.py [license|pension|health_checkup] [normal|tilt]
"""

import json
import sys
import time
from difflib import SequenceMatcher
from pathlib import Path

from ocr.checks import critical, normalize
from ocr.pipeline import recognize
from ocr.vlm_client import ServerError

ROOT = Path(__file__).parent


def score(document: dict, answer: dict) -> dict:
    """0건이어야 하는 오류와 참고용 숫자를 센다. 오류에는 항목 번호만 적는다."""
    left = list(answer["items"])
    wrong, wrong_target, typo, right = [], [], [], 0
    unclear = {i["section"] for i in document["items"] if i["status"] == "unclear"}
    for item in document["items"]:
        if item["status"] != "ok":
            continue
        same = [a for a in left if a["section"] == item["section"]]
        best = max(same, default=None, key=lambda a: (
            SequenceMatcher(None, normalize(a["text"]), normalize(item["text"]), autojunk=False).ratio(),
            set(a["applies_to"]) == set(item["applies_to"])))
        if best is None or SequenceMatcher(
                None, normalize(best["text"]), normalize(item["text"]), autojunk=False).ratio() < 0.6:
            wrong.append(item["id"])
            continue
        left.remove(best)
        if critical(best["text"]) != critical(item["text"]) or (
                item["type"] == "table" and normalize(best["text"]) != normalize(item["text"])):
            wrong.append(item["id"])
        elif set(best["applies_to"]) != set(item["applies_to"]):
            wrong_target.append(item["id"])
        elif normalize(best["text"]) != normalize(item["text"]):
            typo.append(item["id"])
        else:
            right += 1
    return {
        "틀린 값을 ok로 내보냄": wrong,
        "대상이 틀렸는데 ok": wrong_target,
        "빠졌는데 알리지 않음": [a["id"] for a in left if a["section"] not in unclear],
        "글자만 조금 다름": typo,
        "정답과 같음": f"{right}/{len(answer['items'])}",
        "unclear": sum(i["status"] == "unclear" for i in document["items"]),
    }


def main():
    category = sys.argv[1] if len(sys.argv) > 1 else "license"
    kind = sys.argv[2] if len(sys.argv) > 2 else "normal"
    photos = sorted((ROOT / "samples" / category).glob(f"{kind}[12].jpg"))
    answer = json.loads((ROOT / f"samples/answers/{category}.json").read_text(encoding="utf-8"))
    started = time.time()
    try:
        result = recognize(photos)
    except ServerError as error:
        sys.exit(f"실패: {error}")
    print(f"상태: {result.status} / 이유: {result.retake_reason} / 걸린 시간: {time.time() - started:.1f}초")
    print("빠진 구역:", result.missing)
    if result.document:
        document = result.document.model_dump()
        for name, value in score(document, answer["document"]).items():
            print(f"{name}: {len(value)}건 {value}" if isinstance(value, list) else f"{name}: {value}")
        text = json.dumps(document, ensure_ascii=False)
        print("남은 개인정보:", [k for k, v in answer["private"].items() if v in text])
        (ROOT / "output").mkdir(exist_ok=True)
        (ROOT / "output" / f"{category}-{kind}.json").write_text(
            result.model_dump_json(indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
