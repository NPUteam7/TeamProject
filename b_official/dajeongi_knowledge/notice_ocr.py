"""Provisional, local A sample adapter. No change to the common ParsedDocument."""
from dataclasses import dataclass
from hashlib import sha256
import re
from typing import Literal

from pydantic import Field
from dajeongi_knowledge.generation_eval import wire
from dajeongi_knowledge.notice_policy import Input, ParsedDocument, Positive, Text, compact, masked_value, unsafe


class Row(Input):
    id: Text
    page: Positive
    section: Text
    type: Text
    applies_to: list[Text]
    data: dict[Text, Text | int] = Field(default_factory=dict)
    text: Text
    status: Literal["ok", "unclear"]
    scope_id: Text | None = None
    reading_order: Positive | None = None
    table_row: Positive | None = None
    columns: dict[Text, Positive] = Field(default_factory=dict)
    units: dict[Text, Text] = Field(default_factory=dict)


class Proposal(Input):
    document_type: Text
    title: Text | None = None
    page_count: Positive
    doc_year: int | None = Field(default=None, ge=1900, le=2100)
    segments: list[Row] = Field(min_length=1)


class Converted(ParsedDocument):
    original: Proposal


def _values_match(row):
    # A mechanical consistency check, not a guarantee of correct units or attribution.
    if (set(row.units)-row.data.keys() or set(row.columns)-row.data.keys()
            or len(set(row.columns.values()))!=len(row.columns)):
        return False
    if not row.data:
        return row.type != "table"
    def norm(s):
        return re.sub(r"(?<=\d),(?=\d)", "", compact(str(s)))
    text = norm(row.text)
    values = [norm(v) for v in row.data.values()]
    for k,unit in row.units.items():
        val = norm(row.data[k])
        expected = val if val.endswith(norm(unit)) else val+norm(unit)
        if not re.search(r"(?<![0-9.])" + re.escape(expected), text):
            return False
    def numbers(s):
        return sorted(re.findall(r"\d+(?:\.\d+)?", s))
    return all(v in text for v in values) and numbers(text)==numbers(" ".join(values))


def convert(payload, session_id, document_id):
    original = Proposal.model_validate(payload)
    if unsafe(original.document_type) or unsafe(original.title or ""):
        raise ValueError("unsafe title")
    blocked = set()
    rows = []
    ordered = list(original.segments)
    if any(s.reading_order is not None for s in ordered):
        keys = {(s.page,s.reading_order) for s in ordered}
        if len(keys)!=len(ordered) or any(s.reading_order is None for s in ordered):
            raise ValueError("ambiguous reading order")
        ordered.sort(key=lambda s:(s.page,s.reading_order))
    for s in ordered:
        targets = " · ".join(s.applies_to) or "미확인"
        heading = f"{s.section} [적용 대상 {targets}]"
        if original.doc_year:
            heading += f" [문서 연도 {original.doc_year}]"
        if (s.status=="unclear" or not _values_match(s) or unsafe(heading+" "+s.text)
                or masked_value(s.text) or masked_value(heading)):
            blocked.add(s.id)
        rows.append(dict(segment_id=s.id, page=s.page, heading=heading, text=s.text))
    # If A omits a scope, keep the section together rather than stripping a condition.
    def group(row):
        return ("scope",row.scope_id) if row.scope_id else ("section",compact(row.section))
    groups = {group(s) for s in original.segments if s.id in blocked}
    blocked.update(s.id for s in original.segments if group(s) in groups)
    return Converted(session_id=session_id, document_id=document_id,
                     document_type=original.document_type, page_count=original.page_count,
                     status="needs_confirmation" if blocked else "ready", segments=rows,
                     unreadable_regions=[dict(segment_id=i,kind="ocr_or_table_check") for i in sorted(blocked)],
                     original=original)


def annotate(doc, packet):
    packet["warnings"].append("ocr_not_semantically_verified")
    packet["doc_year"] = doc.original.doc_year
    packet["audience"] = "conditional_only"
    packet["audience_groups"] = dict(common=[],conditional=[],unknown=[])
    by_id = {r.id:r for r in doc.original.segments}
    for eid,source in packet["sources"].items():
        if source.get("source_type")=="official":
            continue
        row = by_id[source["segment_id"]]
        audience = ("unknown" if not row.applies_to else
                    "common" if row.applies_to==["전체"] else "conditional")
        packet["audience_groups"][audience].append(eid)
        source.update(title=doc.original.title or doc.document_type, reading_order=row.reading_order,
                      table_row=row.table_row, columns=row.columns, units=row.units,
                      scope_id=row.scope_id)
        source.update(source_type="captured",section=row.section, applies_to=row.applies_to, doc_year=doc.original.doc_year,
                      ocr_status=row.status, semantic_verified=False, input_type=row.type,
                      text_origin="reconstructed" if row.data else "ocr_text",
                      verbatim_quote=None if row.data else row.text)
        if row.data:
            source["derived_text"] = source["quote"]
            source["quote"] = ""
    if packet["status"]=="ok":
        packet["status"]="partial"

@dataclass(frozen=True)
class ReleaseCheck:
    """Trusted C obtains all three decisions independently for this exact turn."""
    fingerprint: str
    privacy_reviewed: bool
    external_authorized: bool
    scope_verified: bool


def fingerprint(ticket, doc, body):
    return sha256(wire(dict(request=ticket.request_id,session=ticket.session_id,
                            document=ticket.document_id,original=doc.original.model_dump(),
                            body=body))).hexdigest()


def permitted(grant, pin):
    return (type(grant) is ReleaseCheck and grant.fingerprint==pin
            and grant.privacy_reviewed is True and grant.external_authorized is True
            and grant.scope_verified is True)
