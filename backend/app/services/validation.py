
import json

from app.schemas.chat import GeneratedAnswer
from app.schemas.summary import GeneratedSummary


class AnswerValidationError(Exception):
    pass


def validate_answer(
    raw_answer: str,
    valid_source_ids: list[str]
) -> GeneratedAnswer:

    # 1. 빈 답변 검사
    if not raw_answer or not raw_answer.strip():
        raise AnswerValidationError(
            "생성된 답변이 비어 있습니다."
        )

    cleaned_answer = raw_answer.strip()

    # 2. 마크다운 코드 블록 제거
    if cleaned_answer.startswith("```"):
        lines = cleaned_answer.splitlines()

        if lines[-1].strip() == "```":
            cleaned_answer = "\n".join(
                lines[1:-1]
            ).strip()

    # 3. JSON 및 스키마 검증
    try:
        parsed_answer = json.loads(cleaned_answer)

        result = GeneratedAnswer.model_validate(
            parsed_answer
        )

    except (ValueError, TypeError) as e:
        raise AnswerValidationError(
            "답변 형식이 올바르지 않습니다."
        ) from e

    # 4. 답변 내용 검사
    if not result.answer.strip():
        raise AnswerValidationError(
            "답변 내용이 비어 있습니다."
        )

    # 5. 근거 ID 유효성 검사
    allowed_ids = set(valid_source_ids)

    for source_id in result.source_ids:
        if source_id not in allowed_ids:
            raise AnswerValidationError(
                "유효하지 않은 근거 ID입니다."
            )

    # 6. 성공 답변의 근거 존재 여부 검사
    if (
        result.status == "success"
        and not result.source_ids
    ):
        raise AnswerValidationError(
            "답변에 근거가 없습니다."
        )

    # 7. 근거 부족 응답 검사
    if (
        result.status == "no_evidence"
        and result.source_ids
    ):
        raise AnswerValidationError(
            "근거 부족 응답의 형식이 올바르지 않습니다."
        )

    # 8. 중복 근거 ID 제거
    result.source_ids = list(
        dict.fromkeys(result.source_ids)
    )

    return result


def validate_summary(
    raw_summary: str,
    valid_source_ids: list[str]
) -> GeneratedSummary:

    # 1. 빈 응답 검사
    if not raw_summary or not raw_summary.strip():

        raise AnswerValidationError(
            "생성된 요약이 비어 있습니다."
        )

    cleaned_summary = raw_summary.strip()

    # 2. 마크다운 코드 블록 제거
    if cleaned_summary.startswith("```"):

        lines = cleaned_summary.splitlines()

        if lines[-1].strip() == "```":

            cleaned_summary = "\n".join(
                lines[1:-1]
            ).strip()

    # 3. JSON 및 스키마 검증
    try:

        parsed_summary = json.loads(
            cleaned_summary
        )

        result = GeneratedSummary.model_validate(
            parsed_summary
        )

    except (ValueError, TypeError) as e:

        raise AnswerValidationError(
            "요약 형식이 올바르지 않습니다."
        ) from e

    # 4. 제목 및 음성 안내 검사
    if not result.display_title.strip():

        raise AnswerValidationError(
            "화면 제목이 비어 있습니다."
        )

    if not result.speech_text.strip():

        raise AnswerValidationError(
            "음성 안내 내용이 비어 있습니다."
        )

    allowed_ids = set(valid_source_ids)

    # 5. 전체 요약 근거 검사
    if not result.source_ids:

        raise AnswerValidationError(
            "요약에 근거가 없습니다."
        )

    if not set(result.source_ids).issubset(
        allowed_ids
    ):

        raise AnswerValidationError(
            "유효하지 않은 요약 근거 ID입니다."
        )

    # 6. 개별 화면 항목 검사
    for item in result.display_items:

        if (
            not item.label.strip()
            or not item.value.strip()
        ):

            raise AnswerValidationError(
                "화면 출력 항목이 비어 있습니다."
            )

        if not item.source_ids:

            raise AnswerValidationError(
                "화면 출력 항목에 근거가 없습니다."
            )

        if not set(item.source_ids).issubset(
            allowed_ids
        ):

            raise AnswerValidationError(
                "유효하지 않은 화면 항목 근거 ID입니다."
            )

        if not set(item.source_ids).issubset(
            set(result.source_ids)
        ):

            raise AnswerValidationError(
                "화면 항목과 전체 요약의 근거가 일치하지 않습니다."
            )

        item.source_ids = list(
            dict.fromkeys(item.source_ids)
        )

    # 7. 중복 근거 제거
    result.source_ids = list(
        dict.fromkeys(result.source_ids)
    )

    return result
