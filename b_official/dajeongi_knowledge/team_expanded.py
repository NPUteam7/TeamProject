"""B official retrieval, optional isolated expansion. No transport or delivery decision."""
from copy import deepcopy
from datetime import date
from hashlib import sha256
import json
from math import sqrt
from pathlib import Path

from dajeongi_knowledge.team_official import (BASELINE, BM25, DOMAINS, Vector, hints, permitted_question, unsafe)
from dajeongi_knowledge.team_changes import _metadata, period
from dajeongi_knowledge.generation_eval import wire

PIN = "70b4168e9ef326bfb4c49d7f1b339d312aa1f3c5314761b9ac168c547c737d85"
PROFILE = "official-expansion-4.4-dev"


def permitted(card, on, *, local=False):
    # Missing dates stay unknown. Reference years represent this edition, not a law change.
    if card["scope"]=="historical" or (not local and card["scope"].endswith("대상 한정")):
        return False
    if card["reference_year"] and int(card["reference_year"]) != on.year:
        return False
    return period(card["effective_from"],None,on) != "scheduled"


def unit(v):
    norm=sqrt(sum(x*x for x in v))
    return [x/norm for x in v]


def dense_rank(vectors, q, allowed):
    x=unit(q)
    scores={k:sum(a*b for a,b in zip(x,vectors[k])) for k in allowed}
    return sorted(scores,key=lambda k:(-scores[k],k))


class Index:
    """Immutable source snapshot. New document vectors must be verified by the caller."""
    def __init__(self, path, *, vectors=None):
        raw=Path(path).read_bytes()
        if sha256(raw).hexdigest()!=PIN:
            raise ValueError("snapshot mismatch")
        pack=json.loads(raw)
        self._cards=pack["cards"]
        self._catalog=pack["catalog"]
        self._vectors=None
        if vectors is not None:
            self._vectors={}
            if set(vectors)!=set(self._cards):
                raise ValueError("incomplete vectors")
            for k,c in self._cards.items():
                if type(vectors[k]) is not Vector:
                    raise TypeError("checked vector required")
                vectors[k].check(BASELINE,"live","document",c["embedding_text"])
                self._vectors[k]=unit(vectors[k].values)

    def _search(self,q,domain,pos,on,current,rights,authorize,embed_once,local):
        allowed={k for k,c in self._cards.items() if c["domain"]==domain and permitted(c,on,local=local)
                 and period(c["effective_from"],self._catalog["cards"][k]["effective_to"],on)!="former"
                 and rights(k) is True}
        if not allowed:
            return [],"unavailable"
        if self._vectors is None:
            rank=BM25({k:self._cards[k]["embedding_text"] for k in allowed}).rank(q)
        else:
            body=dict(model=BASELINE.model,input=[q])
            row=dict(number=pos,domain=domain,clause=q,sha256=sha256(wire(body)).hexdigest())
            if authorize(row) is not True:
                return [],"not_authorized"
            if current() is not True:
                raise PermissionError("stale clause")
            v=embed_once(body)
            if type(v) is not Vector:
                raise ValueError("checked vector required")
            v.check(BASELINE,"live","query",q)
            rank=dense_rank(self._vectors,v.values,allowed)
        chosen=rank[:3]
        links={j for k in chosen for j in self._cards[k]["related"] if j in allowed}
        rows=[]
        for k in chosen+sorted(links-set(chosen)):
            r=deepcopy(self._cards[k])
            for name in ("embedding_text","original_vector","tier"):
                r.pop(name)
            r["linked"]=k not in chosen
            r["related"]=[i for i in r["related"] if i in allowed]
            r["change_meta"]=_metadata(r,self._catalog,on)
            rows.append(r)
        return rows,"candidates" if rows else "no_match"


def lookup(clauses, *, as_of, current, index, rights, authorize=None, embed_once=None, local=False):
    """Server grants local scope only when the locality is specifically applicable."""
    if not isinstance(clauses,list) or not clauses or type(as_of) is not date or type(local) is not bool:
        raise ValueError("clauses, date and scope required")
    if current() is not True or type(index) is not Index or not callable(rights):
        raise PermissionError("verified snapshot and server grants required")
    dense=index._vectors is not None
    if dense and not (callable(authorize) and callable(embed_once)):
        raise PermissionError("dense requires client and authorization")
    if not dense and (authorize is not None or embed_once is not None):
        raise ValueError("lexical mode is offline")
    for domain,q in clauses:
        if domain not in DOMAINS or type(q) is not str or not q.strip() or len(q.encode())>4096:
            raise ValueError("invalid clause")
    results, cards, cache = [], {}, {}
    for pos,(domain,q) in enumerate(clauses,1):
        clean, denied = permitted_question(q)
        if denied or not clean or unsafe(q) or "@" in q or "://" in q:
            results.append(dict(number=pos,status="restricted",ids=[],items=[]))
            continue
        if current() is not True:
            raise PermissionError("stale request")
        key = (domain,q)
        if key not in cache:
            cache[key] = index._search(q,domain,pos,as_of,current,rights,authorize,embed_once,local)
        rows,trace = cache[key]
        scoped = [dict(r,text=r["content"],parts=[dict(p,passage=p["quote"]) for p in r["parts"]]+[dict(passage=r["content"])]) for r in rows]
        checks = hints.checks(hints.requests(q,False,True,connected=True),scoped,"candidates",False,[])
        items = [dict(kind=c["item"],state=c["state"],rule=c["rule"],refs=c["refs"],
                      clause=c["text"]) for c in checks]
        use = bool(rows and any(c["rule"]=="verify" for c in items))
        if use:
            cards.update((r["evidence_id"],r) for r in rows)
        results.append(dict(number=pos,domain=domain,lookup=trace,items=items,
                            status="review" if use else "check_needed",
                            ids=[r["evidence_id"] for r in rows] if use else []))
    if any(rights(k) is not True for k in cards):
        raise PermissionError("rights revoked")
    if current() is not True:
        raise PermissionError("stale result")
    count = sum(r["status"]=="review" for r in results)
    partial = count<len(results) or any(i["rule"]=="withhold" for r in results for i in r["items"])
    return dict(version=PROFILE, change_schema="notice-changes-1",engine="dense" if dense else "bm25-local",
                status="check_needed" if not count else "partial_review" if partial else "review",
                clauses=results,evidence=list(cards.values()),freshness="check_applicability",
                generation_authorized=False,delivery_authorized=False)


def highlights(result, final_claims, *, index, on, recent_days=None, current):
    """C supplies only final approved claims and their confirmed change-level links."""
    if current() is not True:
        raise PermissionError("stale answer")
    if recent_days is None:
        return []
    if type(recent_days) is not int or recent_days < 0:
        raise ValueError("invalid window")
    catalog = index._catalog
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
