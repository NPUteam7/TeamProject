"""B-only preview: pinned local text and temporary mock Qdrant. No provider client."""
from datetime import date
from hashlib import sha256
import json
import re

from qdrant_client import QdrantClient, models

from dajeongi_knowledge import item_support as hints
from dajeongi_knowledge.adaptive import LocalEncoder, permitted_question
from dajeongi_knowledge.batch import BASELINE, DIM
from dajeongi_knowledge.dense import DATES, OfficialStore, evidence, point_id, snapshot
from dajeongi_knowledge.notice_policy import unsafe
from dajeongi_knowledge.release import PROJECT


EXTRA = {
    "PE-06": "56558e3b35d1e70b581cd614161e63f330a30ea0204a777ad083326f9969ac33",
    "HC-08": "ab47d4af2a691fd4d5b2002e05ae408c7b6a70a70d77b9fe95168757c55f152e",
}
# Display metadata from the source checks. Never substitute checked_at for effective_from.
PUBLICATIONS = {
    "PE-04": "2026년 노인 단독가구, 소득인정액 월 247만 원 이하면 기초연금 받는다",
    "PE-06": "“배우자 동의는 모바일로 바로, 추가 서류 제출은 나중에” 기초연금 온라인 신청 문턱 낮춘다",
    "HC-08": "건강검진 실시기준 (보건복지부고시 제2026-6호)",
}


def corpus(expanded):
    for row in snapshot():
        if row["source_id"] in ("DL-01", "PE-04"):
            yield row
    if not expanded:
        return
    for sid, pin in EXTRA.items():
        raw = (PROJECT/"artifacts/gate3d_knowledge"/(sid+".json")).read_bytes()
        if sha256(raw).hexdigest() != pin:
            raise ValueError("candidate changed")
        doc = json.loads(raw)
        sections = {s["section_id"]:s["raw_text"] for s in doc["sections"]}
        for chunk in doc["chunks"]:
            meta = {k:doc.get(k) for k in DATES}
            meta.update(freshness="unverified", checked_at="2026-12-27")
            yield dict(chunk, context_label=None, document_id=sid, agency="보건복지부",
                       source_title=doc["title"], links=[dict(chunk_id=k) for k in chunk["links"]],
                       raw_sections={k:sections[k] for k in chunk["section_ids"]}, **meta)


def temporal(row, as_of, years=()):
    start, end = row["effective_from"], row["effective_to"]
    # A past year selects historical material for review, never proof of validity.
    if len(years)==1 and (year:=next(iter(years))) < as_of.year:
        if start and date.fromisoformat(start).year > year:
            return "future_for_question"
        if end and date.fromisoformat(end).year < year:
            return "expired"
        if row["reference_year"] and year!=int(row["reference_year"]):
            return "different_year"
        return "historical_review"
    if start and date.fromisoformat(start) > as_of:
        return "future"
    if end and date.fromisoformat(end) < as_of:
        return "expired"
    if row["reference_year"] and int(row["reference_year"]) != as_of.year:
        return "different_year"
    return "unverified"


def citation(hit):
    sid = hit["source_id"]
    parts = hit["parts"]
    headings = list(dict.fromkeys(" › ".join(p["heading_path"]) for p in parts))
    meta = dict(source_type="official", title=PUBLICATIONS.get(sid,hit["source_title"]),
                agency="보건복지부" if sid=="PE-04" else hit["agency"], url=hit["source_url"],
                section=" / ".join(headings), page=hit["page"], source_id=sid,
                document_version=hit["source_sha256"], chunk_version=hit["version"],
                source_domain=hit["domain"], parts=parts, **{k:hit[k] for k in DATES})
    # A reconstructed table or formula never becomes a direct quote.
    meta["quote"] = "\n".join(p["verbatim_quote"] for p in parts if p["verbatim_quote"])
    meta["direct_quote_complete"] = all(p["verbatim_quote"] for p in parts)
    return meta


class OfficialPreview(OfficialStore):
    """Opt-in mock only. Reuse pinned dense ID, point validation, evidence and search."""
    def __init__(self, *, expanded=False, as_of=None, replay=None):
        self.as_of = as_of or date.today()
        self.mode, self.space, self.scope = "mock", BASELINE, None
        self.encoder = LocalEncoder()
        self.payloads = {point_id(p["chunk_id"]): p for p in corpus(expanded)}
        self.domains = {p["domain"] for p in self.payloads.values()}
        self.name = "preview_" + str(len(self.payloads))
        self.db = QdrantClient(":memory:")
        self._replay = replay
        if replay is not None:
            self.available_ids = {v["chunk_id"] for v in self.payloads.values()}
            return
        self.db.create_collection(self.name, vectors_config=models.VectorParams(
            size=DIM, distance=models.Distance.COSINE))
        self.index(self.encoder)

    def lookup_candidates(self, text, domain):
        if type(self.encoder) is not LocalEncoder or self.mode != "mock" or unsafe(text):
            raise PermissionError("local queries only")
        if self._replay is not None:
            ranked = self._replay[(text,domain)]
            if not 0 < len(ranked) <= 10 or len({r["id"] for r in ranked}) != len(ranked):
                raise ValueError("invalid replay")
            hits = []
            for rank,row in enumerate(ranked,1):
                payload = self.payloads[point_id(row["id"])]
                if domain not in payload["domains"]:
                    raise ValueError("wrong replay domain")
                hits.append(evidence(self._linked(payload),row["score"],rank))
            result = dict(evidence=hits, status="ok",error_code=None,retrieval_executed={"official":False})
            selected, trace = select_candidates(text,domain,self.as_of,result)
            trace["rank_replayed"] = True
            return selected, trace
        result = self.search(self.encoder, "local", text, top_k=10, domain=domain)
        return select_candidates(text,domain,self.as_of,result)


def select_candidates(text,domain,as_of,result):
    trace = dict(domain=domain, as_of=as_of.isoformat(), executed=result["retrieval_executed"]["official"],
                 status=result["status"], error=result["error_code"], candidates=[])
    selected = []
    years = {int(y) for y in re.findall(r"(?<!\d)(20\d{2})\s*년",text)}
    for hit in result["evidence"]:
        state = temporal(hit,as_of,years) if hit["domain"] == domain else "secondary_only"
        if years and hit["reference_year"] and int(hit["reference_year"]) not in years:
            state = "different_year"
        if years and hit["effective_from"] and max(years)<int(hit["effective_from"][:4]):
            state = "future_for_question"
        trace["candidates"].append(dict(id=hit["chunk_id"], rank=hit["rank"],
                                      score=hit["vector_score"], time_check=state))
        if state in ("unverified","historical_review") and hit["rank"] <= 3:
            selected.append(hit)
    if not selected and trace["status"]=="ok":
        trace["status"]="no_applicable_candidate"
    return selected, trace


def _local_match(part, row, kinds):
    # Do not route by a common field name alone. Require some non-domain
    # subject overlap in the same row, without adding a service vocabulary.
    text = row["section"] + " " + row["text"]
    def pairs(s):
        s = re.sub("|".join(hints.DOMAIN.values()), " ", s)
        return {v for w in re.findall(r"[가-힣]+",s) for v in (w[i:i+2] for i in range(len(w)-1))}
    shared = pairs(part) & pairs(text)
    return bool(shared and kinds and all(hints.support(k,row) is True for k in kinds))


def _route(part, general, home, captured, kinds):
    named = hints.domains(part)
    domains = named or home
    explicit = bool(hints.EXPLICIT.search(part))
    if not explicit and hints.ANCHOR.search(part):
        return "captured", None, "document_reference"
    if not explicit and (not named or named == home):
        # A visible matching field is a preference signal only. Do not use a
        # different field (e.g. a consultation desk) as a general rule.
        if not general and not named:
            return "captured", None, "document_default"
        if any(_local_match(part, row, kinds) for row in captured):
            return "captured", None, "local_candidate"
    if len(domains) != 1:
        return "official", None, "domain_unresolved"
    return "official", next(iter(domains)), "general_or_missing_local"


def supplement(store, doc, question, captured):
    """Route allowed clauses. Queries contain neither ticket nor extracted document text."""
    home = hints.domains(doc.document_type)
    permitted, denied = permitted_question(question) if not unsafe(question) else ("",[("", "unsafe_request")])
    checks, traces, selected = [], [], {}
    queried = {}
    connected = getattr(store,"connected",False)
    for part, general in hints.intents(permitted,connected=connected):
        kinds = [kind for _,kind,_ in hints.requests(part,True,False,connected=connected)]
        source, domain, reason = _route(part,general,home,captured,kinds)
        trace = dict(source=source, reason=reason, domain=domain, executed=False, candidates=[])
        scoped = captured
        if source == "official":
            scoped = []
            trace["status"] = "unsupported"
            if domain:
                key = (part,domain)
                if key not in queried:
                    queried[key] = store.lookup_candidates(part,domain)
                scoped, result = queried[key]
                trace.update(result)
        traces.append(trace)
        hints_for_part = hints.checks([(source,k,part) for k in kinds],scoped,"full_context",False,[])
        for c in hints_for_part:
            c.update(request_id=len(checks)+1, trace=len(traces)-1)
            if source == "captured" and captured and c["state"]=="not_found":
                c.update(state="unclear", rule="verify")
            if source=="official":
                c["candidate_ids"] = [h["chunk_id"] for h in scoped]
                if c["rule"] == "verify":
                    selected.update((e["chunk_id"],e) for e in scoped)
            checks.append(c)
    for _, reason in denied:
        checks.append(dict(request_id=len(checks)+1,source="restricted",rule="withhold",
                           state="restricted",item=reason,text="",refs=[]))
    return checks, list(selected.values()), traces


def official_rows(hits):
    rows = []
    for hit in hits:
        meta = citation(hit)
        time = hit["reference_year"] or hit["effective_from"] or "미확인"
        rows.append(dict(evidence_id=hit["chunk_id"], source_type="official",
                         section=meta["section"], origin=meta,
                         text=f"[일반 안내 · 자료 기준 {time} · 최신성 미검증]\n"+hit["text"]))
    return rows
