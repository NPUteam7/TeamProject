"""Offline structural chunking. Generic parts select source units, never token windows."""

from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re

VERSION = "structure-v1"
ESTIMATOR = "nonspace-letters4-digits3-v1"
APPROVED = Path(__file__).resolve().parents[1] / "artifacts" / "gate1a"
SNAPSHOTS = {
    "DL-01": "8dd50c6f673094c8d99ebdd1d930f92f1db4208a96b91fa7941d487758567e38",
    "PE-04": "8ba2b7935d95a592bdbf7364a7f390a5c66710f1490d0ce1417eaa33124197bb",
    "HC-03": "025dee196dae39c7d69e082d0af5de6c71c4aa66e2f87c0f0b350e1e58da077f",
}


def load_approved(root=APPROVED):
    docs = []
    for sid, digest in SNAPSHOTS.items():
        raw = (root / f"{sid}.json").read_bytes()
        if sha256(raw).hexdigest() != digest:
            raise ValueError(f"unapproved input {sid}")
        doc = json.loads(raw)
        if doc["source_id"] != sid or doc["ready_for_live_index"] is not False:
            raise ValueError("unexpected source or release status")
        docs.append(doc)
    return docs


def estimate(text):
    # A length heuristic only. Do not use it to enforce model limits.
    return len(re.findall(r"[a-zA-Z]{1,4}|[0-9]{1,3}|[^\sa-zA-Z0-9]", text))


def select(section, selector):
    """Return a rendering and a location without changing the source or its heading."""
    loc = dict(section["location"])
    if not selector:
        return section["text"], loc
    if "blocks" in selector:
        start, stop = selector["blocks"]
        blocks = section["blocks"][start:stop]
        if not (0 <= start < stop <= len(section["blocks"])):
            raise ValueError("bad block range")
        loc.update(first_line=blocks[0]["line"], last_line=blocks[-1]["line"])
        return "\n".join(b["text"] for b in blocks), loc
    if "rows" in selector:
        start, stop = selector["rows"]
        if not (0 <= start < stop <= len(section["rows"])):
            raise ValueError("bad table range")
        lines = section["text"].splitlines()[start:stop]
        loc["cell_lines"] = [
            c["line"] for c in section["cells"] if c["row"] > 0
            and c["row"] <= stop and c["row"] + c["rowspan"] > start + 1
        ]
        loc["note_line"] = section["footnote_location"]["line"]
        return "\n".join([*lines, section["footnote"]]), loc
    if "years" in selector:
        # Year first. Keep the measure, household and unit next to each number.
        lines = []
        for year in selector["years"]:
            col = 1 + section["years"].index(year)
            fields = [f"{row[0]} {row[col]}" for row in section["rows"]]
            lines.append(" | ".join([f"{year}년", *fields]))
        loc["table_bbox"] = section["table_bbox"]
        return "\n".join(lines), loc
    raise ValueError("unknown selector")


def part(section, **selector):
    text, location = select(section, selector)
    return {
        "section_id": section["section_id"], "kind": section["kind"],
        "heading_path": section["heading_path"], "location": location,
        "selector": selector, "passage": text,
    }


def render_input(title, parts, label=None):
    """Only headings and aligned passages. Review notes are outside this interface."""
    lines = ["기초연금" if "years" in parts[0]["selector"] else title]
    if label:
        lines.append(label)
    for p in parts:
        body = p["passage"]
        path = p["heading_path"]
        if p["kind"] == "faq":
            path = path[-2:-1]
        elif path[-1] in body.splitlines()[:2]:
            path = path[:-1]
        if p["section_id"] == "DL-01.dt3.dd3":
            # Body order follows the DOM, but the last four clauses are not 2종-only.
            rules = body.splitlines()
            body = "\n".join([*rules[:3], "기간 산정 및 면허 종류별 연령 기준", *rules[3:]])
        if path and not label:
            lines.append(" › ".join(path))
        lines.append(body)
    return "\n".join(lines)


def chunk_id(chunk):
    identity = [
        chunk["version"], chunk["source_id"], chunk["source_sha256"],
        [(p["section_id"], p["selector"]) for p in chunk["parts"]], chunk["embedding_text"],
    ]
    token = sha256(json.dumps(identity, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()
    return f"{chunk['source_id']}-{token[:20]}"


# Rules below refer to the specific, approved snapshots. Short context is grouped
# with its subject, never turned into a separate date, title or attachment hit.
GROUPS = {
    "DL-01.dt2.dd1": ("DL-01.dt2.dd2",),
    "DL-01.dt3.dd2": ("DL-01.dt3.dd3",),
    "DL-01.dt7.dd1": ("DL-01.dt7.dd2",),
    "PE-04.p1.date": ("PE-04.p1.title", "PE-04.p1.lead"),
    "PE-04.p2.apply": ("PE-04.p2.attachments",),
    "PE-04.p3.title": ("PE-04.p3.eligibility", "PE-04.p3.threshold"),
    "PE-04.p3.definition": ("PE-04.p3.formula",),
    "PE-04.p4.title": ("PE-04.faq1",),
}
LABELS = {
    "DL-01.dt2.dd1": "대상자",
    "DL-01.dt3.dd2": "적성검사·갱신 기간 | 1종·2종 기본 주기 및 연령별 조건",
    "DL-01.dt4.dd2": "준비물 | 2종 면허갱신 및 면허 종류별 대리접수·수령 조건",
    "DL-01.dt7.dd1": "적검미필 취소 시 재응시 절차",
    "PE-04.p1.date": "보도시점 및 선정기준액",
    "PE-04.p3.title": "기초연금 지급대상 및 선정기준액",
    "PE-04.p3.definition": "소득인정액 구성과 계산식",
    "PE-04.p4.title": "수급대상",
}


def plan(sections):
    """Units: whole paragraph, inseparable list subtree, table row group, FAQ or formula."""
    consumed = set()
    for key, s in sections.items():
        if key in consumed:
            continue
        if key == "DL-01.dt4.dd1":
            # Start cuts at top-level topics, never inside nested exceptions.
            starts = [0] + [next(i for i, b in enumerate(s["blocks"]) if b["line"] == line)
                            for line in (1694, 1699)]
            labels = ["사진·서류·수수료와 신체검사 대체", "시력기준과 단안 예외",
                      "온라인 신청과 고령운전자 교육·진단서"]
            for start, stop, label in zip(starts, starts[1:] + [len(s["blocks"])], labels, strict=True):
                if s["blocks"][start]["depth"] > 1:
                    raise ValueError("split inside exception")
                context = f"준비물 | {label}" if not start else f"준비물 | {s['heading']} | {label}"
                yield [part(s, blocks=[start, stop])], context
        elif key == "HC-03.step3.table":
            # Keep all rows sharing a rowspan together and attach the table note.
            r = 0
            while r < len(s["rows"]):
                span = max(c["rowspan"] for c in s["cells"] if c["row"] == r + 1)
                yield [part(s, rows=[r, r + span])], None
                r += span
        elif key in ("PE-04.p2.table", "PE-04.p3.table"):
            years = s["years"]
            width = 4 if key == "PE-04.p2.table" else len(years)
            for i in range(0, len(years), width):
                yield [part(s, years=years[i:i+width])], None
        else:
            extra = GROUPS.get(key, ())
            consumed.update(extra)
            yield [part(s), *(part(sections[j]) for j in extra)], LABELS.get(key)


def chunk_document(doc):
    if doc["ready_for_live_index"] is not False:
        raise ValueError("review-only source expected")
    sid = doc["source_id"]
    sections = {s["section_id"]: s for s in doc["sections"]}
    if len(sections) != len(doc["sections"]):
        raise ValueError("duplicate section")
    chunks = []
    for parts, label in plan(sections):
        text = render_input(doc["title"], parts, label)
        keys = [p["section_id"] for p in parts]
        domains = [doc["domain"]]
        if "HC-03.note2" in keys:
            domains.append("driving_license")
        if "DL-01.dt5.dd2" in keys:
            domains.append("health_screening")
        c = {
            "source_id": sid, "source_sha256": doc["sha256"], "version": VERSION,
            "source_url": doc["source_url"], "domain": doc["domain"], "domains": domains,
            "section_ids": keys, "parts": parts, "context_label": label,
            "embedding_text": text, "estimated_tokens": estimate(text), "estimator": ESTIMATOR,
            "needs_review": any("review" in sections[k] for k in keys),
            "ready_for_live_index": False, "external_transfer_approved": False, "links": [],
        }
        c["chunk_id"] = chunk_id(c)
        chunks.append(c)
    # A part points to a section here. Raw text is stored once even for split tables.
    evidence = {k: {f: v for f, v in s.items() if f != "review"} for k, s in sections.items()}
    return {
        "source_id": sid, "version": VERSION, "input_sha256": SNAPSHOTS[sid],
        "source_sha256": doc["sha256"], "raw_local_path": doc["raw_local_path"],
        "title": doc["title"], "agency": doc["agency"], "source_url": doc["source_url"],
        "ready_for_live_index": False, "external_transfer_approved": False,
        "evidence": evidence, "chunks": chunks,
    }


# Undirected references, not injected facts. Follow only when relevant to the query.
RELATIONS = [
    ("DL-01.dt3.dd1", "DL-01.dt3.dd2", "시행·경과조치와 기본 주기"),
    ("DL-01.dt3.dd1", "DL-01.dt3.dd4", "갱신기간과 연기"),
    ("DL-01.dt3.dd2", "DL-01.dt3.dd4", "주기와 연기"),
    ("DL-01.dt2.dd1", "DL-01.dt3.dd2", "검사 대상과 연령"),
    ("DL-01.dt2.dd1", "DL-01.dt4.dd1", "적성검사 대상"),
    ("DL-01.dt2.dd1", "DL-01.dt4.dd2", "갱신 대상"),
    ("DL-01.dt4.dd1", "DL-01.dt4.dd1", "준비물과 검사 조건"),
    ("DL-01.dt4.dd1", "DL-01.dt4.dd2", "면허 종류별 준비물·대리접수"),
    ("DL-01.dt1.dd2", "DL-01.dt4.dd2", "대리접수와 수령"),
    ("DL-01.dt4.dd1", "DL-01.dt5.dd2", "검사 대체와 제한"),
    ("DL-01.dt5.dd1", "DL-01.dt5.dd2", "검진내역 이용과 요건"),
    ("DL-01.dt5.dd2", "HC-03.note2", "두 기관의 검진자료 인정 조건"),
    ("DL-01.dt6.dd1", "DL-01.dt6.dd3", "1종 과태료 미납"),
    ("DL-01.dt6.dd2", "DL-01.dt6.dd3", "2종 과태료 미납"),
    ("PE-04.p1.lead", "PE-04.p1.table", "기준액과 가구별 증감"),
    ("PE-04.p1.change", "PE-04.p1.table", "증가액과 증감 사유"),
    ("PE-04.p2.ratio", "PE-04.p2.table", "2026년 표와 각주"),
    ("PE-04.p3.eligibility", "PE-04.p3.table", "연도별 선정기준"),
    ("PE-04.p3.table", "PE-04.p3.formula", "가구 기준과 소득인정액"),
    ("PE-04.faq3", "PE-04.p3.formula", "모의계산과 산식"),
    ("PE-04.faq3", "PE-04.p3.table", "수급 문의와 가구별 기준"),
    ("PE-04.faq4", "PE-04.p1.stats", "통계 기준 시점"),
    ("PE-04.faq1", "PE-04.p2.apply", "신청 시기"),
    ("PE-04.faq5", "PE-04.p2.apply", "신청 경로"),
    ("HC-03.step1", "HC-03.note4", "대상과 미수검 예외"),
    ("HC-03.step5", "HC-03.note4", "확진검사 기한"),
]


def build_corpus(documents):
    output = [chunk_document(doc) for doc in documents]
    by_section = defaultdict(list)
    for doc in output:
        for chunk in doc["chunks"]:
            for key in chunk["section_ids"]:
                by_section[key].append(chunk)
    for left, right, why in RELATIONS:
        if not by_section[left] or not by_section[right]:
            raise ValueError("broken relation")
        for src, dst in [(left, right), (right, left)] if left != right else [(left, right)]:
            for current in by_section[src]:
                for target in by_section[dst]:
                    if current is target:
                        continue
                    if "PE-04.p2.table" in (src, dst):
                        annual = current if src == "PE-04.p2.table" else target
                        if 2026 not in annual["parts"][0]["selector"]["years"]:
                            continue
                    current["links"].append(dict(section_id=dst, chunk_id=target["chunk_id"], reason=why))
    return output
