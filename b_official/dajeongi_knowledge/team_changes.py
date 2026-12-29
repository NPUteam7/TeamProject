"""Optional B/C change metadata. Never grants permission to generate or publish."""
from datetime import date
from hashlib import sha256
import json

from dajeongi_knowledge import team_official as base

PIN = "e799a52ec5d4f2c8c063c03251617541223d451a69a9ca7fd270fb27cf575e19"


def _catalog():
    raw = (base.ROOT/"artifacts/official_changes_v1/metadata.json").read_bytes()
    if sha256(raw).hexdigest() != PIN:
        raise ValueError("change metadata mismatch")
    return json.loads(raw)


def period(start, end, on):
    """Snapshot status only. end is the last inclusive day."""
    if type(on) is not date:
        raise TypeError("provide a Korean calendar date")
    if end and on > date.fromisoformat(end):
        return "former"
    if not start:
        return "unknown"
    return "scheduled" if on < date.fromisoformat(start) else "current"


def _metadata(card, catalog, on):
    record = catalog["cards"].get(card["evidence_id"])
    if (not record or card["source_type"] != "official" or record["sha256"] != card["sha256"]
            or record["quote_hash"] != sha256(card["quote"].encode()).hexdigest()
            or record["effective_from"] != card["effective_from"]):
        raise ValueError("unbound source")
    changes = []
    for event_id in record["change_ids"]:
        event = catalog["events"][event_id]
        changes.append(dict(event, change_id=event_id,
                            status=period(event["effective_from"],event["effective_to"],on)))
    return dict(as_of=on.isoformat(),version_status=period(record["effective_from"],record["effective_to"],on),
                published_at=record["published_at"],checked_at=record["checked_at"],
                collected_at=record["collected_at"],effective_to=record["effective_to"],changes=changes)


def lookup(clauses, *, as_of, current, **kwargs):
    """Same query, ranking, grants and evidence IDs as v1. Local metadata only."""
    result = base.lookup(clauses,current=current,**kwargs)
    catalog = _catalog()
    for card in result["evidence"]:
        card["change_meta"] = _metadata(card,catalog,as_of)
    if current() is not True:
        raise PermissionError("stale request")
    return dict(result,change_schema="notice-changes-1")


def highlights(result, final_claims, *, on, recent_days=None, current):
    """C supplies only final approved claims and their confirmed change-level links."""
    if current() is not True:
        raise PermissionError("stale answer")
    if recent_days is None:
        return []
    if type(recent_days) is not int or recent_days < 0:
        raise ValueError("invalid window")
    catalog = _catalog()
    cards = {r["evidence_id"]:r for r in result["evidence"]}
    notices = {}
    for claim in final_claims:
        if claim.get("status") != "accepted" or not claim.get("claim_id"):
            continue
        for link in claim.get("change_uses",[]):
            key, event_id = link["evidence_id"],link["change_id"]
            if key not in cards or key not in claim["evidence_ids"]:
                continue
            meta = _metadata(cards[key],catalog,on)
            if meta != cards[key].get("change_meta"):
                continue
            for event in meta["changes"]:
                if event["change_id"] != event_id or event["status"] != "current":
                    continue
                age = (on-date.fromisoformat(event["effective_from"])).days
                if not 0 <= age < recent_days:
                    continue
                item = notices.setdefault(event_id,dict(event,uses=[]))
                ref = dict(claim_id=claim["claim_id"],evidence_id=key)
                if ref not in item["uses"]:
                    item["uses"].append(ref)
    if current() is not True:
        raise PermissionError("stale answer")
    return list(notices.values())
