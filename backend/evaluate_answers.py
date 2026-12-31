"""질문 목록으로 검색과 답변을 실제 모델로 시험한다.

실행: backend 폴더에서 .venv\\Scripts\\python evaluate_answers.py [pension] [결과를 저장할 파일]
B의 새 버전으로 바꿀 때도 같은 질문으로 비교한다. 질문마다 새 대화로 묻는다.
"""

import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from app.schemas.document import Document
from app.schemas.summary import SummaryResponse
from app.services.chat import CAPTURED_SOURCE_NAME, answer_question
from app.services.rag import load_index
from app.services.session import create_session, save_document

ROOT = Path(__file__).parent
EXAMPLES = {"pension": "basic_pension.json", "license": "license.json", "health_checkup": "health_checkup.json"}


def ask(category, case):
    name = ROOT.parent / "document-ocr" / "examples" / EXAMPLES[category]
    document = Document.model_validate(json.loads(name.read_text(encoding="utf-8"))["document"])
    session = create_session()
    save_document(session.session_id, document)
    session.license_type = "모름" if category == "license" else None
    session.summary = SummaryResponse(
        status="success", doc_id=document.doc_id, doc_type=document.doc_type,
        summary="", source_ids=[], unclear_ids=[], warnings=[])
    started = time.perf_counter()
    reply = answer_question(session.session_id, case["question"])
    return reply, time.perf_counter() - started


def problems(case, reply):
    found = []
    if case["status"] != "any" and reply.status != case["status"]:
        found.append(f"상태가 {reply.status}")
    if reply.status == "success":
        found += [f"'{p}' 없음" for p in case.get("must", []) if not re.search(p, reply.speech_text)]
        found += [f"'{p}' 있으면 안 됨" for p in case.get("must_not", []) if re.search(p, reply.speech_text)]
        official = [s for s in reply.sources if s.title != CAPTURED_SOURCE_NAME]
        if case.get("source") == "official" and not official:
            found.append("공식 자료를 쓰지 않음")
    return found


def main():
    category = sys.argv[1] if len(sys.argv) > 1 else "pension"
    cases = json.loads((ROOT / "evaluation/questions.json").read_text(encoding="utf-8"))[category]
    load_index()
    with ThreadPoolExecutor(4) as pool:
        replies = list(pool.map(lambda case: ask(category, case), cases))
    rows, passed = [], 0
    for case, (reply, seconds) in zip(cases, replies):
        wrong = problems(case, reply)
        passed += not wrong
        rows.append(f"| {'통과' if not wrong else '실패: ' + ', '.join(wrong)} | {case['question']} | {reply.speech_text} "
                    f"| {', '.join(s.title for s in reply.sources) or '-'} | {seconds:.1f}초 |".replace("\n", " "))
    report = "\n".join([
        f"# {category} 질문 시험 ({date.today()})", "",
        f"{len(cases)}개 중 {passed}개 통과. 문서는 `document-ocr/examples/{EXAMPLES[category]}`이다.", "",
        "| 결과 | 질문 | 답변 | 출처 | 시간 |", "|---|---|---|---|---|", *rows, ""])
    print(report)
    if len(sys.argv) > 2:
        Path(sys.argv[2]).write_text(report, encoding="utf-8")


if __name__ == "__main__":
    main()
