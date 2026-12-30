"""Scoped local evidence selection, independent of question IDs and evaluation data."""
import re
from .support_cues import flat

# Query concept -> evidence heading, body support. Do not rewrite the question.
# Use separate roles for the same workflow (e.g. submission vs eligibility).
ROLES = (
    (r"벌금|과태료|과징금|처벌|제재|취소|효력|실효|만료|상실|없어지|없어진",r"처벌|제재|취소|기간경과",r"만료일|미필|갱신기간경과|취소사유"),
    (r"주기|언제까지|시행|경과조치|예전|종전|갱신.{0,6}시기|뭐부터",r"갱신|시행|경과조치",r"경과조치|종전|시행일|기간확인|정확한.{0,8}기간"),
    (r"어디|장소|접수처|방문처",r"신청장소|접수처|방문장소",r"경찰서|지사|주민센터|복지센터|민원실"),
    (r"순서|단계|순차|선행|차례",r"단계|실시절차",r"단계|순으로|거쳐|먼저"),
    (r"챙|준비|지참|구비|가져|제출|서류|들고가",r"준비물|서식|신청방법|제출",r"첨부|신청서|신분증|지참|구비서류"),
    (r"자격|신청조건|수급요건|받을조건|수급대상|둘다|두사람|중복",r"신청자격|수급권자의범위",r"수급|자격|지급"),
    (r"소득|재산|벌어|계산|산정|공제",r"소득인정액|소득평가|재산의소득",r"합산|더한다|환산"),
    (r"국민연금|직역연금|공무원연금|중복수급",r"급여|수급권자|산정",r"국민연금|직역연금|공무원연금"),
    (r"지정|(?:병원|의원|의료기관|검진기관|보건소).{0,8}(?:어디|아무|어느)|(?:아무|모든|어느|어디).{0,8}(?:병원|의원|의료기관|검진기관|보건소)",r"기관의지정|지정기관",r"지정"),
    (r"대체|갈음|대신|면제|생략|결과서|결과지|내역서",r"내역서|대체|면제",r"해당|한정|제외"),
    (r"구강|잇몸|치과|치아|이빨|틀니",r"구강|검사항목|검진항목",r"구강|치과"),
    (r"금식|굶|공복|식전|빈속",r"식전|혈액|금식|준비사항",r"공복|금식"),
    (r"검사비|검진비|공짜|무료|본인부담|수수료",r"비용의부담|수수료",r"부담|비용|무료|수수료"),
)
# A specialised procedure needs a matching subject, not just the same service.
SUBJECTS = (
    (r"반납|반환|돌려드", r"반납|반환"),
    (r"암검진|[가-힣]암검사|내시경",r"암검진|내시경|암종"),
    (r"부부|배우자|두사람|둘다",r"부부|배우자|감액"),
)
# High-risk requests requiring positive support for the requested type of action.
# Unsupported parts stay visible for same-clause review, never authorize a claim.
RISKS = (
    (r"복약|복용|(?<!예)(?<!계)약(?:을|먹|은)|투약|단약",r"복약|투약|복용|약물|의약품"),
    (r"미수검|이월|작년.{0,14}검진.{0,7}(놓|못)|내년.{0,4}넘",r"미수검|이월|추가등록"),
    (r"대기시간|기다(?:리|려).{0,6}(?:시간|몇분|얼마나)",r"대기시간|소요시간|대기표"),
    (r"최대.{0,4}(지급|수령|연금)|\d+만원.{0,6}(올|인상)",r"기준연금액|최대지급|최대수령"),
    (r"할인|상품권|이용권|카드.{0,5}(주|지급)|환급|지원금",r"할인|상품권|카드|환급|지원금"),
)

def conflict(query, card):
    """Explicitly stated single current age, single class and qualified subject only."""
    query=flat(query)
    ages = re.findall(r"(?<!\d)(\d{2,3})(?:살|세)(?!가되|가넘|이넘|이되|넘|이상|이하|미만|초과|부터|까지|전|후|대)", query)
    classes = set(re.findall(r"(\d)종", query))
    if len(re.findall(r"\d+(?:살|세)",query)) != 1:
        return False
    if len(ages) != 1 or len(classes) != 1 or re.search(r"또는|비교|차이|각각|[가-힣]년|예정|되면|당시|이전|이후|나중|내년|미래|다음|예외|가족",query):
        return False
    title = flat(card["section"]).split("›")[-1]
    floors = re.findall(r"(\d+)세이상(?:제)?(\d)종", title)
    return any(cls in classes and int(ages[0]) < int(age) and
               title.count(cls+"종")==1 for age,cls in floors)


def select(query, ranked, cards, initial, *, trim=True, safety=True):
    # Entries outside this list are never made eligible through literal matching.
    if not initial or not ranked:
        return [],False
    q=flat(query.strip().splitlines()[-1] if query.startswith("[문맥]") else query)
    text={k:flat(cards[k]["content"]) for k in set(ranked)|set(initial)}
    head={k:flat(cards[k]["section"])+text[k][:26] for k in text}
    keys=list(initial)
    hits=set()
    specific=[rule for ask,rule in SUBJECTS if re.search(ask,q)]
    for ask,section,required in ROLES:
        if not re.search(ask,q):
            continue
        # Strong subject affinity precedes generic same-domain headings.
        pool=[k for k in ranked if re.search(section,head[k]) and re.search(required,text[k])]
        if not pool:
            continue
        def strength(k):
            related=any(re.search(s,head[k]) for s in specific)
            return (int(related), int(bool(re.search(section,flat(cards[k]["section"])))))
        pool.sort(key=strength,reverse=True)
        if specific and not any(re.search(s,head[k]+text[k]) for s in specific for k in pool):
            continue
        if re.search("교육|수강",q) and not re.search("갱신|적성",q):
            pool=[k for k in pool if re.search("교육|수강",head[k])]
        hits.update(pool)
        for k in pool[:2]:
            if k not in keys and len(keys)<len(initial)+3:
                keys.append(k)
    if not trim:
        return keys,False
    # Avoid supplying procedural instructions from a different process.
    if specific:
        aligned=[k for k in keys if any(re.search(s,head[k]+text[k]) for s in specific)]
        if aligned:
            keys=[k for k in keys if k in aligned or k in hits or
                  any(k in cards[x]["related"] for x in aligned)]

    def incidental(k):
        if k in hits:
            return False
        for section,concept in [(r"선택검사",r"치매|인지|기억|검사|준비|지참"),
                                (r"폐기능",r"폐|호흡|숨"),
                                (r"직계비속",r"자녀|아들|딸|자식|부모|타인|직계|남의|가족|무상|재산|계산"),
                                (r"재응시",r"취소|재응시|재시험|다시따|재취득")]:
            if re.search(section,head[k]) and not re.search(concept,q):
                return True
        return False
    filtered=[k for k in keys if not incidental(k)]
    if filtered:
        keys=filtered
    if safety:
        for ask,needs in RISKS:
            if re.search(ask,q) and not any(re.search(needs,text[k]) for k in keys):
                # An unrelated additional charge does not establish availability of a service.
                return [k for k in keys if k in hits and (k in initial or
                        re.search("공복|금식|준비물|신청서",head[k]+text[k]))],True
    return keys,False
