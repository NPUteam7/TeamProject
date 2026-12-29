"""Captured by default, optional preview or two-phase development lookup. C owns authorization, model I/O and release."""
from copy import deepcopy
from dataclasses import dataclass
import re
from threading import RLock
from uuid import uuid4
from urllib.parse import urlsplit

from dajeongi_knowledge import answer_verifier as verifier
from dajeongi_knowledge import item_support, notice_ocr, answer_policy as policy
from dajeongi_knowledge.adaptive import POLICY, permitted_question
from dajeongi_knowledge.gate3d_handoff import MESSAGES, handoff
from dajeongi_knowledge.generation_eval import Draft, InvalidDraft, MODELS, prepare, validate, wire
from dajeongi_knowledge.notice_policy import ParsedDocument, inspect_document, unsafe


# Service-only held semantics. Do not change the historical experiment prompts.
SERVICE_POLICY = (*POLICY[:5],
    "근거가 확인 불가라고 명시하면 그 한계와 확인 방법을 근거와 함께 안내한다. "
    "뒷받침할 근거가 없는 요청은 held에만 넣는다. 질문의 전제를 문서 사실로 간주하지 않는다.",
    *POLICY[6:])
NUMBER = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?\s*(?:만원|천원|개월|시간|년|월|일|시|분|원|층|장|부|명|회|%|개)?")
REVIEW = {
    "partial": "일부 내용을 확인하지 못했어요. 표시된 부분을 원문과 대조해 주세요.",
    "budget": "한 번에 전체 내용을 확인하기 어려워요. 안내문 원본을 확인해 주세요.",
    "uncertain": "일부 글자나 값이 분명하지 않아요. 해당 부분을 확인하거나 다시 찍어 주세요.",
    **MESSAGES,
}


@dataclass(frozen=True)
class Ticket:
    session_id: str
    document_id: str
    handle: str
    request_id: str


@dataclass
class _Current:
    ticket: Ticket
    doc: ParsedDocument
    hand: dict
    body: dict | None
    packet: dict
    draft: dict | None = None
    review: dict | None = None
    issued: bool = False
    search: object | None = None
    answer_issued: bool = False
    verifying: bool = False
    verification: tuple | None = None


def _questions(question):
    if unsafe(question):
        return [("restricted", "unsafe_request", "")]
    allowed, denied = permitted_question(question)
    specs = []
    if allowed:
        for part, _ in item_support.intents(allowed):
            if item_support.EXPLICIT.search(part):
                specs.append(("restricted", "official_disabled", ""))
            else:
                specs.extend(item_support.requests(part, True, False))
    specs.extend(("restricted", reason, "") for _, reason in denied)
    return specs or [("restricted", "out_of_scope", "")]


def _checks(specs, rows, blocked):
    checks = item_support.checks(specs, rows, "full_context", blocked, [])
    # A lexical miss cannot prove absence. No fallback for empty or forbidden scopes.
    for check in checks:
        if rows and not blocked and check["source"] == "captured" and check["state"] == "not_found":
            check.update(state="unclear", rule="verify")
    return checks


def _assemble(doc, ticket, question, context_tokens, reserve, provenance, preview=None):
    rows, omitted, alerts, fatal = inspect_document(doc, ticket.handle)
    task = "summary" if question is None else "qa"
    traces, hits = [], []
    if preview is not None and question and rows and not fatal:
        from dajeongi_knowledge.notice_official import supplement
        checks, hits, traces = supplement(preview, doc, question, rows)
    else:
        checks = _checks(_questions(question) if question else [], rows, bool(fatal))
    official = any(t["source"]=="official" for t in traces)
    if official:
        from dajeongi_knowledge.notice_official import official_rows
        if not any(c["source"]=="captured" and c["rule"]=="verify" for c in checks):
            already = {o["segment_id"] for o in omitted}
            omitted.extend(dict(segment_id=s.segment_id, page=s.page, reasons=["official_only"],
                                partial=False) for s in doc.segments if s.segment_id not in already)
            for o in omitted:
                o["partial"] = False
            rows = []
        supplemental = official_rows(hits)
        alerts = alerts + ["official_preview_only","freshness_unverified"]
    else:
        supplemental = []
    reason = None
    if fatal == "recognition_error":
        reason = "technical"
    elif fatal or (not rows and not supplemental and not official):
        reason = "conflict" if not fatal and "conflicting_values" in alerts else "unreadable"
    elif checks and not any(c["rule"] == "verify" for c in checks):
        reason = "insufficient" if official else "restricted"
    safe = [{k:r[k] for k in ("source_type", "evidence_id", "section", "text")} for r in rows + supplemental]
    hand = dict(allow_answer=not reason, task=task, item_checks=checks, policy=SERVICE_POLICY,
                status="partial" if alerts else "ok", warnings=alerts,
                evidence=safe if not reason else [], excluded_ids=[])
    budget = dict(context=context_tokens, template_reserve=reserve, output=2048,
                  method="utf8_wire_bytes_plus_reserves", input_estimate=None)
    body = None
    while not reason:
        body, _ = prepare(hand, MODELS[0])
        body.update(chat_template_kwargs={"enable_thinking":False}, response_format={
            "type":"json_schema", "json_schema":{"name":"dajeongi-draft", "schema":Draft.model_json_schema()}})
        budget["input_estimate"] = len(wire(body))
        if budget["input_estimate"] + reserve + body["max_tokens"] <= context_tokens:
            break
        if rows and supplemental:
            # Protect the complete notice. Do not silently truncate official conditions.
            budget["combined_estimate"] = budget["input_estimate"]
            alerts.append("official_budget")
            supplemental = []
            hand["evidence"] = [e for e in safe if e["source_type"]=="captured"]
            for c in checks:
                if c["source"]=="official":
                    c.update(state="not_found",rule="withhold",refs=[],candidate_ids=[])
            continue
        reason = "budget"
        body = None
    if reason:
        by_id = {o["segment_id"]:o for o in omitted}
        for row in rows:
            sid = row["segment_id"]
            item = by_id.setdefault(sid, dict(segment_id=sid, page=row["page"], reasons=[]))
            if reason not in item["reasons"]:
                item["reasons"].append(reason)
            item["partial"] = False
        omitted = list(by_id.values())
        rows, supplemental = [], []
        hand.update(allow_answer=False, evidence=[], status="insufficient_evidence")
    notices = []
    if reason:
        notices.append(REVIEW[reason])
    if "conflicting_values" in alerts and REVIEW["conflict"] not in notices:
        notices.append(REVIEW["conflict"])
    if any(o["reasons"] != ["official_only"] for o in omitted) and not reason:
        notices.append(REVIEW["uncertain"] if set(alerts)-{"untrusted_or_private"} else REVIEW["partial"])
    if "multiple_values_review_scope" in alerts:
        notices.append("항목마다 적용 조건이 다를 수 있어요. 해당하는 기준을 확인해 주세요.")
    if "single_read_only" in alerts:
        notices.append("한 번 읽은 값이 있어요. 중요한 숫자는 원문과 맞춰 주세요.")
    if "nontext_region_unreadable" in alerts:
        notices.append(REVIEW["partial"])
    restricted = any(c["rule"] == "withhold" for c in checks)
    if restricted and not reason and any(c["source"] == "restricted" for c in checks):
        notices.append(REVIEW["restricted"])
    agency, url = provenance
    packet = dict(task=task, status=reason or ("partial" if alerts or restricted else "ok"),
                  allow_answer=body is not None, answerability="unverified", approved=False,
                  generation_input=body, item_checks=checks, warnings=alerts, local_notices=notices,
                  field_review=[dict(segment_id=f.segment_id, field_index=i,
                                     verification=f.verification_status if f.verification_status
                                     in ("confirmed", "verified", "single") else "unknown")
                                for i,f in enumerate(doc.critical_fields or ())],
                  route="full_context" if body else "withheld", official_search=False,
                  coverage=dict(total=len(doc.segments), delivered=len({r["segment_id"] for r in rows}),
                                span_count=len(rows), partial_segments=sum(o["partial"] for o in omitted),
                                excluded=omitted,
                                input_complete=bool(body) and not omitted and not doc.unreadable_regions),
                  budget=budget, sources={r["evidence_id"]:dict(
                      title=doc.document_type, page=r["page"], segment_id=r["segment_id"],
                      section=r["section"], quote=r["text"], agency=agency, url=url,
                      start=r["start"], end=r["end"]) for r in rows})
    if preview is not None:
        packet.update(route_details=traces, official_search=any(t["executed"] for t in traces),
                      mode="mock", external_transfer_allowed=False)
    if official:
        packet["official_replay"] = any(t.get("rank_replayed") for t in traces)
        packet["sources"].update({r["evidence_id"]:r["origin"] for r in supplemental})
        packet["route"] = ("dual" if rows and supplemental else "full_context" if rows else "official") if body else "withheld"
        if "official_budget" in alerts:
            packet["local_notices"].append("입력 한도 때문에 일반 자료를 함께 확인하지 못했어요.")
        packet["local_notices"].append("공식 자료는 일반 안내이며 최신 적용 여부와 개인별 조건을 따로 확인해야 해요.")
        for c in checks:
            if c["source"]=="official" and c["rule"]=="withhold":
                packet["local_notices"].append(f'안내 항목 {c["request_id"]}번은 공식 근거를 확인하지 못했어요.')
    if isinstance(doc, notice_ocr.Converted):
        notice_ocr.annotate(doc, packet)
        if preview is None and body:
            packet["ocr_fingerprint"] = notice_ocr.fingerprint(ticket, doc, body)
    if preview is not None or isinstance(doc, notice_ocr.Converted):
        # Never let the existing live consumer mistake a local dry run for sendable input.
        packet.update(allow_preview=body is not None, preview_input=body, generation_input=None,
                      external_transfer_allowed=False, allow_answer=False, mode="mock")
    return _Current(ticket, doc, hand, body, packet)


def _numbers(text):
    return {re.sub(r"[,\s]", "", n) for n in NUMBER.findall(text)}


def _inspect(cur, reply):
    """Prepare review material only. No text here is approved for display or speech."""
    try:
        if not isinstance(reply, dict) or not isinstance(reply.get("choices"), list):
            raise InvalidDraft("response_shape")
        for choice in reply["choices"]:
            msg = choice.get("message") if isinstance(choice, dict) else None
            if not isinstance(msg, dict) or msg.get("tool_calls") or msg.get("refusal"):
                raise InvalidDraft("response_shape")
        draft = validate(reply, cur.body)["draft"]
        allowed = {c["request_id"]:set(c["candidate_ids"]) for c in cur.hand["item_checks"]
                   if "candidate_ids" in c}
        if any(c["item"] in allowed and not set(c["ids"]) <= allowed[c["item"]] for c in draft["claims"]):
            raise InvalidDraft("wrong_scope")
        if any(unsafe(c["text"]) or re.search(r"<\/?think|<\|channel|https?://", c["text"], re.I)
               for c in draft["claims"]):
            raise InvalidDraft("untrusted_output")
    except InvalidDraft as err:
        return dict(approved=False, state="technical", error=str(err),
                    events=handoff(cur.hand, technical=True))
    sources = cur.packet["sources"]
    cited = set()
    claims = []
    for pos, c in enumerate(draft["claims"], 1):
        cited.update(c["ids"])
        references = [sources[k] for k in c["ids"]]
        tokens = set().union(*(_numbers(s.get("derived_text",s["quote"])) for s in references))
        if cur.answer_issued:
            for s in references:
                tokens.update(_numbers(policy.period(s)))
        claims.append(dict(position=pos, **c, references=references,
                           number_mismatch=bool(_numbers(c["text"])-tokens)))
    cur.draft = draft
    return dict(approved=False, state="unverified", claims=claims, held=draft["held"],
                uncited=[k for k in sources if k not in cited], events=handoff(cur.hand, draft))


class NoticeService:
    """Single worker. One active upload and one outstanding turn per authorized session."""
    def __init__(self, authorize, *, context_tokens, template_reserve=512, provenance=None, official_preview=None,
                 authorize_ocr=None, official_index=None, authorize_query=None,
                 authorize_answer=None, decide_item=None, excerpt_filter=None,
                 authorize_verification=None, verification_transport=None):
        if not callable(authorize) or any(type(n) is not int or n <= 0
                                          for n in (context_tokens, template_reserve)):
            raise ValueError("authorization and token budget required")
        if official_preview is not None:
            from dajeongi_knowledge.notice_official import OfficialPreview
            if type(official_preview) is not OfficialPreview:
                raise TypeError("only the local mock is supported")
        if official_index is not None:
            from dajeongi_knowledge.official_index import DevelopmentIndex
            if type(official_index) is not DevelopmentIndex or official_preview is not None:
                raise TypeError("choose one search path")
        self._authorize_answer = authorize_answer
        self._decide = decide_item
        self._verify_grant = authorize_verification
        self._verify_transport = verification_transport
        self._excerpt_filter = excerpt_filter
        self._search = official_index
        self._authorize_query = authorize_query
        self._preview = official_preview
        self._authorize_ocr = authorize_ocr
        self._authorize = authorize
        self._provenance = provenance
        self._context = context_tokens
        self._reserve = template_reserve
        self._lock = RLock()
        self._sessions = {}

    def _access(self, actor, sid, did):
        if (not all(isinstance(x, str) and x.strip() for x in (actor, sid, did))
                or self._authorize(actor, sid, did) is not True):
            raise PermissionError("access denied")

    def _current(self, actor, ticket):
        self._access(actor, ticket.session_id, ticket.document_id)
        cur = self._sessions.get(ticket.session_id)
        if cur is None or cur.ticket != ticket:
            raise PermissionError("stale or invalid request")
        return cur

    def _start(self, doc, handle, question):
        ticket = Ticket(doc.session_id, doc.document_id, handle, uuid4().hex)
        # Only C's verified upload registry may supply these optional display fields.
        agency, url = self._provenance(ticket) if self._provenance else (None, None)
        if agency is not None and (not isinstance(agency, str) or not agency.strip()):
            raise ValueError("invalid source agency")
        if url is not None:
            parts = urlsplit(url)
            if parts.scheme != "https" or not parts.hostname or parts.username is not None:
                raise ValueError("invalid source URL")
        cur = _assemble(doc, ticket, question, self._context, self._reserve, (agency, url), self._preview)
        self._sessions[ticket.session_id] = cur
        return ticket, deepcopy(cur.packet)

    def upload(self, actor, session_id, document_id, parsed):
        """Call when A has finished. Return the automatic summary turn, without a question."""
        with self._lock:
            self._access(actor, session_id, document_id)
            if not isinstance(parsed, dict):
                raise TypeError("expected a ParsedDocument mapping")
            doc = ParsedDocument.model_validate(deepcopy(parsed))
            if (doc.session_id, doc.document_id) != (session_id, document_id):
                raise PermissionError("wrong document")
            return self._start(doc, uuid4().hex, None)

    def upload_ocr(self, actor, session_id, document_id, proposal):
        """Provisional preview. Only issue_ocr may release a checked turn to C."""
        with self._lock:
            self._access(actor, session_id, document_id)
            # The new scan supersedes even a prior turn whose model reply is still in flight.
            self._sessions.pop(session_id, None)
            doc = notice_ocr.convert(deepcopy(proposal), session_id, document_id)
            return self._start(doc, uuid4().hex, None)

    def issue_ocr(self, actor, ticket):
        """One C handoff per current turn. Never call a model here or trust OCR approval flags."""
        with self._lock:
            cur = self._current(actor, ticket)
            if (self._preview is not None or not isinstance(cur.doc, notice_ocr.Converted)
                    or cur.issued or cur.review is not None or not cur.body or cur.packet.get("retrieval_only")
                    or len({s.page for s in cur.doc.segments})!=cur.doc.page_count
                    or not callable(self._authorize_ocr)
                    or not cur.packet["coverage"]["input_complete"]
                    or cur.doc.status != "ready" or any(c["source"]!="captured"
                                                         for c in cur.hand["item_checks"])):
                raise PermissionError("not eligible for OCR transfer")
            pin = notice_ocr.fingerprint(ticket, cur.doc, cur.body)
            grant = self._authorize_ocr(actor, ticket, pin)
            if (not notice_ocr.permitted(grant,pin) or self._current(actor, ticket) is not cur
                    or cur.issued or cur.review is not None):
                raise PermissionError("OCR release denied")
            cur.issued = True
            return dict(task=cur.packet["task"], generation_input=deepcopy(cur.body),
                        request_id=ticket.request_id, fingerprint=pin, approved=False)

    def prepare_search(self, actor, ticket, question):
        """Rotate the ticket before C starts I/O. Do not send a plan to a model."""
        from dajeongi_knowledge.official_index import QueryTurn
        with self._lock:
            cur = self._current(actor, ticket)
            if (self._search is None or not isinstance(cur.doc, notice_ocr.Converted)
                    or not isinstance(question, str) or not question.strip()):
                raise PermissionError("connected OCR required")
            nxt = Ticket(ticket.session_id, ticket.document_id, ticket.handle, uuid4().hex)
            turn = QueryTurn(self._search, self._excerpt_filter)
            turn.connected = self._answer_builder is policy.baseline
            proposed = _assemble(cur.doc, nxt, question.strip(), self._context, self._reserve,
                                 (None, None), turn)
            if not any(t["source"]=="official" for t in proposed.packet["route_details"]):
                # Same route as a normal OCR question. No query grant or I/O required.
                proposed.packet["mode"] = "captured_local"
                if proposed.body:
                    proposed.packet["ocr_fingerprint"] = notice_ocr.fingerprint(nxt,cur.doc,proposed.body)
                self._sessions[nxt.session_id] = proposed
                return nxt, deepcopy(proposed.packet)
            turn.question = question.strip()
            turn.blocked = (cur.doc.status!="ready" or
                            len({s.page for s in cur.doc.segments})!=cur.doc.page_count)
            packet = dict(mode="query_review", approved=False, allow_answer=False, generation_input=None,
                          external_transfer_allowed=False, queries=turn.review_rows())
            pending = _Current(nxt,cur.doc,{},None,packet)
            pending.search = turn
            self._sessions[nxt.session_id] = pending
            return nxt,deepcopy(packet)

    def issue_query(self, actor, ticket, number):
        """C must review this exact clause. No document data or session IDs in the wire body."""
        with self._lock:
            cur = self._current(actor,ticket)
            turn = cur.search
            if turn is None or not callable(self._authorize_query):
                raise PermissionError("no active query")
            row = turn.review_row(number)
            grant = self._authorize_query(actor,ticket,row["sha256"])
            if (self._current(actor,ticket) is not cur or cur.search is not turn
                    or not notice_ocr.permitted(grant,row["sha256"])):
                raise PermissionError("query not cleared")
            return turn.issue(number)

    def finish_search(self, actor, ticket, vectors):
        """Use C's checked query embeddings. Missing results are withheld, never silently retried."""
        with self._lock:
            cur = self._current(actor,ticket)
            turn = cur.search
            if turn is None:
                raise PermissionError("no pending search")
            turn.complete(vectors)
            result = _assemble(cur.doc,ticket,turn.question,self._context,self._reserve,(None,None),turn)
            packet = result.packet
            packet.update(mode="mock_index" if self._search.mock else "development_index",
                          query_count=len(turn.issued), retrieval_only=True)
            packet["warnings"] = [w for w in packet["warnings"] if w!="official_preview_only"]
            packet["warnings"].append("official_generation_not_released")
            for trace in packet["route_details"]:
                if trace.get("status")=="query_unavailable":
                    packet["local_notices"].append("일반 안내 자료를 조회하지 못했어요. 해당 기관에 확인해 주세요.")
            self._sessions[ticket.session_id] = result
            return deepcopy(packet)

    _answer_builder = staticmethod(policy.baseline)

    def _answer(self, actor, ticket):
        cur=self._current(actor,ticket)
        p=cur.packet
        if (self._preview is not None or self._search is None or self._search.mock
                or not isinstance(cur.doc,notice_ocr.Converted) or cur.doc.status!="ready"
                or p.get("mode") not in ("captured_local","development_index")
                or cur.issued or cur.review is not None or not cur.body
                or len({s.page for s in cur.doc.segments})!=cur.doc.page_count
                or any(set(x["reasons"])!={"official_only"} for x in p["coverage"]["excluded"])
                or any(x["source"]=="restricted" for x in cur.hand["item_checks"])
                or any(t.get("status")=="query_unavailable" for t in p["route_details"])):
            raise PermissionError("not eligible for combined generation")
        body,link=self._answer_builder(cur.body,dict(sources=p["sources"],checks=cur.hand["item_checks"],
                                                traces=p["route_details"]))
        if len(wire(body))+self._reserve+body["max_tokens"]>self._context:
            raise PermissionError("generation budget")
        pin=notice_ocr.fingerprint(ticket,cur.doc,body)
        return cur,body,link,pin,policy.requirements(link)

    def prepare_answer(self, actor, ticket):
        """Internal C review only. Privacy, rights and session checks still required."""
        with self._lock:
            _,body,link,pin,excerpts=self._answer(actor,ticket)
            return dict(fingerprint=pin,excerpts=excerpts,proposed=body,binding=link,
                        external_transfer_allowed=False)

    def issue_answer(self, actor, ticket):
        with self._lock:
            cur,body,link,pin,excerpts=self._answer(actor,ticket)
            if not callable(self._authorize_answer):
                raise PermissionError("missing C authority")
            grant=self._authorize_answer(actor,ticket,pin)
            if (type(grant) is not policy.AnswerGrant or grant.fingerprint!=pin
                    or grant.excerpts!=excerpts or grant.privacy_checked is not True
                    or grant.transfer_approved is not True or grant.scope_checked is not True
                    or self._current(actor,ticket) is not cur or cur.issued or cur.review is not None):
                raise PermissionError("generation not cleared")
            cur.body=body
            cur.hand["item_checks"]=link["checks"]
            cur.issued=True
            cur.answer_issued=True
            return dict(request_id=ticket.request_id,generation_input=deepcopy(body),approved=False)

    def _verification_input(self, actor, ticket):
        cur = self._current(actor, ticket)
        if not cur.issued or cur.review is None or cur.verifying or cur.verification is not None:
            raise PermissionError("no current unverified response")
        if cur.review["state"] != "unverified":
            return cur, [], {}, {}
        checks = cur.hand["item_checks"] or [
            dict(request_id=0, rule="verify", source="captured", item="summary")]
        if not cur.answer_issued:
            policy.annotate(cur.review, cur.packet, checks, ticket)
        flags = verifier.evaluate(cur.body, cur.draft, cur.packet["sources"],
                                  cur.packet["coverage"]["input_complete"])
        decisions = verifier.decisions(cur.review, flags)
        return cur, checks, flags, decisions

    def _verification_request(self, cur):
        if cur.draft is None:
            raise PermissionError("invalid generation")
        excerpts = policy.requirements(dict(sources=cur.packet["sources"]))
        if self._excerpt_filter is not None and any(
                s["source_type"] == "official" and self._excerpt_filter(k) is not True
                for k,s in cur.packet["sources"].items()):
            raise PermissionError("excerpt revoked")
        body = verifier.request(cur.body, cur.draft)
        if len(wire(body))+self._reserve+body["max_tokens"] > self._context:
            raise PermissionError("verification budget")
        return dict(proposed=body, excerpts=excerpts, external_transfer_allowed=False,
                    fingerprint=verifier.fingerprint(cur.review["review_pin"],body))

    def prepare_verification(self, actor, ticket):
        """Internal inspection only. A separate grant is required even after generation."""
        with self._lock:
            cur, _, _, _ = self._verification_input(actor,ticket)
            return self._verification_request(cur)

    def verify(self, actor, ticket, *, shadow=False):
        """Evaluate once per issued response. The optional shadow vote has no release power."""
        with self._lock:
            cur, checks, flags, decisions = self._verification_input(actor,ticket)
            if shadow:
                if not callable(self._verify_grant) or not callable(self._verify_transport):
                    raise PermissionError("separate verifier authority required")
                req = self._verification_request(cur)
                pin = req["fingerprint"]
                grant = self._verify_grant(actor,ticket,pin)
                if (type(grant) is not policy.AnswerGrant or grant.fingerprint != pin
                        or grant.excerpts != req["excerpts"] or grant.privacy_checked is not True
                        or grant.transfer_approved is not True or grant.scope_checked is not True
                        or self._current(actor,ticket) is not cur or cur.verifying or cur.verification
                        or self._verification_request(cur) != req):
                    raise PermissionError("verification denied")
            pointers = verifier.source_alternatives(cur.body, cur.packet["sources"], flags) if flags else {}
            readbacks = verifier.readbacks(cur.body, cur.draft, cur.packet["sources"], flags) if flags else {}
            cur.verifying = True
        # C's bounded I/O runs outside the service lock. Never retry, even on bad JSON.
        result = dict(local_flags=flags, pointers=pointers, readbacks=readbacks, shadow_state="disabled", calls=int(shadow),
                      semantic_approval=False)
        if shadow:
            try:
                response = self._verify_transport(ticket,deepcopy(req["proposed"]))
                result["shadow"] = verifier.parse(response, req["proposed"])
                result["shadow_supported_items"] = verifier.shadow_projection(cur.review, flags, result["shadow"])
                result["shadow_state"] = "diagnostic_only"
            except Exception:
                result["shadow_state"] = "technical"
        with self._lock:
            if self._current(actor,ticket) is not cur:
                raise PermissionError("superseded")
            cur.verification = (checks, decisions, result)
            cur.verifying = False
            return deepcopy(result)

    def presentation(self, actor, ticket):
        """The verified path never consults the legacy per-item callback."""
        with self._lock:
            cur=self._current(actor,ticket)
            if cur.verifying:
                raise PermissionError("verification pending")
            if cur.verification is not None:
                checks, votes, report = cur.verification
                proposal = verifier.present(cur.review,checks,votes,report,cur.packet["coverage"]["input_complete"])
                if self._current(actor,ticket) is not cur:
                    raise PermissionError("superseded")
                return dict(proposal,request_id=ticket.request_id)
            if not cur.answer_issued or cur.review is None:
                raise PermissionError("no reviewed answer")
            def decide(i):
                if callable(self._decide):
                    return self._decide(actor,ticket,cur.review["review_pin"],i)
            proposal=policy.present(cur.review,cur.hand["item_checks"],decide,
                                    cur.packet["coverage"]["input_complete"])
            if self._current(actor,ticket) is not cur:
                raise PermissionError("superseded")
            return dict(proposal,request_id=ticket.request_id)

    def ask(self, actor, ticket, question):
        with self._lock:
            cur = self._current(actor, ticket)
            if not isinstance(question, str) or not question.strip():
                raise ValueError("question required")
            return self._start(cur.doc, ticket.handle, question.strip())

    def review(self, actor, ticket, reply):
        """C passes one response or None on failure. Never retry or publish here."""
        with self._lock:
            cur = self._current(actor, ticket)
            if cur.review is not None:
                raise ValueError("reply already processed")
            if cur.body is None:
                raise PermissionError("generation blocked")
            cur.review = _inspect(cur, reply)
            if "preview_input" in cur.packet:
                cur.review["mode"] = ("ocr_handoff" if cur.issued else
                                      "development_review" if cur.packet.get("retrieval_only") else "mock")
                for e in cur.review["events"]:
                    if e["local_notice"] and e["item"] and cur.packet["task"]=="qa":
                        check = cur.hand["item_checks"][e["item"]-1]
                        # A clause can yield several checks. Do not echo restricted text.
                        label = {"official":"일반 안내", "captured":"촬영 안내문"}.get(check["source"],"제한 요청")
                        e["item_notice"] = f'안내 항목 {e["item"]}번. {label} 항목. {e["local_notice"]}'
            if cur.answer_issued:
                cur.review["mode"]="answer_handoff"
                policy.annotate(cur.review,cur.packet,cur.hand["item_checks"],ticket)
            cur.review["local_notices"] = cur.packet["local_notices"]
            return deepcopy(cur.review)

    def decisions(self, actor, ticket, *, reviewed=(), documented=(), incomplete=()):
        """Proposed C review by 1-based claim position, with limitations by item number."""
        with self._lock:
            cur = self._current(actor, ticket)
            if cur.answer_issued or cur.verifying or cur.verification is not None:
                raise PermissionError("use scoped presentation")
            if cur.draft is None:
                raise PermissionError("valid draft required")
            if "preview_input" in cur.packet and not cur.issued and (reviewed or documented):
                raise PermissionError("preview cannot authorize delivery")
            checked = set(reviewed)
            if any(c["number_mismatch"] and c["position"] in checked for c in cur.review["claims"]):
                raise ValueError("unmatched number in cited source")
            events = handoff(cur.hand, cur.draft, reviewed=checked, documented=documented,
                             incomplete=incomplete)
            if isinstance(cur.doc, notice_ocr.Converted) and cur.packet["task"]=="qa":
                for event in events:
                    if event["item"] and event["local_notice"]:
                        event["item_notice"] = f'안내 항목 {event["item"]}번. {event["local_notice"]}'
            return dict(approved=False, events=events, local_notices=list(cur.packet["local_notices"]),
                        check_uncited=list(cur.review["uncited"]))

    def delivery_current(self, actor, ticket, request_id):
        """C must recheck before display and every speech start. This is not approval."""
        with self._lock:
            cur = self._current(actor,ticket)
            return bool(not cur.verifying and (cur.answer_issued or cur.verification is not None)
                        and cur.review and request_id==ticket.request_id)

    def clear_session(self, actor, ticket):
        with self._lock:
            self._current(actor, ticket)
            del self._sessions[ticket.session_id]
