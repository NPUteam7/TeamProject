"""Offline integration contract. Never pass these probe callbacks to a real client."""
from datetime import date
from pathlib import Path
import json
import unittest

import httpx

import example_c41 as b
from dajeongi_knowledge.embedding import BASE_URL

ROOT = Path(__file__).resolve().parent
ON = date(2026, 12, 29)


class Handoff(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cm = b.api.opened(ROOT / "data", qdrant=True)
        cls.store = cm.__enter__()
        cls.addClassCleanup(cm.__exit__, None, None, None)

    def setUp(self):
        self.inputs = json.loads((ROOT / "request.example.json").read_bytes())
        self.current = True
        self.sent = []

    def invoke(self, *, clauses=None, consent=True, batch=True, stale=False):
        def transport(req):
            self.assertEqual(req.url.path, "/v1/embeddings")
            req_body = json.loads(req.content)
            self.sent.append(req_body)
            self.assertEqual(req_body["model"], b.api.b.BASELINE.model)
            vectors = ["DL21016", "PE-R8"]
            if stale:
                self.current = False
            data = [dict(index=i, embedding=list(self.store.vectors[vectors[i]]))
                    for i in reversed(range(len(req_body["input"])))]
            return httpx.Response(200, json=dict(model=req_body["model"], data=data))

        with httpx.Client(base_url=BASE_URL, transport=httpx.MockTransport(transport)) as client:
            return b.search(self.store, clauses or self.inputs, as_of=ON,
                            current=lambda: self.current, rights=self.store.cards.__contains__,
                            authorize=lambda row: consent, authorize_batch=lambda group: batch,
                            client=client, batch_size=2, compact=True)

    def test_version_provenance_and_deferred(self):
        record, packet = self.invoke()
        self.assertEqual(len(self.sent), 1)
        self.assertEqual(self.sent[0]["input"], [c["query"] for c in self.inputs])
        self.assertEqual(record["version"], "b88-4.4-compact-rc2")
        self.assertEqual(record["version"], packet["version"])
        self.assertEqual(len(self.store.cards), 88)
        for obj in (packet, record):
            self.assertFalse(obj["delivery_authorized"] or obj["generation_authorized"])
        for card in packet["evidence"]:
            source = self.store.cards[card["evidence_id"]]
            self.assertTrue(card["section"])
            self.assertEqual(card["content"], source["content"])
            self.assertEqual(card["url"], source["url"])
            self.assertEqual(card["change_meta"]["as_of"], ON.isoformat())
        count = 0
        for i, (r, p) in enumerate(zip(record["clauses"], packet["clauses"], strict=True)):
            self.assertEqual(p["ref"], self.inputs[i]["ref"])
            self.assertEqual(p["ids"], r["priority_ids"])
            self.assertEqual(set(p["deferred_ids"]), set(r["ids"]) - set(p["ids"]) - set(p["scope_conflict"]))
            for key in p["deferred_ids"]:
                count += 1
                def inspect(which):
                    return b.deferred_review(self.store, record, packet, self.inputs[which], key,
                                             as_of=ON, current=lambda: self.current,
                                             rights=self.store.cards.__contains__)
                card = inspect(i)
                self.assertEqual(card["evidence"]["evidence_id"], key)
                self.assertFalse(card["generation_authorized"] or card["delivery_authorized"])
                with self.assertRaises(PermissionError):
                    inspect(1 - i)
        self.assertGreater(count, 0)

    def test_refusal_and_session(self):
        record, packet = self.invoke(consent=False)
        self.assertEqual(record["status"], "check_needed")
        self.assertFalse(packet["evidence"])
        with self.assertRaises(PermissionError):
            self.invoke(batch=False)
        self.assertFalse(self.sent)
        with self.assertRaises(PermissionError):
            self.invoke(stale=True)
        self.assertEqual(len(self.sent), 1)

    def test_partial_and_duplicate_ref(self):
        bad = [self.inputs[0], self.inputs[0]]
        with self.assertRaises(ValueError):
            self.invoke(clauses=bad)
        self.assertFalse(self.sent)
        mixed = [self.inputs[0], dict(self.inputs[1], query="내가 연금 받을 자격이 되나요?", focus=[])]
        record, packet = self.invoke(clauses=mixed)
        self.assertEqual(self.sent[0]["input"], [mixed[0]["query"]])
        self.assertEqual(record["status"], "partial_review")
        self.assertEqual(packet["clauses"][1]["status"], "restricted")
        self.assertFalse(packet["clauses"][1]["ids"])

    def test_data_and_change_binding(self):
        release = json.loads((ROOT / "release.json").read_bytes())
        self.assertEqual(release["version"], b.api.VERSION)
        self.assertEqual(release["data"]["manifest.json"], b.api.MANIFEST)
        record, _ = self.invoke()
        def show(claims):
            return b.api.highlights(record, claims, index=self.store, on=ON,
                                    recent_days=365, current=lambda: self.current)
        self.assertFalse(show([]))
        source = next(c for c in record["evidence"] if c["evidence_id"] == "DL21016")
        event = source["change_meta"]["changes"][0]
        claim = dict(claim_id="mock", status="accepted", evidence_ids=["DL21016"],
                     change_uses=[dict(evidence_id="DL21016", change_id=event["change_id"])])
        self.assertTrue(show([claim])[0]["transition"])
        self.assertFalse(show([dict(claim, status="pending")]))
        self.assertFalse(show([dict(claim, evidence_ids=[])]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
