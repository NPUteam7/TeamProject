from app.services.chat import answer_question
from app.services.numeric_validation import extract_prices
from app.services.session import get_session
from app.services.summary import build_old_notice


# 해마다 바뀌는 금액만 공식 자료에서 다시 확인한다
CURRENT_QUESTIONS = {
    "license": "수수료가 얼마예요?",
    "pension": "기초연금은 한 달에 최대 얼마까지 받아요?"
}

CURRENT_INFO_INTRO = "지금은 이렇게 안내하고 있어요."


# 지난 연도 안내문이면 지금 금액을 찾아 화면용 글과 음성용 글로 반환
# 질문에 답할 때와 같은 검색과 검증을 거친다
def find_current_info(session_id: str) -> tuple[str, str] | None:

    session = get_session(session_id)
    document = session.document

    question = CURRENT_QUESTIONS.get(document.doc_category)

    if question is None or not build_old_notice(document.doc_year):
        return None

    old_prices = set().union(*(
        extract_prices(item.text)
        for item in document.items
        if item.status == "ok"
    ))

    if not old_prices:
        return None

    reply = answer_question(session_id, question)

    # 어르신이 직접 한 질문이 아니므로 대화에 남기지 않는다
    session.history.clear()

    # 공식 자료에서 안내문과 다른 금액을 찾았을 때만 알린다
    if (
        reply.status != "success"
        or not any(source.url for source in reply.sources)
        or extract_prices(reply.speech_text) <= old_prices
    ):
        return None

    return (
        f"{CURRENT_INFO_INTRO}\n{reply.display_text}",
        f"{CURRENT_INFO_INTRO} {reply.speech_text}"
    )
