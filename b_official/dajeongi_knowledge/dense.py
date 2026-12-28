"""B-only official Dense Search. Reads pinned snapshots, never accepts arbitrary payloads."""
from functools import cache
from hashlib import sha256
import json
import math
from pathlib import Path
import sqlite3
from uuid import NAMESPACE_URL, uuid5

from qdrant_client import QdrantClient, models as m

from dajeongi_knowledge.release import ReleaseDenied, check_path, require_release
from dajeongi_knowledge.batch import BASELINE, DIM, INSTRUCT
from dajeongi_knowledge.chunking import APPROVED, load_approved
from dajeongi_knowledge.embedding import EmbeddingError

HASHES = {
    "DL-01": "38cb650fe1241bf66bf785a1118dec825a272018273169f5ff263535d8de4db6",
    "PE-04": "45e67f0b76419b9745dab0da307fc56e83679a87aa5e9e0350737437c39f2c8b",
    "HC-03": "022b53895bea40f2260938e86df4f7deb987ccdeb133d6d3949db884ef247948",
}
SNAPSHOT = sha256(json.dumps(HASHES, sort_keys=True).encode()).hexdigest()
DATES = ("published_at", "distributed_at", "reference_year", "effective_from",
         "effective_to", "retrieved_at", "as_of", "checked_at", "freshness")


def snapshot(root=APPROVED.parent / "gate1b"):
    """Only pinned 1-A and 1-B pairs can enter this corpus."""
    for doc in load_approved():
        sid = doc["source_id"]
        raw = (root / (sid + ".json")).read_bytes()
        if sha256(raw).hexdigest() != HASHES[sid]:
            raise ValueError("unapproved chunks")
        c = json.loads(raw)
        if c["source_sha256"] != doc["sha256"] or c["external_transfer_approved"] is not False:
            raise ValueError("unexpected provenance")
        for t in c["chunks"]:
            yield dict(t, document_id=sid, source_title=doc["title"], agency=doc["agency"],
                       input_sha256=c["input_sha256"], chunk_file_sha256=HASHES[sid],
                       raw_sections={i: c["evidence"][i]["raw_text"] for i in t["section_ids"]},
                       **{field: doc.get(field) for field in DATES})


def point_id(chunk_id):
    return str(uuid5(NAMESPACE_URL, "dajeongi/official/" + chunk_id))


@cache
def table_units():
    return {s["section_id"]: s.get("units", []) for doc in load_approved()
            for s in doc["sections"] if s["kind"] == "table"}


def quote_span(raw, passage, kind):
    """Unique whitespace-insensitive alignment. Offsets index the 1-A raw_text."""
    if kind in ("table", "formula"):
        return None, None
    offsets = [i for i, c in enumerate(raw) if not c.isspace()]
    compact = "".join(raw[i] for i in offsets)
    needle = "".join(passage.split())
    pos = compact.find(needle)
    if not needle or pos < 0 or compact.find(needle, pos+1) >= 0:
        return None, None
    start, end = offsets[pos], offsets[pos+len(needle)-1]+1
    return raw[start:end], [start, end]


def evidence(payload, score, rank):
    """C sees only retrieved spans. Context labels and normalized tables are not quotes."""
    fields = ("chunk_id", "source_id", "document_id", "source_title", "source_url",
              "agency", "domain", "domains", "section_ids", "links", "source_sha256",
              "version", "needs_review", "estimated_tokens", *DATES)
    out = {k: payload[k] for k in fields}
    lines = ["[문서] " + payload["source_title"]]
    if payload["context_label"]:
        lines.append("[보완 문맥] " + payload["context_label"])
    parts = []
    for p in payload["parts"]:
        sid, body = p["section_id"], p["passage"]
        # The service allowlist contains no tables. Do not load unrelated raw snapshots for text.
        units = table_units().get(sid, []) if p["kind"]=="table" else []
        lines.append("[상위 항목] " + " › ".join(p["heading_path"]))
        if units:
            lines.append("[표 단위] " + ", ".join(units))
        if sid == "DL-01.dt3.dd3":
            lines.append("[보완 문맥] 아래 연령 기준은 본문의 1종·2종 적용 범위를 따른다.")
        lines.append("[정제 근거]\n" + body)
        # Never present reconstructed rows or supplemental labels as verbatim text.
        quote, span = quote_span(payload["raw_sections"][sid], body, p["kind"])
        parts.append(dict(p, units=units, verbatim_quote=quote, raw_text_span=span))
    return dict(out, evidence_id=payload["chunk_id"], source_type="official",
                session_id=None, page=parts[0]["location"].get("page"),
                section=payload["section_ids"][0], rank=rank, parts=parts,
                context_label=payload["context_label"], text="\n".join(lines),
                vector_score=score, rerank_score=None, verification_status="needs_review")


class OfficialStore:
    def __init__(self, root, *, space=BASELINE, mode="mock", scope=None, mock_sources=None):
        if mock_sources is not None:
            if mode != "mock" or scope is not None or not mock_sources or set(mock_sources)-HASHES.keys():
                raise ValueError("invalid local fixture scope")
        if mode == "live":
            check_path(scope, root, space)
        elif mode != "mock":
            raise PermissionError("official live index not released")
        if space not in (BASELINE, INSTRUCT):
            raise ValueError("unsupported profile")
        self.space, self.mode, self.scope = space, mode, scope
        self.name = f"{mode}_{space.collection_name}_{SNAPSHOT}"
        self.payloads = {point_id(p["chunk_id"]): dict(p, profile=space.collection_name, mode=mode)
                         for p in snapshot() if scope is None or p["source_id"] in scope.sources}
        if scope is not None:
            pairs = tuple((p["chunk_id"], space.cache_key("document", p["embedding_text"]))
                          for p in self.payloads.values())
            if not pairs or pairs != scope.documents or scope.snapshot != SNAPSHOT:
                raise PermissionError("corpus scope mismatch")
            self.name = "dev_" + self.name + "_" + scope.digest[:16]
        if mock_sources is not None:
            self.name += "_subset_" + "_".join(sorted(set(mock_sources)))
            self.payloads = {k:p for k,p in self.payloads.items() if p["source_id"] in mock_sources}
        self.domains = {p["domain"] for p in self.payloads.values()}
        # Separate physical store. Captures and fixtures have no insertion surface here.
        self.db = QdrantClient(path=str(Path(root) / "official" / mode))
        try:
            if not self.db.collection_exists(self.name):
                self.db.create_collection(self.name, vectors_config=m.VectorParams(
                    size=DIM, distance=m.Distance.COSINE))
            config = self.db.get_collection(self.name).config.params.vectors
            if (not isinstance(config, m.VectorParams) or config.size != DIM
                    or config.distance != m.Distance.COSINE):
                raise ValueError("incompatible collection")
            self._check()
        except Exception:
            self.db.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.db.close()

    def _check(self):
        # Small corpus: reject foreign, stale and partially written snapshots. Never delete.
        rows, more = self.db.scroll(self.name, limit=len(self.payloads)+1, with_vectors=False)
        if more or any(r.id not in self.payloads or r.payload != self.payloads[r.id] for r in rows):
            raise ValueError("unexpected stored point")
        self.available_ids = {r.payload["chunk_id"] for r in rows}
        self.count = len(rows)

    def index(self, encoder):
        self._check()
        if (encoder.mode, encoder.space, encoder.scope) != (self.mode, self.space, self.scope):
            raise ValueError("encoder mismatch")
        texts = [p["embedding_text"] for p in self.payloads.values()]
        vectors = encoder.encode("document", texts)
        points = []
        for (pid, payload), v in zip(self.payloads.items(), vectors, strict=True):
            v.check(self.space, self.mode, "document", payload["embedding_text"])
            points.append(m.PointStruct(id=pid, vector=v.values, payload=payload))
        if self.mode == "live":
            require_release(self.scope)
        self.db.upsert(self.name, points=points, wait=True)
        self._check()
        if self.count != len(points):
            raise ValueError("partial index")
        return self.count

    def lookup(self, chunk_id):
        rows = self.db.retrieve(self.name, ids=[point_id(chunk_id)], with_vectors=False)
        if not rows:
            return None
        if rows[0].payload != self.payloads.get(rows[0].id):
            raise ValueError("unexpected stored point")
        return self._linked(rows[0].payload)

    def _linked(self, payload):
        # The immutable indexed snapshot may reference a different corpus.
        return dict(payload, links=[link for link in payload["links"]
                                    if link["chunk_id"] in self.available_ids])

    def search(self, encoder, request_id, question, *, top_k=10, domain=None):
        """Provisional B→C EvidenceBundle. An ok status only means candidates were found."""
        executed = dict(official=False, captured=False, rerank=False)
        result = dict(schema_version="B-provisional-1c", request_id=request_id, session_id=None,
                      document_id=None, task="qa", mode=self.mode, retrieval_executed=executed,
                      route=dict(captured_mode="none", official_search=True, queries=[],
                                 reason="official_dense"), status="error", evidence=[],
                      warnings=["similarity_not_confidence", "freshness_unverified"],
                      error_code=None)
        if self.mode == "mock":
            result["warnings"].append("synthetic_vectors")
        if (not isinstance(question, str) or not question.strip()
                or not isinstance(request_id, str) or not request_id.strip()
                or type(top_k) is not int or not 1 <= top_k <= 100
                or (domain is not None and (not isinstance(domain, str) or domain not in {"health_screening", "driving_license", "basic_pension"}))):
            return dict(result, error_code="invalid_request")
        if (encoder.mode, encoder.space, encoder.scope) != (self.mode, self.space, self.scope):
            return dict(result, error_code="encoder_mismatch")
        if domain and domain not in self.domains:
            return dict(result, status="unsupported", error_code="domain_not_indexed")
        if self.scope and dict(self.scope.questions).get(request_id) != self.space.cache_key("query", question):
            return dict(result, error_code="unreleased_query")
        result["route"]["queries"] = [dict(source_type="official", text=question)]
        if not self.count:
            return dict(result, status="insufficient_evidence", warnings=result["warnings"]+["empty_index"])
        if self.count != len(self.payloads):
            return dict(result, error_code="partial_index")
        try:
            v, = encoder.encode("query", [question])
            v.check(self.space, self.mode, "query", question)
        except EmbeddingError as e:
            return dict(result, error_code=e.code)
        except ReleaseDenied:
            return dict(result, error_code="approval_denied")
        except (OSError, sqlite3.Error):
            return dict(result, error_code="embedding_storage_failed")
        except ValueError:
            return dict(result, error_code="encoding_failed")
        query_filter = None if domain is None else m.Filter(must=[
            m.FieldCondition(key="domains", match=m.MatchValue(value=domain))])
        executed["official"] = True
        try:
            hits = self.db.query_points(self.name, query=v.values, limit=top_k,
                                        query_filter=query_filter, with_vectors=False).points
            seen, rows = set(), []
            for h in hits:
                if (h.id not in self.payloads or h.payload != self.payloads[h.id]
                        or not math.isfinite(h.score)):
                    return dict(result, error_code="invalid_point")
                if h.id not in seen:
                    seen.add(h.id)
                    rows.append(evidence(self._linked(h.payload), float(h.score), len(rows)+1))
        except (RuntimeError, ValueError, OSError, sqlite3.Error):
            return dict(result, error_code="search_failed")
        return dict(result, status="ok" if rows else "insufficient_evidence", evidence=rows)
