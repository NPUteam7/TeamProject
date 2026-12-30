"""B official retrieval only. One read-only portable snapshot per process."""
from contextlib import contextmanager
from . import request_scope
from datetime import date
from hashlib import sha256
from pathlib import Path
import json
import re
import struct
from uuid import NAMESPACE_URL, uuid5

from qdrant_client import QdrantClient, models
from dajeongi_knowledge import team_expanded as b
from dajeongi_knowledge.team_official import client_adapter

MANIFEST="96ec6229e491fa9f3d4a8272417a4666d876217d9c0f33846f6a54f01945c719"
COLLECTION="dajeongi_b88_compact_rc1"
VERSION="b88-portable-4.4-compact-rc1"


def read_pin(path, pin):
    data=path.read_bytes()
    if sha256(data).hexdigest()!=pin:
        raise ValueError("asset integrity")
    return data


def require_current(current):
    if current() is not True:
        raise PermissionError("stale user, document or turn")


def key(k):
    return str(uuid5(NAMESPACE_URL,VERSION+"/"+k))


# Source scope annotations for the pinned edition, not inferred individual eligibility.
GENERAL_SCREENING = frozenset({"HC-08.5", "HC-09.items"})


def general(card):
    return card["scope"]=="national_general" or card["evidence_id"] in GENERAL_SCREENING


def reading(card):
    """Pointers into unchanged content. They are not extracted facts or eligibility decisions."""
    marks = []
    for n, line in enumerate(card["content"].splitlines(), 1):
        hits = [m.group() for m in re.finditer(
            r"다만|에도 불구하고|제외|경과조치|부칙|단서|별표|제\d+조(?:의\d+)?|[①-⑳]|^\*{1,2}", line)]
        if hits:
            marks.append(dict(line=n, markers=hits))
    return dict(source_title=card["title"], section=card["section"], lines=marks,
                parent_section=card["section"].rsplit(" · ",1)[0] if " · " in card["section"] else None,
                screening_type="general" if general(card) else None,
                applicability="verify_subject_date_and_exceptions")


def grantable(c, catalog, on, region=None, *, strict_region=False):
    place=c["scope"].removesuffix(" 안내 대상 한정") if c["scope"].endswith(" 안내 대상 한정") else None
    if strict_region and (not region or region!=place):
        return False
    if not b.permitted(c,on,local=bool(place and region==place)):
        return False
    return b.period(c["effective_from"],catalog["cards"][c["evidence_id"]]["effective_to"],on)!="former"


class Portable:
    def __init__(self, directory):
        root=Path(directory)
        meta=json.loads(read_pin(root/"manifest.json",MANIFEST))
        if meta["version"]!=VERSION or meta["snapshot"]!=b.PIN or meta["profile"]!=b.BASELINE.collection_name:
            raise ValueError("profile mismatch")
        idx=b.Index(root/"snapshot.json")
        self.cards,self._catalog=idx._cards,idx._catalog
        raw=read_pin(root/"cosine.f64",meta["vectors"])
        if sorted(self.cards)!=meta["ids"] or len(self.cards)!=88:
            raise ValueError("point manifest")
        self.vectors=dict(zip(meta["ids"],struct.iter_unpack("<4096d",raw),strict=True))
        for k,c in self.cards.items():
            b._metadata(c,self._catalog,date(2026,12,28))
            if abs(sum(x*x for x in self.vectors[k])-1)>1e-8:
                raise ValueError("vector norm")
        self.db=None

    def start_db(self):
        # Never opens or modifies the research DB. Native client handles are not shared across processes.
        db=QdrantClient(location=":memory:")
        try:
            db.create_collection(COLLECTION,vectors_config=models.VectorParams(size=4096,distance=models.Distance.COSINE))
            points=[models.PointStruct(id=key(k),vector=list(v),payload={"key":k}) for k,v in self.vectors.items()]
            db.upsert(COLLECTION,points=points,wait=True)
            if db.count(COLLECTION,exact=True).count!=len(points):raise ValueError("incomplete collection")
            self.db=db
        except Exception:
            db.close()
            raise

    def rank(self, values, allowed, limit=10, engine="cosine"):
        if not allowed:return []
        if engine=="cosine":return b.dense_rank(self.vectors,values,allowed)[:limit]
        if self.db is None or engine!="qdrant":raise ValueError("unavailable engine")
        points=self.db.query_points(COLLECTION,query=values,limit=limit,with_payload=True,
            query_filter=models.Filter(must=[models.HasIdCondition(has_id=[key(k) for k in sorted(allowed)])])).points
        ids=[p.payload["key"] for p in points]
        if not set(ids)<=allowed:raise PermissionError("scope failure")
        return ids

    def allowed(self, domain, on, rights, region=None, strict_region=False, screening_type=None):
        return {k for k,c in self.cards.items() if c["domain"]==domain
                and not (screening_type=="infant" and general(c))
                and grantable(c,self._catalog,on,region,strict_region=strict_region) and rights(k) is True}

    def close(self):
        if self.db is not None:
            self.db.close()
            self.db=None


@contextmanager
def opened(path,*,qdrant=False):
    obj=Portable(path)
    try:
        if qdrant:obj.start_db()
        yield obj
    finally:obj.close()


def expand(cards, rank, allowed, top=3):
    first=rank[:top]
    related=sorted({i for k in first for i in cards[k]["related"] if i in allowed}-set(first))
    return first+related


def evidence(store,k,allowed,on):
    c=store.cards[k]
    card={name:b.deepcopy(value) for name,value in c.items()
          if name not in {"embedding_text","original_vector","tier","related","structured"}}
    card["related"]=[i for i in c["related"] if i in allowed]
    card["reading"]=reading(c)
    card["change_meta"]=b._metadata(c,store._catalog,on)
    card["representation"]="excerpt" if c["quote_complete"] else "reconstructed"
    # A split table may have a full-page cell matrix behind it. Return only the selected years.
    for t in c.get("structured",[]):
        t=b.deepcopy(t)
        years=t.get("selector",{}).get("years")
        m=t["structured"]
        if years and m.get("years")!=years:
            cols=[0]+[m["years"].index(y)+1 for y in years]
            m.update(columns=[m["columns"][i] for i in cols],
                     rows=[[row[i] for i in cols] for row in m["rows"]],years=years)
        card.setdefault("structured",[]).append(t)
    return card


def signal(cards,ids,focus):
    """Literal anchors are advisory. A missing paraphrase is never proof of absence."""
    if not ids:return "no_candidates",[]
    if not focus:return "review",ids
    matched=[k for k in ids if any(t in cards[k]["section"] or t in cards[k]["content"] for t in focus)]
    return ("candidate" if matched else "check_needed"),matched


def lookup(clauses, *, index, as_of, current, rights, authorize, embed_once, engine="cosine", _tail=None):
    """Server supplies already scoped, de-identified text for each question. Never authorizes delivery."""
    if type(index) is not Portable or type(as_of) is not date or not isinstance(clauses,list) or not clauses:
        raise ValueError("server inputs")
    if engine not in {"cosine","qdrant"} or (engine=="qdrant" and index.db is None):
        raise ValueError("engine")
    require_current(current)
    clean=[]
    for a in clauses:
        if type(a) is tuple and len(a)==2:a={"domain":a[0],"query":a[1]}
        if not isinstance(a,dict) or set(a)-{"domain","query","focus","region","strict_region","ref","screening_type"}:
            raise ValueError("clause schema")
        d,q=a["domain"],a["query"]
        focus=a.get("focus",[])
        if a.get("screening_type") is not None and (d!="health_screening" or a["screening_type"] not in ("general","infant")):
            raise ValueError("screening scope")
        if (d not in b.DOMAINS or type(q) is not str or not q.strip() or len(q.encode())>4096 or
            type(focus) is not list or not all(type(t) is str and t.strip() and t in q for t in focus)
            or type(a.get("strict_region",False)) is not bool or
            (a.get("region") is not None and (type(a["region"]) is not str or not a["region"].strip()))
            or not re.fullmatch("[A-Za-z0-9_-]{1,40}",str(a.get("ref",len(clean)+1)))):
            raise ValueError("clause values")
        ref=str(a.get("ref",len(clean)+1))
        if any(r[0]==ref for r in clean):raise ValueError("duplicate ref")
        clean.append((ref,a,d,q,focus))
    result,seen,cache=[],{},{}
    for pos,(ref,a,d,q,focus) in enumerate(clean,1):
        require_current(current)
        row=dict(number=pos,ref=ref,domain=d,ids=[],focus_ids=[],rank=[],linked=[],status="restricted")
        result.append(row)
        text,denied=request_scope.check(q)
        if denied or not text or b.unsafe(q) or re.search(r"@|://|\d{6}[- ]?[1-4]\d{6}|01[016789][- ]?\d{3,4}[- ]?\d{4}",q):
            continue
        allowed=index.allowed(d,as_of,rights,a.get("region"),a.get("strict_region",False),a.get("screening_type"))
        if not allowed:
            row.update(status="no_candidates",reason="scope_unavailable")
            continue
        body={"model":b.BASELINE.model,"input":[q]}
        fingerprint=sha256(b.wire(body)).hexdigest()
        if authorize(dict(number=pos,domain=d,clause=q,sha256=fingerprint)) is not True:
            continue
        require_current(current)
        if fingerprint not in cache:
            v=embed_once(body)
            if type(v) is not b.Vector:raise ValueError("query vector")
            v.check(b.BASELINE,"live","query",q)
            cache[fingerprint]=v.values
        require_current(current)
        candidates=index.rank(cache[fingerprint],allowed,10 if _tail is not None else 3,engine)
        rank=candidates[:3]
        if _tail is not None:
            _tail[pos]=(candidates,allowed)
        ids=expand(index.cards,rank,allowed)
        status,hits=signal(index.cards,ids,focus)
        row.update(status=status,rank=rank,linked=ids[len(rank):],ids=ids,focus_ids=hits)
        for k in ids:
            if k not in seen:seen[k]=evidence(index,k,allowed,as_of)
            else:seen[k]["related"]=[i for i in seen[k]["related"] if i in allowed]
    if any(rights(k) is not True for k in set(seen).union(*(c["related"] for c in seen.values()))):raise PermissionError("rights revoked")
    require_current(current)
    ok=sum(r["status"] in ("candidate","review") for r in result)
    return dict(version=VERSION,engine=engine,clauses=result,evidence=list(seen.values()),
                status="review" if ok==len(result) else "partial_review" if ok else "check_needed",
                change_schema="notice-changes-1",generation_authorized=False,delivery_authorized=False)


highlights=b.highlights
