"""B-only Qdrant 48. Serving reads a pinned local store without the historical corpus."""
from collections import Counter
from contextlib import closing, contextmanager
from dataclasses import asdict
from pathlib import Path
import json
import math
import os
import struct
import sys

import httpx
from qdrant_client import QdrantClient, models

from dajeongi_knowledge.batch import BASELINE, DIM, validate_vector
from dajeongi_knowledge.dense import point_id
from dajeongi_knowledge.generation_eval import wire
from dajeongi_knowledge.official_index import DevelopmentIndex
from hashlib import sha256

def digest(data):
    return sha256(data).hexdigest()
from dajeongi_knowledge.release import PROJECT, save_json

STORE=PROJECT/"private"/"official48-dev-v1"
GRANT=PROJECT/"private"/"gate3d-index48-release.json"
PIN=Path(__file__).with_name("index48.sha256")
OUT=PROJECT/"artifacts/gate3d_index48"
PARENT="b156bd1865f3d7fab62d05f195f19004c40b7dd8b393a809067a11d572a8c648"
PLAN="7355da8431855060ec584e11e9af3c0770fc715c7ddc8bd17ab38f39f42462a2"
REQUESTS=["8295564da27182cf6275043fa378f33e354dec053302485bb2963bddf63a5de3",
          "67660bccf99957dd68e39258dbcc2bd07a8976772730c1a11c9db9e2a171ef66"]
SCOPE=dict(purpose="gate3d-index48-persist-v1",parent=PARENT,source_plan=PLAN,
           endpoint="https://endpoint.access.furiosa.dev/v1/embeddings",model="furiosa-ai/Qwen3-Embedding-8B",
           requests=REQUESTS,runs=1,retries=0,max_requests=2,bytes=8023,timeout=30,
           dimension=4096,queries=0,generation=0,storage="private/official48-dev-v1")
COUNTS={"DL-01":17,"PE-04":19,"PE-06":3,"HC-08":5,"DL-LAW":2,"DL-RULE":2}


def require(ok):
    if not ok:
        raise PermissionError("index48 scope or integrity")


def snapshot(db, mode):
    config=db.get_collection("expanded").config.params.vectors
    require(config.size==DIM and config.distance==models.Distance.COSINE)
    pts,more=db.scroll("expanded",limit=49,with_vectors=True,with_payload=True)
    require(not more and len(pts)==48 and Counter(p.payload["source_id"] for p in pts)==COUNTS)
    data,hashes={},{}
    for point in pts:
        p=point.payload
        cid=p["chunk_id"]
        require(point.id==point_id(cid) and cid not in hashes and p["source_url"].startswith("https://")
                and p["source_title"] and p["agency"] and p["source_sha256"] and p["parts"])
        validate_vector(point.vector)
        require(abs(math.hypot(*point.vector)-1)<1e-5)
        data[point.id]=p
        hashes[cid]=dict(vector=digest(struct.pack("<4096f",*point.vector)),
                         payload=digest(wire(p)),version=p["version"],source=p["source_id"])
    registry=Path(__file__).with_name("excerpt_scope.json").read_bytes().replace(b"\r\n",b"\n")
    receipt=dict(mode=mode,parent=PARENT,profile=asdict(BASELINE),namespace=BASELINE.collection_name,
                 distance="Cosine",dimension=DIM,count=48,points=hashes,source_plan=PLAN,
                 rights=digest(registry),payload=digest(wire(data)))
    return receipt,data


@contextmanager
def verified(*, fixture=None):
    # The expected digest is distributed with the code, outside the writable Qdrant directory.
    root,pin,mode=(STORE,PIN,"live") if fixture is None else (*fixture,"mock")
    if fixture is not None:
        require(root.resolve()!=STORE.resolve())
    receipt=(root/"manifest.json").read_bytes()
    require(digest(receipt)==pin.read_text("ascii").strip())
    folder=root/"store"
    if not (folder/"meta.json").is_file() or not (folder/"collection/expanded/storage.sqlite").is_file():
        raise FileNotFoundError("missing index48")
    with closing(QdrantClient(path=str(folder))) as db:
        actual,data=snapshot(db,mode)
        require(wire(actual)==receipt)
        index=DevelopmentIndex(db,mode=="mock",verified_store=data)
        require(len(index.reviewable)==14 and Counter(data[point_id(k)]["source_id"] for k in index.reviewable)
                =={"DL-LAW":2,"DL-RULE":2,"PE-04":2,"PE-06":3,"HC-08":5})
        yield index


