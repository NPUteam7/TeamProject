"""In-process B fixture path. No disk, network client, generation or shared indexes."""
from dataclasses import dataclass, field
from hashlib import sha256
from math import hypot, sumprod
import re
from threading import RLock
from uuid import uuid4

from dajeongi_knowledge import item_support as items
from dajeongi_knowledge.batch import DIM, validate_vector
from dajeongi_knowledge.fixture_adapter import MockNotice

VERSION = "captured-structure-v1"
SLOTS = {
    "purpose": "목적|대상|취지|무슨|왜 받|어떤 문서",
    "deadline": "기한|언제|마감|예정일|확인일|며칠|몇 월|시한|날짜|접수 기간",
    "materials": "준비|지참|구비|챙|요청 자료|가져|서류|위임장",
    "amount": "금액|수수료|요금|얼마|비용|몇 원|무료|면제액",
    "action": "신청 방법|다음 행동|방문|신청 절차|접수 방법|안내 사항|제출 방법|어떻게|해야 할|해야 하",
    "condition": "조건|예외|주의|유의|대리|단,|경우|면제|제외|다만|한해|아닙",
}
PROBES = dict(purpose="안내 목적과 대상", deadline="기한과 마감 날짜", materials="준비물과 지참 서류",
              amount="수수료와 금액", action="신청 방법과 다음 행동", condition="조건과 예외 및 주의")
# Small local surrogate for route tests. Not a trained model or a quality benchmark.
CONCEPTS = [*SLOTS.values(), "분실|잃어|재발급", "대리|대신", "면허|적성검사|운전",
            "연금|소득인정액", "갱신|연장", "예약|상담", "건강검진|검사",
            "주기|몇 년", "선정기준|기준액", "방문|접수처|어디", "사진|증명사진"]


def tags(text):
    return {k for k, pattern in SLOTS.items() if re.search(pattern, text)}


class LocalVectors:
    """Deterministic mock semantic features and character pairs, no query log."""
    mode = "mock"

    def encode(self, texts):
        vectors = []
        for text in texts:
            v = [0.] * DIM
            for i, pattern in enumerate(CONCEPTS):
                if re.search(pattern, text):
                    v[i] = 5.
            clean = "".join(text.split())
            for i in range(max(1, len(clean)-1)):
                pair = clean[i:i+2].encode()
                v[64 + int.from_bytes(sha256(pair).digest()[:2]) % (DIM-64)] = 1.
            norm = hypot(*v)
            vectors.append([x/norm for x in v])
        return vectors


def slot_tags(segment):
    found = tags(segment.heading)
    if re.search(r"\d[\d,]*\s*원", segment.text):
        found.add("amount")
    if re.search("단,|다만|경우|제외|한해|아닙|않습니다", segment.text):
        found.add("condition")
    if re.search("까지|마감", segment.text):
        found.add("deadline")
    return found


@dataclass(frozen=True)
class Unit:
    chunk_id: str
    members: tuple
    slots: frozenset

    @property
    def text(self):
        return "\n".join(s.heading + "\n" + s.text for s in self.members)


def units(doc):
    """Keep source segments, rows, qualifiers and page provenance intact."""
    groups = []
    for seg in doc.segments:
        dependent = re.match("예외|단서|면제 조건|주의 사항|비고|각주", seg.heading)
        if groups and ((dependent or re.match("단,|다만|※", seg.text))
                       or (groups[-1][-1].page == seg.page and groups[-1][-1].heading == seg.heading)):
            groups[-1].append(seg)
        else:
            groups.append([seg])
    fields = doc.critical_fields or []
    for group in groups:
        labels = set().union(*(slot_tags(s) for s in group))
        for f in fields:
            if f.kind in SLOTS and any(s.segment_id == f.segment_id for s in group):
                labels.add(f.kind)
        key = repr((VERSION, doc.session_id, doc.document_id,
                    [(s.segment_id, s.heading, s.page, s.text) for s in group]))
        yield Unit(sha256(key.encode()).hexdigest()[:24], tuple(group), frozenset(labels))


@dataclass(eq=False)
class Entry:
    doc: MockNotice
    chunks: tuple
    vectors: tuple | None = None
    lock: RLock = field(default_factory=RLock)

    @property
    def route(self):
        if sum(len(s.text)+len(s.heading) for s in self.doc.segments) > 900:
            return "search", "long_document"
        if self.doc.page_count > 2 or len(self.doc.segments) > 10 or any(
            s.text.count("|") >= 3 for s in self.doc.segments
        ):
            return "search", "structured_document"
        return "full_context", "short_document"


class Sessions:
    """C holds an opaque handle per authorized upload. Replacement revokes old handles."""
    def __init__(self):
        self._entries = {}
        self._lock = RLock()

    def put(self, notice, *, session_id):
        if not isinstance(notice, MockNotice):
            raise TypeError("synthetic fixture required")
        doc = MockNotice.model_validate(notice.model_dump(exclude_unset=True))
        if doc.session_id != session_id:
            raise PermissionError("wrong session")
        handle = uuid4().hex
        with self._lock:
            self._entries[session_id] = (handle, Entry(doc, tuple(units(doc))))
        return handle

    def current(self, session_id, document_id, handle):
        with self._lock:
            item = self._entries.get(session_id)
            if item and item[0] == handle and item[1].doc.document_id == document_id:
                return item[1]
        return None

    def clear_session(self, session_id):
        with self._lock:
            self._entries.pop(session_id, None)


def checked_vectors(model, texts):
    if model.mode not in ("mock", "memory"):
        raise PermissionError("captured transfer disabled")
    vs = model.encode(texts)
    if len(vs) != len(texts):
        raise ValueError("vector count")
    for v in vs:
        validate_vector(v)
    return tuple(vs)


def select(entry, question, summary, model, metrics):
    """Return selected structural units and per-slot source coverage, with at most one repair."""
    chunks = entry.chunks
    if entry.route[0] == "search":
        with entry.lock:
            metrics["cache_hit"] = entry.vectors is not None
            if entry.vectors is None:
                entry.vectors = checked_vectors(model, [u.text for u in chunks])
            matrix = entry.vectors
        probes = list(PROBES.values()) if summary else [question]
        metrics["probes"] = len(probes)
        queries = checked_vectors(model, probes)
        metrics["rankings"] = []
        metrics["cosine"] = []
        for vector in queries:
            ranked = sorted(((sumprod(vector, v)/(hypot(*vector)*hypot(*v)), i)
                             for i,v in enumerate(matrix)), key=lambda pair: -pair[0])
            if not summary:
                hits = [(chunks[i].chunk_id,value) for value,i in ranked[:5]]
                return ranked_qa(entry,question,metrics,hits)
            top = ranked[:2]
            metrics["rankings"].append([chunks[i].chunk_id for _, i in top])
            metrics["cosine"].append([value for value, _ in top])
    return finalize_selection(entry, question, summary, metrics)


# Provisional budgets for structural supplements only. Never truncate a ranked unit.
SUPPLEMENT_LIMITS = {"summary": (6, 1800), "qa": (3, 900)}


def supplemental_slots(u):
    # Retrieval hints do not alter units, IDs, text, or the mock embedding vocabulary.
    result = set(u.slots)
    for s in u.members:
        result.update(tags("".join(s.heading.split())))
        if re.search(r"(?:\d[\d,]*|[일이삼사오육칠팔구십백천]+)\s*[십백천만억]*\s*원|무료|감면|내지 않|부과", s.text):
            result.add("amount")
        if re.search(r"않|아니|불가|제한|제외|면제|대신|해당하지", s.text):
            result.add("condition")
    return result


def ranked_qa(entry, question, metrics, hits, strategy="focused"):
    """Keep the top three. A wider candidate pool does not grant automatic delivery."""
    if strategy not in {"three", "five", "selective", "focused"}:
        raise ValueError("unknown candidate policy")
    lookup = {u.chunk_id:u for u in entry.chunks}
    base = hits[:5 if strategy=="five" else 3]
    if not base or len({cid for cid,_ in hits})!=len(hits) or any(cid not in lookup for cid,_ in hits):
        raise ValueError("invalid ranking")
    metrics.update(rankings=[[key for key,_ in base]], cosine=[[v for _,v in base]])
    want = tags(question)
    if re.search(items.DUE,question):
        want.add("deadline")
    if re.search(items.MONEY,question):
        want.add("amount")
    if re.search(items.ELIGIBLE,question):
        want.add("purpose")
    if re.search(items.DOCS,question):
        want.add("materials")
    # Generic 'how' and 'condition' are not links between different subjects.
    if not re.search("접수 방법|신청 방법|절차|방문|제출 방법|해야|눌러",question):
        want.discard("action")
    topics = want - {"condition"}
    def labels(key):
        return topic_slots(lookup[key],question)
    missing = topics - set().union(*(labels(k) for k,_ in base))
    widen = strategy in ("selective","focused") and missing and len(topics)>=2
    pool = hits[:5] if widen else base
    added = []
    for key,value in pool[len(base):]:
        if labels(key) & missing:
            added.append((key,value))
            missing -= labels(key)
    metrics.update(pool_ids=[k for k,_ in pool], pool_scores=[v for _,v in pool],
                   expanded_ids=[k for k,_ in added], requested_topics=sorted(topics))
    return finalize_selection(entry, question, False, metrics, expansion=added,
                              focus=topics if strategy=="focused" and topics else None)


def topic_slots(unit, question):
    labels = supplemental_slots(unit)
    # A description of the program alone cannot establish the target population.
    if ("purpose" in labels and re.search(items.ELIGIBLE,question)
            and not re.search(r"대상|해당|참여자|신규|자격",unit.text)):
        labels.discard("purpose")
    return labels


def finalize_selection(entry, question, summary, metrics, *, expansion=(), focus=None):
    """Same postprocessing for fresh mock ranks and previously saved top-k."""
    doc, chunks = entry.doc, entry.chunks
    wanted = set(SLOTS) if summary else tags(question)
    slots = {u.chunk_id:(topic_slots(u,question) if focus is not None else supplemental_slots(u))
             for u in chunks}
    scores, additions = {}, []
    full = entry.route[0] == "full_context"
    if full:
        chosen = list(chunks)
    else:
        for ranking, values in zip(metrics["rankings"],metrics["cosine"],strict=True):
            for key, value in zip(ranking,values,strict=True):
                scores[key] = max(value,scores.get(key,-1.))
        if not scores or not scores.keys() <= slots.keys():
            raise ValueError("missing or unknown ranked unit")
        scores.update(expansion)
        selected = set(scores)
        max_units, max_chars = SUPPLEMENT_LIMITS["summary" if summary else "qa"]
        critical = {f.segment_id for f in doc.critical_fields or []}
        remaining = [u for u in chunks if u.chunk_id not in selected]
        used = 0
        while remaining:
            pages = {s.page for u in chunks if u.chunk_id in selected for s in u.members}
            covered = set().union(*(slots[k] for k in selected))
            def priority(u):
                labels = slots[u.chunk_id]
                required = labels & wanted
                if summary and any(s.segment_id in critical for s in u.members):
                    return 5
                if not summary:
                    primary = (wanted - {"condition"} or wanted) if focus is None else focus
                    # A shared condition label alone does not tie an exception to a topic.
                    if not primary.intersection(labels):
                        return 0
                    if focus is not None and primary & labels == {"purpose"} and "purpose" in covered:
                        return 0
                    if "condition" in labels and primary & labels:
                        return 3 if primary & labels & covered else 4
                    return 4 if required - covered else 0
                if required - covered:
                    return 4
                if summary and any(s.page not in pages for s in u.members):
                    return 3
                if required:
                    return 2 if "condition" in labels else 1
                return 0
            next_unit = max(remaining, key=priority)
            if not priority(next_unit):
                break
            remaining.remove(next_unit)
            if len(additions) >= max_units or used + len(next_unit.text) > max_chars:
                metrics["supplement_limit_reached"] = True
                continue
            selected.add(next_unit.chunk_id)
            additions.append(next_unit.chunk_id)
            used += len(next_unit.text)
        chosen = [u for u in chunks if u.chunk_id in selected]
    base_ids = list(dict.fromkeys(k for group in metrics.get("rankings",[]) for k in group))
    metrics.update(total_units=len(chunks), selected_units=len(chosen),
                   ranked_ids=base_ids, supplemental_ids=additions,
                   selected_ids=[u.chunk_id for u in chosen], structural_additions=len(additions),
                   ranked_chars=sum(len(u.text) for u in chosen if u.chunk_id in base_ids),
                   expanded_chars=sum(len(u.text) for u in chosen if u.chunk_id in metrics.get("expanded_ids",[])),
                   supplemental_chars=sum(len(u.text) for u in chosen if u.chunk_id in additions),
                   selected_chars=sum(len(u.text) for u in chosen),
                   pages=sorted({s.page for u in chosen for s in u.members}))
    metrics["coverage"] = {
        k: [s.segment_id for u in chosen if k in slots[u.chunk_id] for s in u.members]
        for k in SLOTS if k in wanted
    }
    metrics["uncovered_pages"] = sorted(set(range(1,doc.page_count+1))-set(metrics["pages"]))
    return chosen, scores


def captured_evidence(entry, chosen, scores):
    doc = entry.doc
    for unit in chosen:
        for s in unit.members:
            fields = [f.model_dump() for f in doc.critical_fields or [] if f.segment_id == s.segment_id]
            yield dict(evidence_id=f"captured:{unit.chunk_id}:{s.segment_id}", source_type="captured",
                       session_id=doc.session_id, document_id=doc.document_id,
                       page=s.page, section=s.heading, text=s.text, verbatim_quote=s.text,
                       segment_id=s.segment_id, chunk_id=unit.chunk_id, critical_fields=fields,
                       source_title=doc.document_type, source_url=None, effective_from=None,
                       as_of=None, retrieved_at=None, vector_score=scores.get(unit.chunk_id),
                       rerank_score=None, verification_status=doc.status if doc.status!="ready" else None)
