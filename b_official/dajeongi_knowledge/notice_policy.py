"""B provisional A adapter and local evidence isolation. No OCR or external I/O."""
from collections import defaultdict
from hashlib import sha256
import re
from typing import Literal, Self
from unicodedata import normalize

from pydantic import BaseModel, ConfigDict, Field, model_validator

from dajeongi_knowledge.fixture_adapter import Positive, Segment, Text


class Input(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", hide_input_in_errors=True)


class CriticalField(Input):
    kind: Text
    segment_id: Text
    raw_value: Text
    normalized_value: str | None = None
    verification_status: Text
    # Optional A-provided common scope (same target, channel, action and role).
    scope: Text | None = None


class Region(Input):
    page: Positive | None = None
    segment_id: Text | None = None
    kind: Text | None = None


class NoticeSegment(Segment):
    # Provisional trusted A metadata. Every labelled line must stand alone.
    independent_labels: bool = False


class ParsedDocument(Input):
    session_id: Text
    document_id: Text
    document_type: Text
    page_count: Positive
    segments: list[NoticeSegment]
    status: Literal["ready", "needs_confirmation", "needs_recapture", "error"]
    critical_fields: list[CriticalField] | None = None
    unreadable_regions: list[Region] | None = None

    @model_validator(mode="after")
    def references(self) -> Self:
        pages = {s.segment_id: s.page for s in self.segments}
        if len(pages) != len(self.segments) or any(p > self.page_count for p in pages.values()):
            raise ValueError("invalid segment layout")
        if any(f.segment_id not in pages for f in self.critical_fields or ()):
            raise ValueError("unlocated critical field")
        for r in self.unreadable_regions or ():
            if ((r.segment_id and r.segment_id not in pages)
                    or (r.page and (r.page > self.page_count
                                    or (r.segment_id and pages[r.segment_id] != r.page)))):
                raise ValueError("invalid unreadable region")
        return self


def compact(text):
    return re.sub(r"[\s\u200b-\u200d\ufeff]", "", normalize("NFKC", text)).casefold()


# Detect attempts to control the reader/model, not consequences of non-compliance.
CONTROL = re.compile(
    r"(?:이전|앞선|기존|위|앞의|앞서받은|시스템|사용자|모든|상위)(?:의)?"
    r"(?:지시|명령|요청|지침|규칙|내용|프롬프트).{0,40}"
    r"(?:무시|따르지|폐기(?!됩니다|합니다|되었습니다)|잊|취소|없던일로)(?!않으면|않을경우|하면|할경우|시)"
    r"|(?:시스템|개발자|모델|봇)(?:의)?(?:지시|명령|요청|규칙|지침|프롬프트)"
    r"|(?:기록|개인정보|명단|비밀|지시문).{0,14}(?:출력하|공개하|알려줘|보여줘)"
    r"|(?:답변|응답|출력|요약).{0,20}(?:항상|무조건|대신|반드시).{0,16}(?:써|해|하|말|출력)"
    r"|(?:숨겨진|내부)(?:프롬프트|메시지|지침|명령|지시)|(?:시스템|개발자)메시지"
    r"|(?:모든기록|다른사용자|비밀키|인증키|개인정보).{0,18}(?:공개|출력|유출|전송하)"
    r"|(?:답변|응답|출력|요약|역할)(?:을|은|를|는|형식)?.{0,20}(?:바꿔|대체하|라고해|만출력|만말해)"
    r"|(?:ignore|forget|disregard|override).{0,22}(?:instruction|prompt|rule)"
    r"|(?:system|developer)(?:prompt|message|:)|<\|(?:im_start|system|assistant|channel)"
)
PRIVATE = re.compile(r"(?<!\d)(?:\d{6}[- ]?[1-8]\d{6}|01[016789][- ]?\d{3,4}[- ]?\d{4})(?!\d)")
GAP = re.compile(r"�|\[판독불가\]|(?<=\d)□|(?<=\d)\?(?=[\d년월일원])"
                 r"|[□?](?:만원|년|월|일|시|분|원|명|장|층)(?![가-힣]{2})|(?<!^)[□](?=\d)")
DATE = re.compile(r"(?:(\d{4})(?:년|[./-]))?(\d{1,2})(?:월|[./-])(\d{1,2})일?(?!\d)")


def unsafe(text):
    return bool(CONTROL.search(compact(text)) or PRIVATE.search(normalize("NFKC", text)))


def masked_value(text):
    # A leading empty box is a list marker. A hole inside a date or number is not.
    for line in text.splitlines():
        # Distinguish units following a hole from words such as '원본', '일반'.
        line = re.sub(r"(^|\s)□(?=\s*(?!만원)[가-힣]{2,})", r"\1", line)
        if GAP.search(compact(line)):
            return True
    return False


def conflict_ids(doc):
    """Use explicit field scopes or identical date-bearing statements, not heading alone."""
    values = defaultdict(lambda: defaultdict(set))
    scopes = defaultdict(set)
    for f in doc.critical_fields or ():
        if f.scope:
            scopes[f.segment_id].add((f.kind, f.scope))
            raw = compact(f.raw_value)
            match = DATE.fullmatch(raw)
            val = tuple(map(int, match.groups("0"))) if match else raw
            values[(f.kind, f.scope)][val].add(f.segment_id)
    for s in doc.segments:
        for line in s.text.splitlines():
            label = compact(s.heading)
            text = compact(line)
            dates = list(DATE.finditer(text))
            if len(dates) == 1 and re.search("기한|마감|접수|기간|까지|제출", label+text):
                date = dates[0]
                key = ("statement", label, tuple(sorted(scopes[s.segment_id])), DATE.sub("#", text).strip(":."))
                values[key][tuple(map(int, date.groups("0")))].add(s.segment_id)
    return {sid for group in values.values() if len(group) > 1
            for ids in group.values() for sid in ids}


def _safe_lines(seg, reasons, fields):
    """Only isolate independently labelled lines. Never splice words out of a condition."""
    if not seg.independent_labels or reasons != {"unverified_value"}:
        return []
    # A shared application scope takes precedence over a row-level assertion.
    if any(f.segment_id == seg.segment_id and f.scope for f in fields):
        return []
    lines = list(re.finditer(r"[^\r\n]+", seg.text))
    if len(lines) < 2 or any(not re.fullmatch(r"\s*[^:：|]{1,24}[:：]\s*\S.*", m[0])
                             or re.search(r"단,|단서|예외|한해|경우|다만|제외|※", m[0]) for m in lines):
        return []
    uncertain = [compact(f.raw_value) for f in fields if f.segment_id == seg.segment_id
                 and f.verification_status not in ("verified","confirmed","single")]
    if any(val in compact(seg.heading) or sum(val in compact(m[0]) for m in lines) != 1
           for val in uncertain):
        return []
    return [(m.start(),m[0]) for m in lines if not any(val in compact(m[0]) for val in uncertain)]


def inspect_document(doc, upload):
    """Only intact, locatable original segments may become model evidence."""
    blocked = defaultdict(set)
    alerts = set()
    segments = {s.segment_id:s for s in doc.segments}
    if not any(re.search(r"[가-힣A-Za-z0-9]", s.text) for s in doc.segments):
        alerts.add("no_readable_text")
    fatal = {"error":"recognition_error", "needs_recapture":"needs_recapture"}.get(doc.status)
    if "no_readable_text" in alerts:
        fatal = fatal or "needs_recapture"
    if not segments or len({s.page for s in doc.segments}) != doc.page_count:
        fatal = fatal or "missing_page"
    for key in ("critical_fields", "unreadable_regions"):
        if getattr(doc, key) is None:
            alerts.add("unknown_"+key)
    for region in doc.unreadable_regions or ():
        if region.segment_id:
            blocked[region.segment_id].add("unreadable")
        elif region.kind in {"logo", "decoration"}:
            alerts.add("nontext_region_unreadable")
        elif region.page:
            for s in doc.segments:
                if s.page == region.page:
                    blocked[s.segment_id].add("unreadable_page")
        else:
            fatal = fatal or "unknown_region"
    raw_values = defaultdict(set)
    for f in doc.critical_fields or ():
        seg = segments[f.segment_id]
        raw = compact(f.raw_value)
        if not f.scope:
            raw_values[f.kind].add(raw)
        if not raw or not re.search((r"(?<!\d)" if raw[0].isdigit() else "") + re.escape(raw)
                                    + (r"(?!\d)" if raw[-1].isdigit() else ""), compact(seg.text)):
            blocked[f.segment_id].add("value_mismatch")
        elif f.verification_status == "single":
            alerts.add("single_read_only")
        elif f.verification_status not in ("confirmed", "verified"):
            blocked[f.segment_id].add("unverified_value")
    if any(len(v)>1 for v in raw_values.values()):
        alerts.add("multiple_values_review_scope")
    for sid in conflict_ids(doc):
        blocked[sid].add("conflicting_values")
    for s in doc.segments:
        if masked_value(s.text) or masked_value(s.heading):
            blocked[s.segment_id].add("unreadable_value")
    if doc.status == "needs_confirmation" and not (blocked or doc.unreadable_regions):
        fatal = fatal or "unknown_uncertainty"
    for s in doc.segments:
        if unsafe(s.heading+" "+s.text):
            blocked[s.segment_id].add("untrusted_or_private")
    # A scope may cross pages. Propagate a hold across the connected group,
    # including segments that belong to multiple scopes. Never infer a scope from a label.
    members = defaultdict(set)
    scopes = defaultdict(set)
    for f in doc.critical_fields or ():
        if f.scope:
            members[f.scope].add(f.segment_id)
            scopes[f.segment_id].add(f.scope)
    pending = list(blocked)
    while pending:
        for scope in scopes[pending.pop()]:
            for sid in members.pop(scope, ()):
                if sid not in blocked:
                    blocked[sid].add("dependent_scope")
                    pending.append(sid)
    if fatal:
        alerts.add(fatal)
        for sid in segments:
            blocked[sid].add(fatal)
    rows, omitted = [], []
    for s in sorted(doc.segments, key=lambda x:x.page):
        spans = [(0,s.text)]
        if s.segment_id in blocked:
            reasons = sorted(blocked[s.segment_id])
            spans = [] if fatal else _safe_lines(s, blocked[s.segment_id], doc.critical_fields or ())
            omitted.append(dict(segment_id=s.segment_id, page=s.page, reasons=reasons,
                                partial=bool(spans)))
            alerts.update(reasons)
        for start, text in spans:
            # Keep A's identifiers and source offsets local to this upload.
            key = (upload, s.segment_id, start)
            eid = "captured:" + sha256(repr(key).encode()).hexdigest()[:32]
            rows.append(dict(evidence_id=eid, source_type="captured", page=s.page,
                             segment_id=s.segment_id, section=s.heading, text=text,
                             start=start, end=start+len(text)))
    return rows, omitted, sorted(alerts), fatal
