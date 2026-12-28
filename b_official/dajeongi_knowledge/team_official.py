"""Server-side official evidence only. No OCR, generation, credentials or transport."""
from collections import Counter
from datetime import date
from hashlib import sha256
from math import log
from pathlib import Path
import json
import re

from dajeongi_knowledge import item_support as hints
from dajeongi_knowledge.adaptive import permitted_question
from dajeongi_knowledge.batch import BASELINE, Vector
from dajeongi_knowledge.notice_official import citation
from dajeongi_knowledge.notice_policy import unsafe
from dajeongi_knowledge.official_index import QueryTurn, opened
from dajeongi_knowledge.embedding import embed

ROOT = Path(__file__).resolve().parents[1]
LAW_PIN = "cb41fcd27cbc9f5cdae2c17cd67af833feb281ae1b50863ca78b1f4021f130e3"
PROFILE = "official-evidence-1"
DOMAINS = frozenset(hints.DOMAIN)


def public_laws():
    raw = (ROOT/"artifacts/official_rag_v2/laws.json").read_bytes()
    if sha256(raw).hexdigest() != LAW_PIN:
        raise ValueError("changed public fixture")
    return json.loads(raw)


# Gate 2 scoring convention. No external tokenizer or model dependency.
def tokens(text):
    for word in re.findall(r"[가-힣]+|[0-9]+(?:\.[0-9]+)?|[a-z]+", text.lower()):
        if "가" <= word[0] <= "힣" and len(word)>1:
            yield from (word[i:i+2] for i in range(len(word)-1))
        else:
            yield word


class BM25:
    def __init__(self, texts):
        self.tf = {k:Counter(tokens(s)) for k,s in texts.items()}
        self.df = Counter(t for f in self.tf.values() for t in f)
        self.avg = sum(f.total() for f in self.tf.values()) / max(1,len(self.tf)) or 1

    def rank(self, text, allowed=None):
        scores = {}
        terms = sorted(set(tokens(text)))
        for k,f in self.tf.items():
            if allowed is not None and k not in allowed:
                continue
            adjust = 1.2*(.25+.75*f.total()/self.avg)
            scores[k] = sum(log(1+(len(self.tf)-self.df[t]+.5)/(self.df[t]+.5))*f[t]*2.2/(f[t]+adjust)
                            for t in terms if f[t])
        return sorted((k for k in scores if scores[k]>0),key=lambda k:(-scores[k],k))


def _card(hit):
    m = citation(hit)
    if not m["direct_quote_complete"] or not m["quote"]:
        raise ValueError("incomplete quotation")
    return dict(evidence_id=hit["chunk_id"], source_type="official", title=m["title"],
                agency=m["agency"], url=m["url"], page=m["page"], section=m["section"],
                effective_from=m["effective_from"], reference_year=m["reference_year"],
                sha256=m["document_version"], quote=m["quote"],
                parts=[dict(section=p["section_id"],quote=p["verbatim_quote"],
                            location=p["location"]) for p in m["parts"]])


def _public(part, domain):
    data = {r["id"]:r for r in public_laws() if r["domain"]==domain}
    years = [int(y) for y in re.findall(r"(?<!\d)(20\d{2})\s*년",part)]
    ids = BM25({k:r["title"]+" "+r["quote"] for k,r in data.items()}).rank(part)
    out = []
    for k in ids:
        r = data[k]
        start = date.fromisoformat(r["effective_from"])
        if start>date.today() or (years and max(years)<start.year):
            continue
        out.append(dict(evidence_id="local-"+k,source_type="official",page=None,reference_year=None,
                        **{s:r[s] for s in ("title","agency","url","section","quote","sha256","effective_from")},
                        parts=[dict(section=r["section"],quote=r["quote"],
                                    location=dict(url=r["url"],version=r["version"]))]))
    return out[:3]


def client_adapter(client, timeout=30):
    """C-owned HTTPS client with retries disabled. Use only after scoped authorization."""
    def once(body):
        texts = body["input"]
        if body["model"] != BASELINE.model or len(texts)!=1:
            raise PermissionError("one authorized clause only")
        batch = embed(client,texts,model=BASELINE.model,timeout=timeout)
        return Vector("live", BASELINE.cache_key("query",texts[0]), batch.vectors[0])
    return once


def _dense(index, part, domain, authorize, embed_once, rights, current):
    turn = QueryTurn(index, excerpt_filter=rights)
    turn.lookup_candidates(part,domain)
    if not turn.review_rows():
        return [],"unavailable"
    row = turn.review_row(1)
    if authorize(dict(row)) is not True:
        return [],"not_authorized"
    if current() is not True:
        raise PermissionError("stale request")
    body = turn.issue(1)
    vec = embed_once(body)
    if type(vec) is not Vector:
        raise ValueError("expected checked Vector")
    vec.check(BASELINE,"live","query",part)
    if current() is not True:
        raise PermissionError("stale result")
    turn.complete({1:vec})
    hits,trace = turn.lookup_candidates(part,domain)
    return [_card(h) for h in hits],trace["status"]


def lookup(clauses, *, current, index=None, authorize=None, embed_once=None,
           rights=None, local_demo=False):
    """C sends only de-identified general clauses with server-selected domains.
    current() checks the authenticated actor, document revision and turn.
    Neither a scope decision nor a search result permits generation or playback.
    """
    if not isinstance(clauses,list) or not clauses:
        raise ValueError("supply ordered (domain, general clause) pairs")
    if current() is not True:
        raise PermissionError("stale request")
    if local_demo is True:
        if any(f is not None for f in (index,authorize,embed_once,rights)):
            raise ValueError("public demo is offline only")
    elif (local_demo is not False or index is None or index.mock or not index._restricted
          or len(index.ids)!=48 or len(index.reviewable)!=14
          or not all(callable(f) for f in (authorize,embed_once,rights))):
        raise PermissionError("verified opened(size=48) and server grants required")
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
            cache[key] = ((_public(q,domain),"local_only") if local_demo else
                          _dense(index,q,domain,authorize,embed_once,rights,current))
        rows,trace = cache[key]
        scoped = [dict(r,text=r["quote"],parts=[dict(p,passage=p["quote"]) for p in r["parts"]]) for r in rows]
        checks = hints.checks(hints.requests(q,False,True,connected=True),scoped,"candidates",False,[])
        items = [dict(kind=c["item"],state=c["state"],rule=c["rule"],refs=c["refs"],
                      clause=c["text"]) for c in checks]
        use = bool(rows and any(c["rule"]=="verify" for c in items))
        if use:
            cards.update((r["evidence_id"],r) for r in rows)
        results.append(dict(number=pos,domain=domain,lookup=trace,items=items,
                            status="review" if use else "check_needed",
                            ids=[r["evidence_id"] for r in rows] if use else []))
    if not local_demo and any(rights(k) is not True for k in cards):
        raise PermissionError("rights revoked")
    if current() is not True:
        raise PermissionError("stale result")
    count = sum(r["status"]=="review" for r in results)
    partial = count<len(results) or any(i["rule"]=="withhold" for r in results for i in r["items"])
    return dict(version=PROFILE, engine="public-demo-bm25" if local_demo else "dense48-eligible14",
                status="check_needed" if not count else "partial_review" if partial else "review",
                clauses=results,evidence=list(cards.values()),freshness="check_applicability",
                generation_authorized=False,delivery_authorized=False)
