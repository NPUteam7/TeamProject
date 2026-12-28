"""Opt-in B/C candidate. No evaluation cases, external I/O or implicit answer approval."""
from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
import json
import re

from dajeongi_knowledge.generation_eval import wire
from dajeongi_knowledge.notice_policy import unsafe

POLICY = """항목마다 allowed_ids 안의 근거만 인용하세요. 질문의 전제는 증거가 아닙니다.
대상에 맞는 별도 규정과 예외를 먼저 대조하고 일반 원칙을 그대로 적용하지 마세요. 조건과 부정, 행동 순서를 함께 보존하세요.
개인 안내와 일반 제도의 시점이 다르면 각각 문서 연도와 시행일을 구분해 주세요. 최신 여부를 단정하지 마세요.
자료가 직접 밝힌 확인 한계는 근거와 함께 설명하세요. 단순히 정보가 없으면 그 항목은 주장 대신 held에 넣으세요."""

# A bounded link between adjacent official requests, never an authorization by score.
EXCEPTION = re.compile(r"불구하고|다만|제외|예외|대신")
NEGATIVE = re.compile(r"않|아니|없|불가|제외|금지|면제|못하")
LIMIT = re.compile(r"(?:명시|기재|표시|기록|확인|안내|포함).{0,14}(?:없|않|불가|어렵|못)")
URL = re.compile(r"(?:https?://|www\.)\S+|[\w.-]+\.(?:kr|com|org|net)\b\S*",re.I)


def period(s):
    if s["source_type"]=="captured":
        y=s.get("doc_year")
        return f"촬영 안내문 {y}년 자료" if y else "촬영 안내문"
    start=s.get("effective_from")
    if start:
        return f"공식 자료 {start} 시행"
    y=s.get("reference_year")
    return f"공식 자료 {y}년 기준" if y else "공식 자료, 적용 시점 미확인"


def related(left, right, text):
    if not re.search(r"같|마찬가지|비교|달라|다른|역시|경우|어떻",text):
        return False
    # Require a specific subject in an exception statement, not generic domain overlap.
    subjects={re.sub(r"(?:에도|이라면|은|는|이|가|도|의|을|를)$","",w)
              for w in re.findall("[가-힣]+",text)}
    prior=left.get("quote","")
    return (left.get("document_version") and left["document_version"]==right.get("document_version")
            and left["source_domain"]==right["source_domain"]
            and any(EXCEPTION.search(line) and any(len(w)>=3 and w in line for w in subjects)
                    for line in prior.splitlines()))


def candidate(body,binding):
    """Keep the exact ordered evidence. Use a single scope for prompt and validation."""
    out,link=deepcopy(body),deepcopy(binding)
    sources,checks,traces=link["sources"],link["checks"],link["traces"]
    data=json.loads(out["messages"][1]["content"])
    ordered=[e["id"] for e in data["evidence"]]
    if len(set(ordered))!=len(ordered) or set(ordered)!=sources.keys():
        raise ValueError("source binding")
    previous=None
    for item,c in zip(data["items"],checks,strict=True):
        if (item["item"],item["source"],item["rule"])!=(c["request_id"],c["source"],c["rule"]):
            raise ValueError("item binding")
        ids=[]
        if c["rule"]=="verify":
            if item["question"]!=c["text"]:
                raise PermissionError("question mismatch")
            ids=[i for i in ordered if sources[i]["source_type"]==c["source"]
                 and (c["source"]=="captured" or i in c.get("candidate_ids",()))]
            if c["source"]=="official" and previous and previous["source"]=="official":
                near={h["id"] for h in traces[c["trace"]]["candidates"] if h["rank"]<=4
                      and h["time_check"] in ("unverified","historical_review")}
                # Only the adjacent clause's original first candidate, no transitive sharing.
                for key in previous["own_ids"][:1]:
                    if (key in near and key not in ids
                            and any(related(sources[key],sources[i],item["question"]) for i in ids)):
                        c["shared_id"]=key
                        ids.append(key)
            if not ids:
                raise PermissionError("empty scope")
        c["own_ids"]=[i for i in ids if i!=c.get("shared_id")]
        item["allowed_ids"]=c["candidate_ids"]=ids
        previous=c
    data["source_periods"]={k:period(sources[k]) for k in ordered}
    out["messages"][0]["content"]+="\n"+POLICY
    out["messages"][1]["content"]=wire(data).decode()
    link["body_sha256"]=sha256(wire(out)).hexdigest()
    return out,link


def extract_pin(key,source):
    return sha256(wire([key,source["document_version"],source["parts"]])).hexdigest()


def baseline(body, binding):
    """Original wire including original IDs. Scope stays in trusted local state."""
    out, link = deepcopy(body), deepcopy(binding)
    data = json.loads(out["messages"][1]["content"])
    sources = link["sources"]
    ordered = [row["id"] for row in data["evidence"]]
    if len(set(ordered)) != len(ordered) or set(ordered) != sources.keys():
        raise PermissionError("source binding")
    for row in data["evidence"]:
        if sources[row["id"]]["source_type"] != row["source"]:
            raise PermissionError("source mismatch")
    for item, c in zip(data["items"], link["checks"], strict=True):
        question = c["text"] if c["rule"]=="verify" else "별도 보류"
        if item != dict(item=c["request_id"],source=c["source"],rule=c["rule"],question=question):
            raise PermissionError("item binding")
        ids = [k for k in ordered if sources[k]["source_type"]==c["source"]
               and (c["source"]=="captured" or k in c.get("candidate_ids",()))]
        if c["rule"]=="verify" and not ids:
            raise PermissionError("empty scope")
        c["candidate_ids"] = ids if c["rule"]=="verify" else []
    link["body_sha256"]=sha256(wire(out)).hexdigest()
    return out, link


def _registry():
    from pathlib import Path
    raw = Path(__file__).with_name("excerpt_scope.json").read_bytes()
    if sha256(raw.replace(b"\\r\\n",b"\\n")).hexdigest() != "e5648bc9c7b6d7464206a2a2f1b30fad047bc62257fb8692d6f36a9a9e60fef2":
        raise PermissionError("excerpt scope changed")
    return json.loads(raw)


def in_scope(key, source):
    """Eligibility for review only. No right to send without a fresh grant."""
    record = _registry().get(key)
    fingerprint = sha256(json.dumps(source,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
    return bool(record and record["sha256"]==fingerprint and record["source_id"]==source["source_id"]
                and record["version"]==source["document_version"] and record["url"]==source["url"]
                and record["section"]==source["section"])


def requirements(link):
    """Official extraction rights must cover each exact excerpt, not just its publisher."""
    pins=[]
    for k,s in link["sources"].items():
        if s["source_type"]=="captured":
            continue
        if (s["source_type"]!="official" or not in_scope(k,s)
                or not s["direct_quote_complete"] or not s.get("url")
                or any(p["kind"] in ("table","formula") for p in s["parts"])):
            raise PermissionError("unsupported transfer")
        pins.append(extract_pin(k,s))
    return tuple(sorted(pins))


@dataclass(frozen=True)
class AnswerGrant:
    fingerprint: str
    excerpts: tuple[str,...]
    privacy_checked: bool
    transfer_approved: bool
    scope_checked: bool


@dataclass(frozen=True)
class ClaimCheck:
    """Independent C verdict on exact citations, applicability and contrary evidence."""
    position: int
    ids: tuple[str, ...]
    supported: bool
    applicable: bool
    exceptions_checked: bool


@dataclass(frozen=True)
class Decision:
    """C's independent semantic decision for one item, bound to one reviewed draft."""
    review_pin: str
    item: int
    state: str
    claims: tuple[ClaimCheck, ...] = ()


def checked_group(group, decision):
    if len(group) != len(decision.claims):
        return False
    return all(type(v) is ClaimCheck and type(v.position) is int and v.position==x["position"]
               and v.ids==tuple(x["ids"]) and v.supported is True and v.applicable is True
               and v.exceptions_checked is True
               for x,v in zip(group,decision.claims,strict=True))


def annotate(review,packet,checks,ticket):
    if review["state"]!="unverified":
        return
    for c in review["claims"]:
        text=c["text"]
        raw=" ".join(r.get("derived_text") or r["quote"] for r in c["references"])
        c["flags"]=[name for name,test in (
            ("number",c["number_mismatch"]),("exception_review",EXCEPTION.search(raw)),
            ("polarity_review",bool(NEGATIVE.search(raw))!=bool(NEGATIVE.search(text))),
            ("limit_review",LIMIT.search(text))) if test]
    # C checks all supplied passages for exceptions, including uncited ones. Local only.
    review["review_material"] = dict(checks=deepcopy(checks),sources=deepcopy(packet["sources"]))
    review["review_pin"]=sha256(wire([ticket.request_id,review["claims"],review["held"],
                                      review["review_material"]])).hexdigest()
    review["complete_capture"]=packet["coverage"]["input_complete"]


def present(review,checks,decision,confirmed):
    """Only trusted C decisions can release claims. B returns a proposal for the current ticket."""
    if review["state"]!="unverified":
        return dict(status="technical",approved=False,items=[],screen=["안내를 준비하지 못했어요. 잠시 뒤 다시 시도해 주세요."],
                    tts=["안내를 준비하지 못했어요. 잠시 뒤 다시 시도해 주세요."])
    rows=[]
    for c in checks:
        i=c["request_id"]
        group=[x for x in review["claims"] if x["item"]==i]
        d=decision(i)
        accepted=(type(d) is Decision and d.review_pin==review["review_pin"] and type(d.item) is int
                  and d.item==i and d.state in ("supported","explicit_limit","not_stated"))
        label=f'안내 항목 {i}번 ' + ("촬영 안내" if c["source"]=="captured" else "일반 안내")
        # Safe display names for existing intent categories. No raw question fragments.
        topic={"location":"장소","deadline":"일정","general_fee":"비용","parking_fee":"주차 비용",
               "education_fee":"교육 비용","exam_fee":"검사 비용","renewal_fee":"갱신 비용",
               "materials":"준비물","eligibility":"대상"}.get(c["item"])
        if topic:
            label+=" · "+topic
        refs={k:s for x in group for k,s in zip(x["ids"],x["references"],strict=True)}
        requires_check = c["source"]=="official" and "review_material" in review
        if c["rule"]=="withhold":
            state="restricted" if c["source"]=="restricted" else "insufficient"
        elif (accepted and d.state=="not_stated" and confirmed and c["source"]=="captured"
              and review["complete_capture"]):
            # Only the trusted review of the entire capture can establish absence.
            # Never quote the draft as evidence of its own absence.
            state="not_stated"
        elif i in review["held"]:
            state="insufficient"
        elif (accepted and d.state!="not_stated" and group and not any(x["number_mismatch"] for x in group)
              and (not requires_check or checked_group(group,d))
              and not any(unsafe(x["text"]) for x in group)
              and (d.state=="explicit_limit" or not any("limit_review" in x["flags"] for x in group))):
            state=d.state
        else:
            state="review"
        released=state in ("supported","explicit_limit")
        if released:
            prefix=" / ".join(dict.fromkeys(period(s) for s in refs.values()))
            if c["source"]=="official":
                prefix+=". 현재 적용 여부는 확인이 필요해요"
            sentence=prefix+". "+" ".join(x["text"] for x in group)
        else:
            sentence={"restricted":"이 요청은 안내할 수 없어요.",
                "insufficient":"확인한 자료만으로는 알기 어려워요. 담당 기관에 문의해 주세요.",
                "not_stated":"확인한 안내문에 적혀 있지 않아요. 발송 기관에 문의해 주세요.",
                "review":"근거를 더 확인해야 해요. 원문을 보거나 담당 기관에 문의해 주세요."}[state]
        # Never read an unverified model claim or an arbitrary OCR passage as fallback.
        # Point to reviewed official metadata only. Exact source stays separate on screen.
        if state=="review" and requires_check:
            pointers = list(dict.fromkeys(s["title"]+" "+s["section"] for k,s in refs.items()
                                          if in_scope(k,s)))
            if pointers:
                sentence += " 확인할 공식 자료는 " + ", ".join(pointers) + "입니다."
        rows.append(dict(item=i,clause_index=c.get("trace"),state=state,held=not released,model_held=i in review["held"],
                         source_ids=list(refs),source_role="citation" if released else "review_only",
                         display=label+". "+sentence,speech=label+". "+URL.sub("안내된 사이트 ",sentence),
                         sources=[{k:s.get(k) for k in ("title","page","segment_id","section","agency","url",
                                 "doc_year","reference_year","effective_from","effective_to","quote","derived_text",
                                 "parts","document_version")}
                                  for s in refs.values()]))
    return dict(status="held" if all(x["held"] for x in rows) else
                "partial" if any(x["held"] for x in rows) else "reviewed",
                approved=False,items=rows,screen=[x["display"] for x in rows],tts=[x["speech"] for x in rows])
