"""Offline document probes only. No synthetic query presented as an NPU vector."""
from datetime import date
from pathlib import Path
from dajeongi_knowledge import official_portable as b


def demo():
    with b.opened(Path(__file__).resolve().parent/"data",qdrant=True) as store:
        today=date(2026,12,28)
        rows=[]
        for ref in ("DL21016","PE-R8"):
            source=store.cards[ref]
            allowed=store.allowed(source["domain"],today,lambda k:True)
            v=list(store.vectors[ref])
            rank=store.rank(v,allowed,3,"qdrant")
            assert rank==store.rank(v,allowed,3,"cosine") and rank[0]==ref
            for k in b.expand(store.cards,rank,allowed):
                rows.append(b.evidence(store,k,allowed,today))
        print("OFFLINE document probes, not model calls",len(store.cards))
        for card in rows:
            print(card["title"],card["section"],card["representation"])
        event=rows[0]["change_meta"]["changes"][0]
        used=[dict(claim_id="demo",status="accepted",evidence_ids=["DL21016"],
                   change_uses=[dict(evidence_id="DL21016",change_id=event["change_id"])])]
        args=dict(index=store,on=today,current=lambda:True,recent_days=365)
        assert not b.highlights(dict(evidence=rows),[],**args)
        assert b.highlights(dict(evidence=rows),used,**args)[0]["transition"]
        print("change only after confirmed use; no delivery")


if __name__=="__main__":demo()
