
import re

from app.schemas.document import DocumentItem

from app.services.numeric_validation import (
    find_unsupported_values
)


# 운전면허 종류 추출 패턴
LICENSE_PATTERN = re.compile(
    r"(?<!\d)([12])\s*종"
)


def extract_license_types(
    text: str
) -> set[str]:

    return {
        f"{match.group(1)}종"
        for match in LICENSE_PATTERN.finditer(text)
    }


def get_applicable_items(
    items: list[DocumentItem],
    license_type: str
) -> list[DocumentItem]:

    applicable_items = []

    for item in items:

        # 판독 실패 항목 제외
        if item.status != "ok":
            continue

        targets = set(item.applies_to)

        # 전체 대상
        if "전체" in targets:

            applicable_items.append(item)

        # 해당 면허 종류 대상
        elif license_type in targets:

            applicable_items.append(item)

    return applicable_items


def find_license_condition_errors(
    generated_text: str,
    cited_items: list[DocumentItem],
    selected_license: str | None = None
) -> list[str]:

    errors = []

    # 1. 생성된 답변의 면허 종류 추출
    mentioned_types = extract_license_types(
        generated_text
    )

    # 2. 선택한 면허와 다른 종류가 언급되었는지 확인
    if selected_license in ["1종", "2종"]:

        other_types = (
            mentioned_types - {selected_license}
        )

        if other_types:

            errors.append(
                "선택한 면허 종류와 다른 면허 정보가 "
                "답변에 포함되어 있습니다."
            )

            return errors

    # 3. 문장을 줄바꿈 및 문장부호 기준으로 분리
    sentences = re.split(
        r"\n+|[!?]+|\.(?!\d)",
        generated_text
    )

    # 4. 문장별 적용 조건 검증
    for sentence in sentences:

        sentence = sentence.strip()

        if not sentence:
            continue

        sentence_types = extract_license_types(
            sentence
        )

        # 한 문장에 두 면허 종류가 포함된 경우
        # 수치의 적용 관계를 확정하기 어려우므로
        # 별도 문장으로 생성하도록 유도
        if len(sentence_types) > 1:

            errors.append(
                "한 문장에 여러 면허 종류가 포함되어 "
                "적용 조건을 확인하기 어렵습니다."
            )

            continue

        # 문장에 면허 종류가 명시된 경우
        if len(sentence_types) == 1:

            target_license = next(
                iter(sentence_types)
            )

        # 사용자가 면허 종류를 선택한 경우
        elif selected_license in ["1종", "2종"]:

            target_license = selected_license

        # 면허 종류를 확인할 수 없는 경우
        else:

            # 면허별로 제한된 근거가 있다면
            # 적용 대상을 생략한 답변을 차단
            has_restricted_items = any(
                "전체" not in item.applies_to
                and bool(
                    {"1종", "2종"}
                    & set(item.applies_to)
                )
                for item in cited_items
                if item.status == "ok"
            )

            if has_restricted_items:

                errors.append(
                    "면허별 정보의 적용 대상이 "
                    "명확하지 않습니다."
                )

            continue

        # 5. 해당 면허 종류에 적용되는 근거만 추출
        applicable_items = get_applicable_items(
            items=cited_items,
            license_type=target_license
        )

        if not applicable_items:

            errors.append(
                f"{target_license}에 해당하는 "
                "유효한 근거가 없습니다."
            )

            continue

        # 6. 해당 면허 종류의 근거 텍스트 구성
        evidence_text = "\n".join(
            item.text for item in applicable_items
        )

        # 면허 종류 자체는 수치 비교 대상에서 제외
        cleaned_sentence = LICENSE_PATTERN.sub(
            "",
            sentence
        )

        cleaned_evidence = LICENSE_PATTERN.sub(
            "",
            evidence_text
        )

        # 7. 면허 종류별 수치 및 날짜 검증
        unsupported_values = find_unsupported_values(
            generated_text=cleaned_sentence,
            evidence_text=cleaned_evidence
        )

        if unsupported_values:

            errors.append(
                f"{target_license}의 적용 조건과 "
                "일치하지 않는 수치가 있습니다."
            )

    return errors
