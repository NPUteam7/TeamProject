"""RC3-only offline invariants. No credentials or external clients required."""
import unittest
from unittest.mock import patch
from datetime import date
from pathlib import Path
import example_c41 as b
from dajeongi_knowledge import relevance as r

class Safety(unittest.TestCase):
    def test_ambiguous_ages(self):
        c = dict(section="신청 › 70세 이상 제2종 면허")
        self.assertTrue(r.conflict("만 61세 2종", c))
        for question in ["70세 2종", "62세 이상 2종", "2종 62세와 70세 이상", "2종 60세면 내년에는?", "61세 1종"]:
            self.assertFalse(r.conflict(question, c))

    def test_ambiguous_verb(self):
        cards = {"a":dict(section="발급",content="결과는 전자우편으로 안내",related=[])}
        self.assertEqual(r.select("메일을 기다리면 될까요",["a"],cards,["a"]),(["a"],False))
        self.assertEqual(r.select("평균 대기 시간",["a"],cards,["a"]),([],True))
        self.assertEqual(r.select("예약을 해도 되나요",["a"],cards,["a"]),(["a"],False))

    def test_same_query_two_scopes_and_revocation(self):
        on=date(2026,12,29)
        yes=lambda *_:True
        args=dict(current=yes,authorize=yes,authorize_batch=yes,as_of=on,engine="qdrant")
        q="해당 절차에 지참할 서류를 안내해 주세요"
        clauses=[dict(ref="x",domain="driving_license",query=q),dict(ref="y",domain="basic_pension",query=q)]
        with b.api.opened(Path(__file__).parent/"data",qdrant=True) as db:
            probes=[]
            def vector(body):
                self.assertEqual(body['input'],[q])
                probes.append(body)
                return [b.api.b.Vector("live",b.api.b.BASELINE.cache_key("query",q),list(next(iter(db.vectors.values()))))]
            def invoke(compact,rights=yes):
                return b.policy.retrieve(clauses,index=db,compact=compact,rights=rights,embed_batch=vector,**args)
            with patch.object(db,"rank",wraps=db.rank) as rank:
                result=invoke(True)
                self.assertEqual([x.args[2] for x in rank.call_args_list],[10,10])
                self.assertEqual(len(probes),1)
                for item in result["clauses"]:
                    self.assertTrue(item["ids"])
                    self.assertTrue(all(db.cards[k]["domain"]==item["domain"] for k in item["ids"]))
                key=result["clauses"][0]["ids"][0]
                rights=lambda k:k!=key
                with self.assertRaises(PermissionError):
                    b.policy.review_packet(result,current=yes,rights=rights)
                limited=invoke(True,rights)
                self.assertNotIn(key,[c["evidence_id"] for c in limited["evidence"]])
                rank.reset_mock()
                base=invoke(False)
                self.assertEqual(base["version"],b.policy.VERSION)
                self.assertEqual([x.args[2] for x in rank.call_args_list],[3,3])
                clauses[0].update(strict_region=True,region="미등록지역")
                self.assertFalse(invoke(True)["clauses"][0]["ids"])

if __name__=="__main__":
    unittest.main(verbosity=2)
