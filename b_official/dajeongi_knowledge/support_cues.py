"""Advisory retrieval for compact RC2. Never alter outbound text or authorize a claim."""
import re

# Search cues, not substitutions or facts. Keep distinct concepts for adjacent intents.
BRIDGES = (
    ("갖고 가|챙기|챙겨|가져가|가져와|들고 가|지참|준비물|구비", "준비물|구비서류|지참|첨부"),
    ("돈 내|돈이 들|돈 들어|비용|공짜|무료|수수료|얼마 내|비싼|값이", "수수료|비용|부담|무료"),
    ("언제까지|마감|기한|기간|날짜", "기한|기간|만료"),
    ("바뀌|달라졌|개정|변경|종전|예전|적용시점|시행", "시행일|부칙|경과조치"),
    ("병원|의원|의료기관|검진기관", "의료기관|검진기관"),
    ("치과|이빨|치아|구강", "구강|치과"),
    ("기억력|치매|인지", "인지|치매"),
    ("굶|빈속|공복|금식", "공복|금식|식전"),
    ("뼈|골다공|골밀도", "골밀도"),
    ("받을 조건|누가 받|자격|대상자|대상은|누가 신청", "수급권자의 범위|신청자격|대상자"),
    ("신분증|증명서|서류|결과서|결과지", "증명서|서류|결과지|내역서"),
    ("외국|해외|국외", "국외|해외"),
    ("배우자|둘 다|두 사람|부부", "배우자|부부"),
    ("집|부동산|재산", "주택|재산"),
    ("못 받|적게 받|깎|줄어|감액", "감액|지급정지"),
    ("반납|돌려주|돌려드", "반납"),
    ("진행 순|순서|절차|차례", "절차|단계|순서"),
)
TERMS = [(re.compile(a.replace(' ','')),b.split('|')) for a,b in BRIDGES]

def flat(text):
    return ''.join(text.split())


_FEE = re.compile(r"(?:비용|수수료|할인|혜택|비|요금|값|지원금|권|카드|환급|수당|보험료)$")
_TRANSACTION = re.compile(r"지원|제공|할인|돌려|환급|보조|주나|주니|줘|지급|혜택")


def refine(query, focus, row, chosen, initial, conflicts):
    """Review only evidence already fetched for the same clause. No new searches."""
    pool = [k for k in row['ids'] if k not in conflicts]
    top = [k for k in row['rank'] if k in pool]
    keys = [k for k in initial if k in pool]
    if not keys:
        return []
    # Only one hop from the initial packet. Never include unrelated scopes.
    for k in list(keys):
        for link in chosen[k]['related']:
            if link in pool and link not in keys:
                keys.append(link)
    text = flat(query)
    cues = [terms for pattern, terms in TERMS if pattern.search(text)]
    head = {k: flat(chosen[k]['section']) for k in pool}
    body = {k: flat(chosen[k]['content']) for k in pool}

    def score(k, terms):
        return max(2 if t in head[k] else 1 if t in body[k] else 0 for t in terms)

    before = len(set(initial) & set(pool))
    for terms in cues:
        if not top:
            break
        best = max(top, key=lambda k: score(k, terms))
        if score(best, terms) > max(score(k, terms) for k in keys):
            keys.append(best)
        if len(keys) - before >= 2:
            break

    # Unconfirmed specific payments stay available via record / deferred_ids.
    tokens = [flat(t) for t in focus if len(flat(t)) >= 2]
    if (_TRANSACTION.search(text) and tokens and all(_FEE.search(t) for t in tokens)
            and not any(t in head[k] or t in body[k] for t in tokens for k in keys)
            and not any(score(k, terms) for terms in cues for k in keys)):
        return []
    return keys
