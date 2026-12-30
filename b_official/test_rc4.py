"""Offline RC4 contract checks. Never send synthetic vectors over the network."""
from datetime import date
from pathlib import Path
import unittest
import example_c41 as b
from dajeongi_knowledge import specificity as s

class RC4(unittest.TestCase):
    def test_scope(self):
        self.assertTrue(s.outside("새 휴대폰의 색상을 알려 주세요", .31))
        for text in ("[문맥] 이전 요청입니다", "몇 장?", "연금 지급 내역을 확인하고 싶어요", "검진 결과는 어디서 조회하나요"):
            self.assertFalse(s.outside(text, .2))
        self.assertFalse(s.outside("새 휴대폰의 색상을 알려 주세요", .7))

    def test_specificity(self):
        cards = {"t":dict(kind="table", section="대상별 검사항목", content="검사 주기"),
                 "l":dict(kind="law",section="총칙",title="건강보험 안내",content="일반 조항")}
        for q, expected in [("검사항목을 알고 싶어요",["t"]),
                           ("보험 가입 조건과 검사항목",["t","l"])]:
            self.assertEqual(s.focus_packet(q,list(cards),cards), (expected,False))
        self.assertEqual(s.focus_packet("예약 잔여 좌석",list(cards),cards),([],True))

    def test_restoration(self):
        cards={"a":dict(section="지급 신청 방법",content="기타"),
               "b":dict(section="지급의 신청 방법",content="신분 확인"),
               "c":dict(section="비용",content="신분 확인")}
        for picked,expected in [([],["b"]),(["b"],[])]:
            self.assertEqual(s.additions("연금 신청 서류",cards,picked,"basic_pension"),expected)
        self.assertEqual(s.additions("연금 신청 서류",{},[],"basic_pension"),[])

    def test_rights_on_additions(self):
        yes=lambda *_: True
        q="연금 신청에 지참할 서류와 신청 자격"
        clauses=[dict(ref="req",domain="basic_pension",query=q,focus=[])]
        with b.api.opened(Path(__file__).parent/"data",qdrant=True) as db:
            def inject(body):
                return [b.api.b.Vector("live",b.api.b.BASELINE.cache_key("query",q),list(next(iter(db.vectors.values()))))]
            def run(rights):
                return b.policy.retrieve(clauses, index=db, as_of=date(2026,12,29),
                    current=yes, rights=rights, authorize=yes, authorize_batch=yes,
                    embed_batch=inject, engine="qdrant",compact=True)
            result=run(yes)
            self.assertEqual(result["version"],"b88-4.4-compact-rc4")
            row=result["clauses"][0]
            additions=set(row["priority_ids"])-set(row["rank"])
            self.assertTrue(additions)
            rights=lambda k:k not in additions
            limited=run(rights)
            self.assertFalse(additions.intersection(limited["clauses"][0]["ids"]))
            with self.assertRaises(PermissionError):
                b.policy.review_packet(result,current=yes,rights=rights)

if __name__=="__main__":
    unittest.main(verbosity=2)
