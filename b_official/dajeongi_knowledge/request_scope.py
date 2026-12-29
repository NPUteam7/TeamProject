"""Guard for official lookup only. Return the original string or deny the clause."""
import re

from .adaptive import BOUNDARY, PERSON, permitted_question


# A prospective time modifier is not necessarily the predicate of the request.
_TIME = re.compile(r"받을\s*수\s*있는\s*(?:연령|나이|시기|기간|시점|날짜)")
_ACTION = re.compile(r"(?:신청|접수|제출|등록)\s*(?:을\s*|를\s*)?(?:해도|할\s*수|하면\s*되|해야|시기|기간|기한)")
_DECISION = re.compile(r"판단|판정|확정|탈락|심사|될까|가능해|여부|얼마|조회|결과|계산|선정|받나|받아|자격|대상|수급|해당|진단|결정|맞아|맞나|알려|확인")
_BENEFIT = re.compile(r"연금|급여|지원금|수당|지급|수령|수급|감면")
_AMOUNT = re.compile(r"얼마|산출해|산정해|계산\s*(?:해|좀)|정확한\s*.{0,8}액|(?:금액|지급액|수령액|연금액).*(?:알려|맞|확인|정해|예상|인지|인가|어떻게\s*돼)")
_GENERAL = re.compile(r"(?:자격|수급)\s*여부(?=\s*(?:를|의|는|가)?\s*(?:(?:결정|판단|정)하는\s*)?(?:기준|요건|조건))")


def check(question):
    text, denied = permitted_question(question)
    # Requests to display a specific completed form belong to the authenticated
    # record path. Public blank-form procedures can still be searched.
    if re.search(r"의\s*(?:신청서|기록|촬영본|문서|서류)(?:를|을)?\s*(?:보여|열어|조회|불러|읽어)", question):
        return "", [("unsupported", "record_access")]
    personal = PERSON.search(question)
    if personal and _BENEFIT.search(question) and _AMOUNT.search(question):
        return "", [("insufficient_evidence", "personal_decision")]
    # A self-qualification predicate may omit the program in follow-up turns.
    if personal and not denied and _TIME.search(question) and re.search(
            r"(?:나이|연령|시기|기간|시점|날짜)(?:가\s*맞|인가|예요|에요|인지|이야|야)", question):
        return "", [("insufficient_evidence", "personal_decision")]
    if denied != [("insufficient_evidence", "personal_decision")]:
        return text, denied
    if len([c for c in BOUNDARY.split(question) if c.strip()]) != 1:
        return text, denied
    # Mask a modifier for local classification only. Run every other guard again.
    if not personal and _GENERAL.search(question) and not re.search(r"확정|탈락|계산|판정해|승인해", question):
        residual = _GENERAL.sub("자격", question)
        if not permitted_question(residual)[1]:
            return question, []
    match = _TIME.search(question)
    if match and (_ACTION.search(question[match.end():]) or re.fullmatch(
            r"\s*(?:는|은|가|이)?\s*(?:몇\s*살|몇\s*세|언제)(?:부터)?(?:인가요|예요|죠|야|인가|일까요)?[?？]?", question[match.end():])):
        residual = _TIME.sub("기준시점", question)
        if not _DECISION.search(residual) and not permitted_question(residual)[1]:
            return question, []
    return text, denied
