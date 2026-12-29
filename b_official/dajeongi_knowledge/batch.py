"""B development ingestion. No network without an independently approved release."""
from dataclasses import dataclass, field
from datetime import datetime, timezone
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import sqlite3
from time import sleep
from uuid import uuid4

import httpx

from dajeongi_knowledge.release import ReleaseDenied, check_path, require_release, save_json
from dajeongi_knowledge.chunking import SNAPSHOTS, VERSION
from dajeongi_knowledge.embedding import BASE_URL, MODEL, EmbeddingError, EmbeddingSpace, embed

DIM = 4096
PREPROCESS = "gate1a-" + sha256(json.dumps(SNAPSHOTS, sort_keys=True).encode()).hexdigest()
BASELINE = EmbeddingSpace(MODEL, DIM, PREPROCESS, VERSION, "no-instruction-v1")
INSTRUCT = EmbeddingSpace(MODEL, DIM, PREPROCESS, VERSION, "english-query-v1",
                          "Retrieve official Korean public service passages that answer the question.")
# Local safety budgets, not claims about provider limits.
MAX_BYTES, BATCH_BYTES, BATCH_SIZE = 4096, 8192, 2


def validate_vector(v):
    if (not isinstance(v, list) or len(v) != DIM or not any(v)
            or not all(type(x) in (float, int) and math.isfinite(x) for x in v)
            or not 1e-15 < math.hypot(*v) < 1e15):
        raise ValueError("invalid vector")


@dataclass(frozen=True)
class Vector:
    namespace: str
    key: str
    values: list[float] = field(repr=False)

    def check(self, space, mode, role, text):
        if self.namespace != mode or self.key != space.cache_key(role, text):
            raise ValueError("embedding identity mismatch")
        validate_vector(self.values)


def batches(missing):
    batch, size = {}, 0
    for key, text in missing.items():
        n = len(text.encode())
        if len(batch) == BATCH_SIZE or size + n > BATCH_BYTES:
            yield batch
            batch, size = {}, 0
        batch[key] = text
        size += n
    if batch:
        yield batch


def live_client(scope):
    require_release(scope)
    key = os.getenv("FURIOSA_API_KEY", "")
    if (not key or not key.isascii() or not key.isprintable() or " " in key
            or os.getenv("FURIOSA_BASE_URL", BASE_URL) not in (BASE_URL, BASE_URL+"/")
            or os.getenv("FURIOSA_EMBEDDING_MODEL", MODEL) != MODEL):
        raise ValueError("invalid live configuration")
    return httpx.Client(base_url=BASE_URL, headers={"Authorization": f"Bearer {key}"},
                        follow_redirects=False, trust_env=False, verify=True)


class Encoder:
    """Sequential runner. Cache only documents; questions may contain personal data."""

    def __init__(self, root, *, transport=None, space=BASELINE, pause=sleep, live=False,
                 scope=None, journal=None):
        if space not in (BASELINE, INSTRUCT):
            raise ValueError("unknown profile")
        if transport is not None and not isinstance(transport, httpx.MockTransport):
            raise TypeError("expected MockTransport")
        if (transport is None and live is not True) or (transport is not None and live is not False):
            raise PermissionError("explicit mode required")
        self.space, self.pause = space, pause
        self.mode = "mock" if transport is not None else "live"
        self.scope, self.journal = scope, journal
        if live:
            check_path(scope, root, space, cache=True)
        self.client = live_client(scope) if transport is None else httpx.Client(
            base_url=BASE_URL, transport=transport, trust_env=False,
            follow_redirects=False, verify=True)
        self.root = Path(root) / self.mode / space.collection_name
        self.root.mkdir(exist_ok=True, parents=True)
        self.db = sqlite3.connect(self.root / "documents.sqlite")
        self.db.execute("CREATE TABLE IF NOT EXISTS vectors (k TEXT PRIMARY KEY, v TEXT, digest TEXT)")

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.db.close()
        self.client.close()

    def _read(self, key):
        row = self.db.execute("SELECT v,digest FROM vectors WHERE k=?", (key,)).fetchone()
        if row is None:
            return None
        raw, digest = row
        if sha256((key + raw).encode()).hexdigest() != digest:
            raise ValueError("cache corruption")
        vector = json.loads(raw)
        validate_vector(vector)
        return vector

    def _fetch(self, batch, report, save):
        for attempt in range(2):
            self._check(batch)
            for key, text in batch.items():
                if key != f"{self.space.collection_name}/{report['role']}/{sha256(text.encode()).hexdigest()}":
                    raise ReleaseDenied("prepared input changed")
            event = {"count": len(batch), "try": attempt + 1}
            report["attempts"].append(event)
            save()
            try:
                result = embed(self.client, list(batch.values()), model=MODEL, timeout=30)
            except EmbeddingError as e:
                event.update(error=e.code, status=e.http.get("status"), ms=e.elapsed_ms,
                             dimension=e.http.get("observed_dimension"))
                save()
                if attempt or e.code not in {"http_429", "http_500", "http_502",
                                             "http_503", "http_504"}:
                    raise
                self.pause(2)
            else:
                event.update(status=result.http["status"], ms=result.elapsed_ms,
                             indices=result.response_indices, dimension=len(result.vectors[0]))
                return result.vectors

    def _check(self, keys):
        if self.scope is None and self.mode == "mock":
            return
        allowed = require_release(self.scope) if self.mode == "live" else self.scope.keys
        if not allowed.issuperset(keys):
            raise ReleaseDenied("unreleased inputs")

    def encode(self, role, texts):
        if not isinstance(texts, list) or not texts:
            raise ValueError("empty batch")
        unique, order = {}, []
        for text in texts:
            if not isinstance(text, str):
                raise ValueError("invalid text")
            prepared = self.space.prepare(role, text)
            if len(prepared.encode()) > MAX_BYTES:
                raise ValueError("local byte budget exceeded")
            key = self.space.cache_key(role, text)
            unique[key] = prepared
            order.append(key)
        self._check(unique)
        path = (self.journal or self.root) / (uuid4().hex + ".json")
        report = dict(mode=self.mode, role=role, profile=self.space.collection_name,
                      model=MODEL, dimension=DIM, inputs=len(order), unique=len(unique),
                      started_utc=datetime.now(timezone.utc).isoformat(),
                      cache_hits=0, attempts=[], state="pending")

        def save():
            report["request_attempts"] = len(report["attempts"])
            save_json(path, report)


        save()
        try:
            resolved, missing = {}, {}
            for key, text in unique.items():
                v = self._read(key) if role == "document" else None
                if v is None:
                    missing[key] = text
                else:
                    resolved[key] = v
            report["cache_hits"] = len(resolved)
            for batch in batches(missing):
                vectors = self._fetch(batch, report, save)
                with self.db:
                    for key, v in zip(batch, vectors, strict=True):
                        validate_vector(v)
                        if role == "document":
                            raw = json.dumps(v, separators=(",", ":"), allow_nan=False)
                            digest = sha256((key + raw).encode()).hexdigest()
                            self.db.execute("INSERT INTO vectors VALUES(?,?,?)", (key, raw, digest))
                        resolved[key] = v
                # Commit validated responses before the success checkpoint.
                save()
            report["state"] = "ok"
            return [Vector(self.mode, k, resolved[k]) for k in order]
        except BaseException as exc:
            report["state"] = "interrupted" if isinstance(exc, KeyboardInterrupt) else "failed"
            raise
        finally:
            save()
