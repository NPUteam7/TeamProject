"""정답 파일로 만든 가짜 서버. 시험에서만 쓴다."""

import copy
import json
from pathlib import Path

from ocr.vlm_client import CHECKER, READER
from samples.make_license import target_label

ANSWER = json.loads((Path(__file__).parents[1] / "samples/answers/license.json").read_text(encoding="utf-8"))


def perfect():
    """구역 이름 -> 모델이 완벽하게 읽었을 때의 답."""
    sections = {}
    for item in ANSWER["document"]["items"]:
        section = sections.setdefault(item["section"], {"name": item["section"]})
        if item["type"] == "table":
            rows = section.setdefault("rows", [])
            row = list(item["data"].values())
            previous = section.setdefault("_phone", None)
            section["_phone"] = row[1]
            rows.append([row[0], "〃" if row[1] == previous else row[1], row[2]])
            continue
        label = target_label(item) or "모두"
        lines = section.setdefault("texts", [])
        if label != section.get("_label", "모두"):
            lines.append(f"[{label}]")
        section["_label"] = label
        lines.append("· " + (" → ".join(item["data"].values()) if item["data"] else item["text"]))
    for section in sections.values():
        section.pop("_phone", None)
        section.pop("_label", None)
    return sections


class FakeServer:
    """first와 second는 모델별로 답을 바꾸는 함수. again은 다시 읽을 때만 쓴다."""

    def __init__(self, first=None, second=None, again=None):
        self.change = {READER: first, CHECKER: second}
        self.again = again
        self.calls = []

    def __call__(self, model, image, prompt, schema):
        names = [n for n in perfect() if f'"name": "{n}"' in prompt]
        self.calls.append((model, names))
        answer = copy.deepcopy(perfect())
        retry = len(names) == 1
        change = self.again if retry and self.again else self.change[model]
        if change:
            change(answer)
        return {"year": 2023, "sections": [answer[n] for n in names if n in answer]}
