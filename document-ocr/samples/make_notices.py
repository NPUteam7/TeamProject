"""기초연금과 건강검진 시연용 견본을 만든다. 글자는 모두 정답 파일에서 가져온다.

실행: .venv\\Scripts\\python samples\\make_notices.py  (Microsoft Edge 필요)
내용의 출처: 보건복지부 보도자료(2026.1.1), 연수구청 기초연금 안내, 2026년도 국가암검진표(샘플)
"""

import json
import sys
from html import escape
from itertools import groupby
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))

from samples.make_license import page_html, save_samples, sections  # noqa: E402

HERE = Path(__file__).parent
STYLE = "<style>table{width:100%;font-size:18px;margin-top:10px}td,th{padding:7px 8px}.back{font-size:18.5px}</style>"


def checkup_table(rows):
    html = "<table><tr><th>구분</th><th>항목</th><th>대상여부</th><th>비용부담</th></tr>"
    for kind, group in groupby(rows, key=lambda r: r["구분"]):
        group = list(group)
        for n, row in enumerate(group):
            first = f"<td class=c rowspan={len(group)}>{escape(kind)}</td>" if n == 0 else ""
            cells = "".join(f"<td class=c>{escape('' if row[k] == '(빈칸)' else row[k])}</td>"
                            for k in ("항목", "대상여부", "비용부담"))
            html += f"<tr>{first}{cells}</tr>"
    return html + "</table>"


def pension_pages(answer):
    document = answer["document"]
    return [page_html(STYLE + f"<h1>{document['doc_year']}년 {document['doc_type']}</h1>" + sections(document["items"]))]


def checkup_pages(answer):
    private, items = answer["private"], answer["document"]["items"]
    value = {i["section"]: i["text"] for i in items if i["section"] in ("실시기간", "문의전화")}
    rows = [i["data"] for i in items if i["type"] == "table"]
    notes = [i for i in items if i["section"] == "안내사항"]
    to = f"<div class=to>받는 사람<br>{private['주소']}<br><b>{private['이름']} 귀하</b></div>"
    head = f"<table><tr><th>성명</th><td class=c>{private['이름']}</td><th>증번호</th><td class=c>{private['증번호']}</td></tr>" \
           f"<tr><th>실시기간</th><td class=c>{value['실시기간']}</td><th>문의전화</th><td class=c>{value['문의전화']}</td></tr></table>"
    return [
        page_html(STYLE + to + "<h1>2026년 건강검진 안내문</h1><div class=lead>일반건강검진·암검진 검진표</div>"
                  + head + "<div class=g style='margin-top:14px'>검진항목·비용</div>" + checkup_table(rows) + sections(notes)),
        page_html(STYLE + sections([i for i in items if i["page"] == 2]), "back"),
    ]


BUILDERS = {"pension": pension_pages, "health_checkup": checkup_pages}


def load_answer(category):
    return json.loads((HERE / "answers" / f"{category}.json").read_text(encoding="utf-8"))


if __name__ == "__main__":
    for category, build in BUILDERS.items():
        save_samples(HERE / category, build(load_answer(category)))
