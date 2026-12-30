"""Optional server-side preparation for C. No generation, fallback approval or network defaults."""
from hashlib import sha256
from .support_cues import refine
from . import relevance, specificity
from copy import deepcopy
from dajeongi_knowledge import official_portable as v4
from dajeongi_knowledge.embedding import embed

b = v4.b
VERSION = "b88-4.4-base42-rc1"
COMPACT_VERSION = "b88-4.4-compact-rc4"


def batch_adapter(client, timeout=30):
    """C owns the authenticated no-retry client. embed restores order by response index."""
    def invoke(body):
        texts = body["input"]
        if body["model"] != b.BASELINE.model or not 1 <= len(texts) <= 2:
            raise PermissionError("invalid query batch")
        batch = embed(client, texts, model=b.BASELINE.model, timeout=timeout)
        return [b.Vector("live", b.BASELINE.cache_key("query", text), v)
                for text, v in zip(texts, batch.vectors, strict=True)]
    return invoke


def choose(rank, linked_by_id, hits, has_focus):
    """Predefined shortlist experiment. Retain dense head, supported lower hits and connected clauses."""
    anchors = set(hits) if has_focus else set()
    primary = [k for i,k in enumerate(rank) if i < 2 or not has_focus or k in anchors]
    extras = {v for k in primary for v in linked_by_id[k]}
    return primary + sorted(extras - set(primary))


def compact_priority(rank, related, hits, has_focus, scores):
    # Never drop the head, matched lower candidates, or permitted companions.
    # If the head scores cluster, retain v4.2.
    if not has_focus or len(rank) < 3:
        return choose(rank, related, hits, has_focus)
    a, b, c = rank[:3]
    if scores[a] - scores[b] <= scores[b] - scores[c]:
        return choose(rank, related, hits, has_focus)
    primary = [a] + [k for k in rank[1:] if k in hits]
    extras = {v for k in primary for v in related[k]}
    return primary + sorted(extras - set(primary))


def decorate(row, index, chosen, focus, query_vector, requested_year=None, compact=False, *, query="", tail=None, as_of=None):
    ids = row["ids"]
    scores = {}
    if ids:
        unit = b.unit(query_vector)
        scores = {k:sum(x*y for x,y in zip(index.vectors[k], unit)) for k in ids}
    hits = row["focus_ids"] if focus else []
    links = {k:chosen[k]["related"] for k in ids}
    shortlist = (compact_priority(row["rank"], links, hits, bool(focus), scores)
                 if compact else choose(row["rank"], links, hits, bool(focus)))
    diff = []
    if requested_year is not None:
        for k in ids:
            card = chosen[k]
            # Explicit structured year columns only. Publication dates never substitute for coverage.
            years = {int(y) for t in card.get("structured",[]) for y in t["structured"].get("years",[])}
            if years and requested_year not in years:
                diff.append(k)
    if compact and query:
        shortlist = refine(query, focus or [], row, chosen, shortlist, diff)
    uncertain = False
    if compact and query and tail:
        ranked, allowed = tail
        # RC2's rank and related set stay intact. Only selected additions enter record.
        local = {k: chosen[k] for k in ids}
        for k in ranked:
            if k not in local:
                local[k] = v4.evidence(index, k, allowed, as_of)
        invalid = set(diff)
        for k, card in local.items():
            years = {int(y) for t in card.get("structured", [])
                     for y in t["structured"].get("years", [])}
            if (requested_year is not None and years and requested_year not in years) or relevance.conflict(query, card):
                invalid.add(k)
        diff = [k for k in ids if k in invalid]
        shortlist, uncertain = relevance.select(
            query, [k for k in ranked if k not in invalid], local,
            [k for k in shortlist if k not in invalid])
        if shortlist and specificity.outside(query, max(scores.values())):
            shortlist, uncertain = [], True
        elif shortlist:
            shortlist, ambiguous = specificity.focus_packet(query, shortlist, local, strong=True)
            uncertain |= ambiguous
            # Subject and time scope remain binding. Use the same set as the Dense filter.
            if shortlist:
                extra = specificity.additions(query, {k:index.cards[k] for k in sorted(allowed)
                                                      if k not in invalid}, shortlist, row["domain"])
                for k in extra:
                    if k not in local:
                        local[k] = v4.evidence(index, k, allowed, as_of)
                    years = {int(y) for t in local[k].get("structured", [])
                             for y in t["structured"].get("years", [])}
                    if (requested_year is not None and years and requested_year not in years):
                        continue
                    if not relevance.conflict(query, local[k]):
                        shortlist.append(k)
        for k in shortlist:
            if k in ids:
                continue
            if k not in allowed or k in invalid:
                raise PermissionError("ineligible expansion")
            ids.append(k)
            scores[k] = sum(x*y for x,y in zip(index.vectors[k], unit))
            if k not in chosen:
                chosen[k] = local[k]
            else:
                chosen[k]["related"] = [v for v in chosen[k]["related"] if v in allowed]
            if focus and v4.signal(local, [k], focus)[1]:
                hits.append(k)
    highlights = [k for k in shortlist if k in hits]
    row.update(scores=scores, scope_conflict=diff, matched_ids=[k for k in highlights if k not in diff],
               review_ids=[k for k in ids if k not in highlights and k not in diff],
               priority_ids=[k for k in shortlist if k not in diff])
    if compact:
        # Expose positions only. This is cue coverage, never semantic approval.
        row["unmatched_focus_indices"] = [
            i for i, term in enumerate(focus or [])
            if not any(term in chosen[k]["section"] or term in chosen[k]["content"]
                       for k in row["priority_ids"])
        ]
    if uncertain or (ids and (not row["matched_ids"] and (focus or diff))):
        row["status"]="check_needed"


def retrieve(clauses, *, index, as_of, current, rights, authorize, embed_batch,
             authorize_batch, engine="cosine", batch_size=1, compact=False):
    """Return v4 evidence plus advisory fields. Do not infer support from the shortlist."""
    if type(compact) is not bool:
        raise ValueError("compact")
    if type(batch_size) is not int or batch_size not in (1,2):
        raise ValueError("batch size")
    if not isinstance(clauses, list) or not clauses or not all(type(x) is dict for x in clauses):
        raise ValueError("use a list of scoped clause objects")
    clauses = deepcopy(clauses)
    years = [c.pop("requested_year",None) for c in clauses]
    if any(y is not None and (type(y) is not int or not 1000 <= y <= 9999) for y in years):
        raise ValueError("year")
    opts = dict(index=index,as_of=as_of,current=current,rights=rights,engine=engine)
    approved = {}
    unique = {}
    def collect(row):
        if authorize(dict(row)) is True:
            approved[row["number"]] = dict(row)
            unique[row["sha256"]] = row["clause"]
        return False
    # Dry-run the same validation, privacy, date, region and permission checks as v4.
    v4.lookup(clauses, authorize=collect, embed_once=None, **opts)
    pending = list(unique)
    cache = {}
    for i in range(0,len(pending),batch_size):
        keys = pending[i:i+batch_size]
        texts = [unique[k] for k in keys]
        body = dict(model=b.BASELINE.model,input=list(texts))
        encoded = b.wire(body)
        members = [dict(r) for r in approved.values() if r["sha256"] in keys]
        v4.require_current(current)
        for r in members:
            c = clauses[r["number"]-1]
            if not index.allowed(c["domain"],as_of,rights,c.get("region"),
                                 c.get("strict_region",False),c.get("screening_type")):
                raise PermissionError("scope revoked before send")
        if authorize_batch(dict(sha256=sha256(encoded).hexdigest(),bytes=len(encoded),members=members,
                                body=deepcopy(body))) is not True:
            raise PermissionError("batch refused")
        v4.require_current(current)
        vectors = embed_batch(body)
        v4.require_current(current)
        if b.wire(body)!=encoded or type(vectors) is not list or len(vectors)!=len(keys):
            raise ValueError("batch identity")
        for key,t,v in zip(keys,texts,vectors,strict=True):
            if type(v) is not b.Vector:
                raise ValueError("unchecked vector")
            v.check(b.BASELINE,"live","query",t)
            cache[key] = v
    def replay(body):
        return cache[sha256(b.wire(body)).hexdigest()]
    expanded = {} if compact else None
    result = v4.lookup(clauses,_tail=expanded,authorize=lambda row: approved.get(row["number"])==row,
                       embed_once=replay,**opts)
    cards = {c["evidence_id"]:c for c in result["evidence"]}
    for row,c,y in zip(result["clauses"],clauses,years,strict=True):
        vector = cache[approved[row["number"]]["sha256"]].values if row["ids"] else None
        decorate(row,index,cards,c.get("focus"),vector,y,compact,query=c["query"],
                 tail=expanded.get(row["number"]) if compact else None, as_of=as_of)
    if compact:
        if any(rights(k) is not True for k in set(cards).union(*(c["related"] for c in cards.values()))):
            raise PermissionError("scope revoked")
        result["evidence"] = list(cards.values())
    ok = sum(r["status"] in ("candidate","review") for r in result["clauses"])
    result.update(version=COMPACT_VERSION if compact else VERSION,status="review" if ok==len(clauses) else "partial_review" if ok else "check_needed")
    v4.require_current(current)
    return result


def review_packet(result, *, current, rights):
    """C review context only. Do not pass raw rank results as generation authorization."""
    v4.require_current(current)
    if result["version"] not in (VERSION, COMPACT_VERSION):
        raise ValueError("result version")
    evidence = {c["evidence_id"]: c for c in result["evidence"]}
    rows = []
    chosen = {}
    for row in result["clauses"]:
        ids = row["priority_ids"]
        if set(ids)-set(row["ids"]) or set(ids)&set(row["scope_conflict"]):
            raise ValueError("scope mismatch")
        rows.append(dict(ref=row["ref"],domain=row["domain"],status=row["status"],
                         ids=list(ids),matched_ids=list(row["matched_ids"]),
                         deferred_ids=[k for k in row["ids"] if k not in ids and k not in row["scope_conflict"]],
                         scope_conflict=list(row["scope_conflict"])))
        if result["version"] == COMPACT_VERSION:
            rows[-1]["unmatched_focus_indices"] = list(row["unmatched_focus_indices"])
        for k in ids:
            if k not in chosen:
                chosen[k]=deepcopy(evidence[k])
    for c in chosen.values():
        c["related"]=[k for k in c["related"] if k in chosen]
    if any(rights(k) is not True for row in result["clauses"] for k in row["ids"]):
        raise PermissionError("scope revoked")
    v4.require_current(current)
    return dict(version=result["version"],clauses=rows,evidence=list(chosen.values()),
                generation_authorized=False,delivery_authorized=False)
