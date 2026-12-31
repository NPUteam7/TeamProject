"""Provisional B/C review aid. Never delivers text or infers semantic support."""
from dajeongi_knowledge.generation_eval import Draft

MESSAGES = {
    "insufficient": "지금 확인한 자료만으로는 이 부분을 알기 어려워요. 안내 기관에 확인해 주세요.",
    "restricted": "이 요청은 여기서 안내해 드릴 수 없어요.",
    "technical": "안내를 준비하는 중에 문제가 생겼어요. 잠시 뒤 다시 시도해 주세요.",
    "unreadable": "글자가 선명하게 보이도록 안내문을 다시 찍어 주세요.",
    "conflict": "서로 다른 내용이 있어요. 원문을 다시 확인해 주세요.",
    "review": "이 부분은 근거를 더 확인해야 해요.",
}


def handoff(hand, draft=None, *, reviewed=(), background=(), documented=(),
            incomplete=(), technical=False):
    """After structural validation. C supplies independent, request-local review decisions.

    reviewed = 1-based claim positions checked for support and safe wording.
    Other sets contain item numbers. No raw text is returned, even on error.
    """
    def event(item, reason, positions=()):
        return dict(item=item, reason=reason, claim_positions=list(positions),
                    local_notice=MESSAGES.get(reason))

    warnings = set(hand.get("warnings", ()))
    if technical or hand.get("status") == "error":
        return [event(None, "technical")]
    if warnings & {"needs_confirmation", "needs_recapture"} or hand.get("status") == "needs_recapture":
        return [event(None, "unreadable")]
    if "conflicting_values" in warnings:
        return [event(None, "conflict")]

    checks = hand["item_checks"]
    items = {i["request_id"]: i for i in checks}
    if not checks and hand.get("task") == "summary":
        items[0] = dict(rule="verify", source="captured")
    if any(type(n) is not int for n in items) or len(items) < len(checks):
        raise ValueError("invalid items")

    def restriction(i):
        if i.get("source") == "restricted" or i.get("state") == "restricted":
            return "restricted"
        if i["rule"] != "verify":
            return "insufficient" if i.get("state") == "not_found" else "restricted"
        return None

    if hand["allow_answer"] is not True:
        return [event(n, restriction(i) or "insufficient") for n, i in items.items()] or [
            event(None, "insufficient")]
    if draft is None:
        return [event(None, "technical")]

    result = Draft.model_validate(draft)
    claims = dict(enumerate(result.claims, 1))
    held = set(result.held)
    answered = {c.item for c in result.claims}
    approved, bg, explicit, partial = map(set, (reviewed, background, documented, incomplete))
    if (held & answered or held | answered != items.keys() or len(held) != len(result.held)
            or not bg <= held or not (explicit | partial) <= answered
            or not approved <= claims.keys()
            or any(type(n) is not int for n in approved | bg | explicit | partial)):
        raise ValueError("review scope")
    sources = {e["evidence_id"]: e["source_type"] for e in hand["evidence"]}
    for c in claims.values():
        i = items[c.item]
        if (restriction(i) or len(c.ids) != len(set(c.ids))
                or any(sources.get(k) != i["source"] for k in c.ids)):
            raise ValueError("claim boundary")
    events = []
    for n, i in items.items():
        positions = [p for p, c in claims.items() if c.item == n]
        keep = [p for p in positions if p in approved]
        reason = restriction(i)
        if not reason:
            if n in held:
                reason = "background" if n in bg else "insufficient"
            elif len(keep) != len(positions):
                reason = "review"
            elif n in partial:
                reason = "insufficient"
            else:
                reason = "documented_limit" if n in explicit else "supported"
        events.append(event(n, reason, keep))
    return events
