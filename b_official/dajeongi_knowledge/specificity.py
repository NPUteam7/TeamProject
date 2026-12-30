"""Procedure-specific support for compact packets. No user-state inference or model call."""
import re
from .support_cues import flat

# Hints about the service in the unmodified clause, including inherited context.
_SERVICE = re.compile(
    r"면허|운전|적성|갱신기간|안전교육|교통교육|경찰서|과태료|연금|수급|소득|재산|공제|자산|금융|부동산|토지|주택|농지|급여|감액|가구|기초생활|"
    r"검진|검사|병원|의원|진단|내시경|선별|의료|보건소|치매|신청|접수|심사|탈락|이월|수검|통지"
)

def outside(query, best):
    """Advisory only. Keep record available to C for short/elliptical turns."""
    return (best < 0.45 and len(flat(query)) >= 10
            and not _SERVICE.search(flat(query)) and not query.startswith("[문맥]"))

# Map requested procedural role to an independently corroborated passage.
# Match both its topic and operative text. Never use this for authorization.
_RESTORE = (
    (r"소급|밀린|미지급|신청전|못받|한꺼번|몰아서",
     r"지급시기|지급및지급", r"지급|개시"),
    (r"재신청|다시신청|이력관리",r"선정기준액",r"해당연도|매년조정"),
    (r"신청자격|수급자격|수급요건|수급조건",r"수급권자의범위",r"선정기준액"),
    (r"구비|서류|가져가|지참|챙겨",r"지급의신청방법|지급신청서등의서식",r"신분|신고서"),
    (r"주의|유의|준비사항|검진전|준비할",r"혈액검사",r"식전검사"),
)

def additions(query, entries, selected, domain):
    q=flat(query.strip().splitlines()[-1])
    if domain=="basic_pension" and not re.search("신청|접수|수급|지급|연금|소급",flat(query)):
        return []
    if domain=="driving_license":
        return []
    if domain=="health_screening" and (not re.search("검진|검사",q) or re.search("암검진|내시경|영유아",q)):
        return []
    bonus=[]
    for ask,heading,body in _RESTORE:
        if not re.search(ask,q):
            continue
        if "지급시기" in heading and not re.search("신청|지급|소급|밀린|미지급",flat(query)):
            continue
        for k,c in entries.items():
            if re.search(heading,flat(c["section"]+c["content"][:32])) and re.search(body,flat(c["content"])):
                if k not in selected and k not in bonus:
                    bonus.append(k)
                if not re.search("지급신청서",heading):
                    break
    return bonus[:3]

def focus_packet(query, selected, cards, *, strong=False):
    """Only demote an adjacent topic if the specific task is supported."""
    q=flat(query.strip().splitlines()[-1])
    context=flat(query)
    def ask(pattern):return re.search(pattern,q)
    def head(k):return flat(cards[k]['section'])+flat(cards[k]['content'][:36])
    def has(k,pattern):return bool(re.search(pattern,head(k)))
    def any_topic(pattern):return any(has(k,pattern) for k in selected)
    exclude=[]
    # A voluntary surrender is different from turning in the old licence on renewal.
    if ask("반납|반환|돌려드") and not ask("갱신|교체|재발급") and any_topic("자진반납|반납제도"):
        exclude.append("운전면허증의갱신|정기적성검사")
    if ask("개정|바뀌|달라|종전|시행|경과조치") and any_topic("개정문|경과조치") and not re.search("교육|수강|강의",context):
        exclude.append("교통안전교육|교육대상")
    if ask("적성검사") and not ask("갱신|비교|차이") and any_topic("적성검사"):
        exclude.append("2종면허[(]갱신")
    if ask("부부|배우자|둘다|두사람") and ask("깎|감액|줄어") and any_topic("감액"):
        if not ask("재산|소득|동의|기준액|자격"):
            exclude.append("선정기준액|모의계산|재산수준|동의|수급이가능")
    if ask("입금|며칠|공휴일|지급일|들어오|들어와") and not ask("언제부터|신청|개시|정지|금액|얼마|지급액") and any_topic("지급방법"):
        exclude.append("지급시기|몇년생")
    if ask("공제|근로소득|소득평가|소득환산") and any_topic("소득인정액구성") and not ask("선정|수급|자격"):
        exclude.append("연도별선정기준액|대비|중위소득|선정기준액단독")
    if ask("재신청|다시신청") and any_topic("이력관리") and not ask("생일|나이|연령|몇년생"):
        exclude.append("몇년생|대비")
    if ask("방문|거동|직접와|집으로|찾아|지사|창구") and any_topic("신청서접수|어떻게신청") and not ask("온라인|동의|배우자"):
        exclude.append("배우자동의|추후제출")
    if ask("혈당|금식|굶|공복") and any_topic("혈액검사") and not ask("서류|신분증|준비물|비용|부담|유료|대상|검진표"):
        exclude.append("실시절차|재발급|검진비용의부담")
    if ask("구강|치과|치아|틀니|병원|지정기관|의원") and not ask("조회|확인서|종이|안내문|검진표|분실|대상|자격|준비") and any_topic("지정|검사항목"):
        exclude.append("재발급")
    cancer=re.findall(r"(폐암|대장암|간암|위암|유방암|자궁경부암)",q)
    if cancer and any_topic("암종별") and not ask("일반|같이|동시|피부양|가입"):
        if not set(cancer)&{"대장암","위암"} and not ask("비용|추가|수면|내시경"):
            exclude.append("위암·대장암")
    # Separate a test-specific schedule from the umbrella insurance provisions.
    # Retain eligibility/insurance authorities for mixed requests or a change of scope.
    specific_exam = any(cards[k]["kind"] == "table" and re.search(
        "검사|검진", cards[k]["section"]) for k in selected)
    test_question = cancer or ask("검사항목|시행항목|검사가|인지|치매|골밀도|청력|간염|폐기능")
    preserve = ask("보험|가입|자격|법령|조항|사무직|직장|피부양|지역|공단|의무|기관|비용|무료|공짜|부담|조회|우편|통보|동시|같이|결과|변경|달라|바뀌")
    generic = set()
    if specific_exam and test_question and not preserve:
        generic = {k for k in selected if cards[k]["kind"]=="law" and
                   "건강보험" in cards[k]["title"] and not any(
                        term in cards[k]["content"] for term in cancer)}
    # Live operational details require evidence of that property, not just the venue.
    for prop in ("대기시간|기다.{0,4}시간|대기인원|대기순번","잔여좌석|예약잔여|빈자리","주차가능|주차장|주차요금"):
        if ask(prop) and not ask("구비|가져|지참|필요|준비|챙기|및|그리고|어디|방법|언제부터"):
            if not any(re.search(prop, flat(cards[k]["content"])) for k in selected):
                return [],True
    if strong:
        if ask("갱신주기|몇년마다|더자주") and not ask("바뀌|개정|시행|경과") and any_topic("정기적성검사"):
            exclude.append("개정문")
        if ask("국민연금|직역연금") and any_topic("기초연금액산정") and not ask("신청|국적|연령"):
            exclude.append("신청자격")
        if ask("관할|주소지") and not ask("대리|서류|위임") and any_topic("어떻게신청|신청방법>"):
            exclude.append("지급의신청방법|지급신청서등의서식")
        if ask("감액|줄어|적게") and not ask("언제|날짜|며칠|지급일") and any_topic("감액"):
            exclude.append("지급방법")
        if ask("입실|일찍|강의실") and any_topic("교육비") and not ask("대상|자격|나이"):
            exclude.append("수강제한")
        if ask("연기|미루|미룰|입원") and any_topic("연기") and not ask("어디|방문|신체검사|서류"):
            exclude.append("신청장소")
    result=[k for k in selected if k not in generic and not any(has(k,rx) for rx in exclude)]
    return result or selected,False
