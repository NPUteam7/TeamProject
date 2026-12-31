"""Offline integration check. The vectors here are document probes, not model responses."""
from pathlib import Path
from datetime import date
import httpx
import json
from example_c41 import api, search, map_one_clause
from dajeongi_knowledge.embedding import BASE_URL

def smoke():
    today=date(2026,12,28)
    inputs=json.loads((Path(__file__).parent/"request.example.json").read_bytes())
    with api.opened(Path(__file__).parent/"data",qdrant=True) as index:
        keys=["DL21016","PE-R8"]
        def transport(request):
            assert json.loads(request.content)["input"]==[c["query"] for c in inputs]
            return httpx.Response(200,json=dict(model=api.b.BASELINE.model,data=[
                dict(index=i,embedding=list(index.vectors[keys[i]])) for i in (1,0)]))
        with httpx.Client(base_url=BASE_URL,transport=httpx.MockTransport(transport)) as client:
            record,packet=search(index,inputs,as_of=today,current=lambda:True,rights=lambda k:True,
                                  authorize=lambda r:True,authorize_batch=lambda r:True,client=client,batch_size=2,compact=True)
        assert packet["version"]=="b88-4.4-compact-rc2"
        assert [r["rank"][0] for r in record["clauses"]]==keys
        # Local example only. C should use its own document registry.
        doc_ids={c["evidence_id"]:c["url"] for c in packet["evidence"]}
        rows=map_one_clause(record,packet,"a",doc_ids=doc_ids,as_of=today,current=lambda:True,rights=lambda k:True)
        assert rows[0]["chunk_id"]==keys[0] and not packet["delivery_authorized"]
        print("compact88 RC2 offline adapter OK, 2 probes, reversed indices, 0 network calls")

if __name__=="__main__":smoke()
