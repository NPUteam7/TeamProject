"""Persistent isolated development index. No embedding client in the read path."""
from contextlib import closing, contextmanager
from datetime import date
from pathlib import Path
import json
import struct

from qdrant_client import QdrantClient, models

from hashlib import sha256
from dajeongi_knowledge.notice_policy import unsafe
from dajeongi_knowledge.batch import BASELINE, DIM, Vector, validate_vector
from dajeongi_knowledge.dense import point_id, evidence
from dajeongi_knowledge.generation_eval import wire
from dajeongi_knowledge.notice_official import corpus, select_candidates, citation
from dajeongi_knowledge.answer_policy import in_scope, _registry
from time import perf_counter
import math
from dajeongi_knowledge.release import PROJECT

@contextmanager
def opened(*, size):
    if type(size) is not int or size!=48:
        raise PermissionError("48 only")
    from dajeongi_knowledge.index48 import verified
    with verified() as index:
        yield index


class DevelopmentIndex:
    def __init__(self,db,mock,*,include_statutes=False,verified_store=None):
        self.db,self.mock = db,mock
        if mock or include_statutes or verified_store is None:
            raise PermissionError("verified store only")
        self._restricted = True
        self.payloads = verified_store
        scope = _registry()
        self.reviewable = frozenset(p["chunk_id"] for p in self.payloads.values()
                                    if p["chunk_id"] in scope and in_scope(p["chunk_id"],citation(evidence(p,0.,1))))
        self.domains = {r["domain"] for r in self.payloads.values()}
        self.ids = {r["chunk_id"] for r in self.payloads.values()}

    def search(self,text,domain,vector,*,eligible=None):
        if domain not in self.domains or type(vector) is not Vector:
            raise PermissionError("invalid lookup")
        vector.check(BASELINE,"mock" if self.mock else "live","query",text)
        if self._restricted:
            eligible = self.reviewable if eligible is None else self.reviewable.intersection(eligible)
        if eligible is not None:
            start = perf_counter()
            ids = [point_id(k) for k in sorted(self.reviewable.intersection(eligible))
                   if self.payloads[point_id(k)]["domain"] == domain]
            selected = []
            if ids:
                points = self.db.query_points("expanded", query=vector.values, limit=10, with_payload=True,
                    query_filter=models.Filter(must=[models.HasIdCondition(has_id=ids)])).points
                for h in points:
                    if h.id not in ids or h.payload!=self.payloads[h.id] or not math.isfinite(h.score):
                        raise ValueError("out of scope result")
                    selected.append(dict(id=h.payload["chunk_id"],score=float(h.score)))
                if len({h["id"] for h in selected}) != len(selected):
                    raise ValueError("duplicate")
            result=dict(hits=selected,ms=round((perf_counter()-start)*1000,3))
        hits = []
        for rank,hit in enumerate(result["hits"],1):
            p = self.payloads[point_id(hit["id"])]
            links = [s for s in p["links"] if s["chunk_id"] in self.ids and (eligible is None or s["chunk_id"] in eligible)]
            hits.append(evidence(dict(p,links=links),hit["score"],rank))
        rows,trace = select_candidates(text,domain,date.today(),dict(evidence=hits,status="ok",
                         error_code=None,retrieval_executed={"official":True}))
        trace["search_ms"] = result["ms"]
        return rows,trace

class QueryTurn:
    """B-private two-phase lookup. The trusted C adapter owns the embedding transport."""
    def __init__(self, index, excerpt_filter=None):
        self.excerpt_filter = excerpt_filter
        self.index = index
        self.eligible = frozenset(k for k in index.reviewable
                                  if excerpt_filter is None or excerpt_filter(k) is True)
        self.keys = []
        self.issued = set()
        self.vectors = None
        self.blocked = False

    def lookup_candidates(self, text, domain):
        key = (text,domain)
        if self.vectors is None:
            if key not in self.keys:
                self.keys.append(key)
        else:
            number = self.keys.index(key)+1
            if number in self.vectors:
                eligible = self.eligible
                if self.excerpt_filter is not None:  # Revocation may only narrow this ticket.
                    eligible = frozenset(k for k in eligible if self.excerpt_filter(k) is True)
                rows,trace=self.index.search(text,domain,self.vectors[number],eligible=eligible)
                trace["rights_excluded"]=sorted(p["chunk_id"] for p in self.index.payloads.values()
                    if p["domain"]==domain and p["chunk_id"] not in eligible)
                return rows,trace
        return [],dict(executed=False,status="query_unavailable",candidates=[])

    def review_rows(self):
        if self.blocked:
            return []
        rows=[]
        for i in range(len(self.keys)):
            try:
                rows.append(self.review_row(i+1))
            except PermissionError:
                continue
        return rows

    def review_row(self, number):
        if (self.blocked or type(number) is not int or not 1<=number<=len(self.keys)
                or number in self.issued or self.vectors is not None):
            raise PermissionError("invalid query")
        text,domain = self.keys[number-1]
        if (domain not in self.index.domains
                or not any(self.index.payloads[point_id(k)]["domain"]==domain for k in self.eligible)
                or not text.strip() or len(text.encode())>4096
                or unsafe(text) or "@" in text or "://" in text):
            raise PermissionError("query not eligible")
        body = dict(model=BASELINE.model,input=[text])
        return dict(number=number,domain=domain,clause=text,sha256=sha256(wire(body)).hexdigest())

    def issue(self, number):
        row = self.review_row(number)
        self.issued.add(number)
        return dict(model=BASELINE.model,input=[row["clause"]])

    def complete(self, vectors):
        if (self.vectors is not None or type(vectors) is not dict
                or any(type(i) is not int or i not in self.issued for i in vectors)):
            raise PermissionError("invalid query results")
        self.vectors = dict(vectors)
