"""B-only review hints, not entailment, permissions or claims about the whole corpus."""
from collections import Counter
import re

# Split coordinated requests for intent only. Never send the fragments as new queries.
JOIN = re.compile(r"[?!？;。\n]+|,(?!\d)|\.(?!\d)|\s+(?:그리고|또한|그런데|아울러|또)\s+|"
                  r"(?P<link>\s+(?:및|또는)\s+|(?<=\w)(?:이랑|랑|하고|(?<!결)과|(?<!나)와)\s+|"
                  r"(?:(?<=이며)|(?<=인데)|(?<=인지)|(?<=고)|(?<=주되))\s+)")
DOMAIN = {"driving_license":"면허|적성검사|운전", "basic_pension":"연금",
          "health_screening":"검진|검사항목"}
EXPLICIT = re.compile(r"공식|일반\s*기준|일반적|원칙|법령|제도상|공단 기준|비교해|통상")
ANCHOR = re.compile(r"적혀|적힌|쓰여|써\s*있|나와\s*있|기재|명시|문구|표시|언급|안내되|인쇄|"
                    r"이\s*(?:문서|종이|안내|통지|편지)|안내문|안내장|편지|종이에|여기|예약|상담\s*일정")
GENERAL = re.compile(r"제도|주기|선정기준|기준액|소득인정액|법적|전국|신청\s*(?:자격|대상|방법|장소|절차)|"
                     r"연령|의무교육|평소에는|대개|보통(?!\s*(?:면허|적성))|통상|일반적|몇\s*년마다|누가\s*(?:받|신청)|[0-9]+세\s*(?:이상|부터)")
PROXY = r"대리|대신|위임"
SUBJECTS = {"education":r"교육|강의|수강|강습|강좌|수업",
            "parking":r"주차", "exam":r"신체검사|검사비", "renewal":r"갱신|재발급"}
MONEY = r"수수료|비용|요금|검사비|수강료|드는 돈|내는 돈|참가비|교육료|강의료|교육비|강습비|주차료|주차비|얼마|공짜|값|무료|돈을?\s*(?:내|들)"
DOCS = r"서류|준비물|구비|지참|챙|가져|증명서|위임장|필요한 종이"
DUE = r"기한|일정|접수일|제출일|상담일|마감|날짜|기간|언제|며칠|시한|예정일|확인일|생일|몇\s*일|그날|끝나"
ELIGIBLE = r"대상|누구|누가|처음|신규|참여자|자격"
QUALIFIER = r"예외|면제|연장|점검|제외|단서|생략|무료|공짜"
PLACE = r"어디|어느\s*곳|창구|장소|찾아갈"


def domains(text):
    return {name for name,pattern in DOMAIN.items() if re.search(pattern,"".join(text.split()))}


# Avoid turning every Korean connective into an independent request.
REQUEST = re.compile("|".join((DUE,ELIGIBLE,QUALIFIER,MONEY,DOCS,PLACE,GENERAL.pattern,
                               r"주차|층수|사진|어떻게|기준|조건|교육|발급|납부|지급|경찰서|시험장")))


def clauses(text, *, connected=False):
    parts = []
    start = 0
    for boundary in JOIN.finditer(text):
        left = text[start:boundary.start()].strip()
        if boundary["link"]:
            right = text[boundary.end():]
            if connected:
                # Never borrow a request from the next sentence to split this one.
                right = re.split(r"[?!？;。\n]|[,.](?!\d)", right, maxsplit=1)[0]
                # Korean reported or progressive predicates can span a space.
                if left.endswith("고") and (left.endswith(("다고","라고","냐고","자고"))
                                           or re.match(r"(?:있|계시)", right)):
                    continue
            # Preserve shared predicates and trailing qualifiers as contiguous
            # source text. A domain change or explicit source starts a new scope.
            if left.endswith("인지") and EXPLICIT.match(right) and not domains(right):
                continue
            if not (REQUEST.search(right) or ANCHOR.search(right) or EXPLICIT.search(right)):
                continue
            if not (REQUEST.search(left) or ANCHOR.search(left) or EXPLICIT.search(left)):
                continue
        if left:
            parts.append(left)
        start = boundary.end()
    if text[start:].strip():
        parts.append(text[start:].strip())
    return parts


def general(part, inherited=False):
    if EXPLICIT.search(part):
        return True
    if ANCHOR.search(part):
        return False
    process = (domains(part) and re.search(r"신청|접수|갱신",part)
               and re.search(r"어디|어떻게|대상|가능|어느\s*곳|어느\s*기관",part))
    # A generic continuation ("신청 방법") stays with the notice. A new
    # domain and a general request, or explicit norms, can override that scope.
    if inherited and not domains(part):
        return bool(re.search(r"보통(?!\s*(?:면허|적성))|대개|전국|선정기준|중위소득|제도|법적|평소에는|몇\s*년마다|의무교육",part))
    return bool(GENERAL.search(part) or process or
                (domains(part) and re.search(SUBJECTS["education"],part) and re.search(PLACE,part)))


def intents(question, *, connected=False):
    """Use the same source decisions for routing and item checks."""
    parts = clauses(question, connected=connected)
    # A trailing document reference can scope a preceding list, too.
    local = bool(parts and ANCHOR.search(parts[-1]))
    for part in parts:
        explicit_local = bool(ANCHOR.search(part))
        official = general(part, inherited=local)
        yield part, official
        if explicit_local or official:
            local = explicit_local and not official


def requests(question, attached, official, *, connected=False):
    items = []
    for part, is_general in intents(question, connected=connected):
        source = "official" if not attached or (official and is_general) else "captured"
        kinds = []
        if re.search(DUE,part):
            kinds.append("deadline")
        if re.search(r"주기|몇\s*년마다",part):
            kinds.append("cycle")
        if re.search(ELIGIBLE,part):
            kinds.append("eligibility")
        if re.search(QUALIFIER,part) and not re.search("진단서",part):
            if re.search(r"점검|연장|기한",part):
                kinds.append("deadline_exception")
            elif re.search(r"면제|무료|공짜",part) and not re.search(DOCS,part):
                kinds.append("fee_exception")
            else:
                kinds.append("exception")
        if re.search(r"기준액|중위소득|인상액",part):
            kinds.append("threshold")
        elif re.search(MONEY,part):
            subject = next((k for k,v in SUBJECTS.items() if re.search(v,part)), "general")
            kinds.append(subject+"_fee")
        if re.search(DOCS,part) and not re.search(r"사진|진단서",part):
            kinds.append("proxy_documents" if re.search(PROXY,part) else "materials")
        if re.search(PLACE,part) or re.search(r"몇\s*층|층수|경찰서|시험장",part):
            kinds.append("parking_floor" if "주차" in part and "층" in part else "location")
        if re.search(r"신청\s*(?:방법|절차)|어떻게\s*(?:신청|접수)",part):
            kinds.append("procedure")
        if (re.search(r"발급|납부|지급",part) and re.search(r"증명|적혀|기재|표시",part)
                and (not re.search(MONEY,part) or re.search(r"완료|증명",part))):
            kinds.append("record_of_outcome")
        if re.search(r"사진",part):
            kinds.append("photo")
        for kind in kinds or ["other"]:
            items.append((source,kind,part))
    return items


AMOUNT = r"(?:\d[\d,]*|[일이삼사오육칠팔구십백천]+)\s*[십백천만억]*\s*원"
PRICE = re.compile(AMOUNT+r"|무료|공짜|내지 않|면제|(?:비용|수강료|요금|수수료).{0,8}없")
OTHER_CHARGE = re.compile(r"과태료|범칙금|벌금|연체료|위약금|벌칙")


def fee_match(kind, line, text):
    """Return strong / tentative / absent within one statement, never across rows."""
    if not PRICE.search(line) or re.search(r"미정|추후",line):
        return None
    subject = SUBJECTS.get(kind[:-4])
    if not subject:
        return "strong" if re.search(MONEY+"|금액",text) else None
    if not re.search(subject,text):
        return None
    # Heading context must not lend its subject to another charge in the body.
    match = re.search(r"(?:"+subject+r")\s*(?:비용|수수료|요금|비|료|수강료|참가비)?"
                      r"\s*(?:는|은|이|가|:|：|\|)?\s*(?:무료|"+AMOUNT+r")",text)
    if match and not re.search(r"면제되지|무료가 아|아닙|아닌|제외|경우에만",line):
        return "strong"
    if kind=="education_fee" and re.search(r"(?:검사|발급)\s*(?:비|료|요금|수수료)",line):
        return None
    if OTHER_CHARGE.search(line) or any(re.search(pattern,line) for name,pattern in SUBJECTS.items()
                                      if name!=kind[:-4]):
        return None
    if re.search(subject,line) and re.search(MONEY+r"|금액|부담금|면제|내지 않|"+AMOUNT,line):
        return "tentative"
    return None


def support(kind, row):
    # Compare values on the same line/statement. Do not inherit a fee from a neighbouring tariff.
    bodies = [p["passage"] for p in row["parts"]] if row["source_type"]=="official" else [row["text"]]
    tentative = False
    for body in bodies:
        for line in re.split(r"[\n;。!?]|\.(?!\d)",body):
            if not line.strip():
                continue
            text = line if row["source_type"]=="official" else row["section"]+" "+line
            if kind.endswith("_fee"):
                match = fee_match(kind,line,text)
                if match=="strong":
                    return True
                tentative |= match=="tentative"
            elif kind=="proxy_documents":
                if not re.search(PROXY,text) or re.search(r"(?:대리|대신|위임).{0,12}(?:불가|금지|못합|안 됩)",text):
                    continue
                if re.search(r"위임장|증명서|신분증|확인표|구비서류|동의서",line):
                    return True
                if re.search(PROXY,line) and re.search(r"제출|지참|필요|구비|챙겨|가져",line):
                    tentative = True
            elif kind=="parking_floor":
                if "주차" in text and re.search(r"\d+\s*층",line):
                    return True
            elif kind=="threshold":
                if re.search(r"기준액|중위소득|가구",text) and re.search(r"\d+\s*만\s*원|\d{4}년",line):
                    return True
            elif kind=="deadline":
                if re.search(DUE+"|까지|한 달 전|이내",text) and re.search(r"\d+\s*(?:월|일|시|개월|년)|한 달 전",line):
                    return True
            elif kind=="eligibility":
                if re.search(ELIGIBLE,text) and re.search(r"적용|해당|가능|이상|제외|소지자",line):
                    return True
            elif kind=="deadline_exception":
                if re.search(r"단서|단,|예외|연장|점검",text) and re.search(r"영업일|까지|연기|연장",line):
                    return True
            elif kind=="fee_exception":
                if re.search(r"무료|(?:요금|비용|금액|수수료).{0,15}면제|면제.{0,12}(?:원|비용)",line):
                    return True
            elif kind=="exception":
                if re.search(QUALIFIER+"|단,|다만|경우에만",line):
                    return True
            elif kind=="materials":
                if re.search(DOCS,text) and re.search(r"신청서|신분|확인표|면허증|원본|위임장|증명서|서류\s*\d",line):
                    return True
            elif kind=="record_of_outcome":
                if re.search(r"발급|납부|지급",line) and re.search(r"증명|적혀|기재|표시",line):
                    return True
            elif kind=="photo":
                if "사진" in text and re.search(r"\d+\s*매",line):
                    return True
            elif kind in ("location","procedure"):
                if re.search(r"창구|지사|시험장|복지로|센터|민원실|접수처|정류장|출구",line):
                    return True
    return "tentative" if tentative else False


def checks(specs, evidence, mode, blocked, warnings):
    results = []
    counts = Counter((src,kind) for src,kind,_ in specs)
    for index,(source,kind,part) in enumerate(specs,1):
        scoped = [e for e in evidence if e["source_type"]==source]
        scope = ("full_context" if source=="captured" and mode=="full_context" else "candidates")
        matches = [(e["evidence_id"],support(kind,e)) for e in scoped]
        refs = [key for key,matched in matches if matched]
        if blocked or source=="restricted" or (source=="official" and "domain_not_indexed" in warnings):
            state,refs = "restricted",[]
        elif refs:
            # Repeated targets or unresolved coordination require C to bind
            # the actual claim. Matching the same coarse label is insufficient.
            ambiguous = counts[source,kind]>1 or re.search(
                r"및|또는|각각|각기|하고|(?:과|와|랑)\s|(?:기한|비용|수수료).*(?:기한|비용|수수료)",part)
            strong = any(matched is True for _,matched in matches)
            state = "evidence_found" if strong and not ambiguous else "unclear"
        elif kind=="proxy_documents" and scope=="full_context" and scoped:
            # A procedural hint in a notice may warrant explanation but cannot certify a list.
            state = "unclear"
        elif not scoped or kind in {"parking_floor","proxy_documents","education_fee","parking_fee"}:
            state = "not_found"
        else:
            state = "unclear"
        results.append(dict(request_id=index,text=part,source=source,item=kind,state=state,scope=scope,refs=refs,
                            rule="withhold" if state in ("restricted","not_found") else "verify"))
    return results
