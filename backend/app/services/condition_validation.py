
import re

from app.schemas.document import Document, DocumentItem

from app.services.numeric_validation import (
    build_evidence_text,
    extract_numeric_values,
    extract_prices,
    find_unsupported_values
)


# 운전면허 종류 추출 패턴
LICENSE_PATTERN = re.compile(
    r"(?<!\d)([12])\s*종"
)


# 비용이 없다는 말
FREE_PATTERN = re.compile(
    r"무료|(?:비용|부담)(?:은|이|금은|금이)?\s*없"
)


# 대상이 아니라는 말. "해당하지 않으면"은 대상인지 말한 것이 아니다
EXCLUDED_PATTERN = re.compile(
    r"대상이?\s*아(?:닙|니에|니십|니며|니라|니고|니므)|해당\s*없"
    r"|해당(?:하|되)지\s*않(?:습|아|는|으며|으시)"
)


# 한 사람 몫이라는 말
EACH_PATTERN = re.compile(
    r"각각|각자|한\s*(?:분|사람)|[1일]인당"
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


# 모델에게 보여 줄 적용 대상. "1종 보통"이 있으면 "1종"은 뺀다
def detailed_targets(applies_to: list[str]) -> list[str]:

    return [
        target for target in applies_to
        if not any(
            target != other and target in other
            for other in applies_to
        )
    ]


# 근거에 없는 수치와, 그 수치가 있는 다른 항목을 함께 알려 준다
def format_values(
    values: set,
    items: list[DocumentItem]
) -> str:

    parts = []

    for value in sorted(values, key=str):

        found = [
            item.id for item in items
            if value in extract_numeric_values(
                build_evidence_text([item])
            )
        ]

        part = f"{value[0]}{value[1]}"

        if found:
            part += f" ({', '.join(found[:3])}에 있음)"

        parts.append(part)

    return ", ".join(parts)


# 검진표의 "간암 상반기 (40세 이상)"에서 "간암"만 꺼냄
def checkup_name(item: DocumentItem) -> str:

    name = re.match(r"[^\s(]+", str(item.data.get("항목", "")))

    return name.group() if name else ""


# "해당없음"을 "고위험군이면 받을 수 있다"로 잘못 읽지 않게
# 쉬운 말로 풀어 준다
def describe_target(item: DocumentItem) -> str:

    name = checkup_name(item)

    if not name or item.data.get("대상여부") != "해당없음":
        return item.text

    return (
        f"{item.text}\n이 안내문을 받은 분은 "
        f"올해 {name} 검진 대상이 아닙니다."
    )


# 검진표에서 10%를 내는 검진을 무료라고 하거나, 그 반대로 말했는지 확인
def find_checkup_cost_errors(
    generated_text: str,
    items: list[DocumentItem]
) -> list[str]:

    errors = []

    for sentence in re.split(
        r"\n+|[!?]+|\.(?!\d)",
        generated_text
    ):

        is_free = FREE_PATTERN.search(sentence)
        has_rate = re.search(r"\d\s*%", sentence)

        for item in items:

            name = checkup_name(item)
            cost = str(item.data.get("비용부담", ""))

            if not name or name not in sentence:
                continue

            if (
                "%" in cost and is_free and not has_rate
                or cost == "없음" and has_rate and not is_free
            ):

                errors.append(f"{name}의 비용이 검진표와 다릅니다.")

    return errors


# 검진표에 "해당없음"인 검진을 대상이 아니라고 말했는지 확인
def find_excluded_checkup_errors(
    generated_text: str,
    items: list[DocumentItem]
) -> list[str]:

    excluded_names = {
        checkup_name(item) for item in items
        if item.data.get("대상여부") == "해당없음"
    } - {""}

    if EXCLUDED_PATTERN.search(generated_text):
        return []

    return [
        f"안내문에 {name}은 '해당없음'으로 적혀 있습니다. "
        "올해 대상이 아니라고 먼저 말하세요."
        for name in sorted(excluded_names)
        if name in generated_text
    ]


# 모든 면허가 아니라 정해진 면허에만 해당하는 항목인지 확인
def is_restricted(item: DocumentItem) -> bool:

    return (
        "전체" not in item.applies_to
        and bool({"1종", "2종"} & set(item.applies_to))
    )


def find_license_condition_errors(
    generated_text: str,
    cited_items: list[DocumentItem],
    selected_license: str | None = None,
    doc_year: int | None = None,
    targets: set[str] = frozenset(),
    all_items: list[DocumentItem] = ()
) -> list[str]:

    # 1. 생성된 문장의 면허 종류 추출
    mentioned_types = extract_license_types(
        generated_text
    )

    errors = []

    # 2. 선택한 면허와 다른 종류가 언급되었는지 확인
    if selected_license in ["1종", "2종"]:

        if mentioned_types - {selected_license}:

            return [
                "선택한 면허 종류와 다른 면허 정보가 "
                "답변에 포함되어 있습니다."
            ]

    # 3. 면허 종류를 모를 때 정해진 면허에만 해당하는 정보인데
    #    누구에게 해당하는지 말하지 않았는지 확인
    elif not mentioned_types and any(
        is_restricted(item)
        for item in cited_items
        if item.status == "ok"
    ):

        restricted_targets = sorted({
            target
            for item in cited_items
            if item.status == "ok" and is_restricted(item)
            for target in detailed_targets(item.applies_to)
        })

        errors.append(
            "정해진 면허에만 해당하는 정보인데 대상을 말하지 "
            f"않았습니다. {', '.join(restricted_targets)} 중에서 "
            "누구에게 해당하는지 문장에 쓰세요."
        )

    # "면허증(분실 시 신분증)"을 둘 다 가져오라고 말했는지 확인
    if re.search(
        r"면허증(?:과|와|,| 및)\s*신분증",
        generated_text
    ):

        errors.append(
            "신분증은 면허증을 잃어버렸을 때만 필요합니다."
        )

    # "1종 보통"처럼 문서에 적힌 대상을 말했으면
    # 그 대상에 해당하는 근거가 있는지 확인
    for target in sorted(targets, key=len, reverse=True):

        if target in generated_text and not any(
            "전체" in item.applies_to
            or target in item.applies_to
            for item in cited_items
        ):

            errors.append(
                f"{target}에 해당하는 근거가 없습니다."
            )

    # 면허 종류를 말하지 않은 문장은 선택한 면허의 이야기로 보고,
    # 선택하지 않았으면 두 면허 모두에 맞아야 한다
    target_types = (
        {selected_license}
        if selected_license in ["1종", "2종"]
        else {"1종", "2종"}
    )

    # 4. 문장별 적용 조건 검증
    for sentence in re.split(
        r"\n+|[!?]+|\.(?!\d)",
        generated_text
    ):

        if not sentence.strip():
            continue

        # 종류를 말하지 않은 문장은 바로 앞 문장의 종류를 이어받는다
        target_types = (
            extract_license_types(sentence)
            or target_types
        )

        # "70세 이상 2종" 같은 대상 이름은 수치 비교에서 제외
        cleaned_sentence = sentence

        for target in sorted(targets, key=len, reverse=True):
            cleaned_sentence = cleaned_sentence.replace(target, "")

        cleaned_sentence = LICENSE_PATTERN.sub(
            "",
            cleaned_sentence
        )

        # 두 종류를 함께 말한 문장의 수치는 양쪽 모두에 맞아야 한다
        for target_license in sorted(target_types):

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

            unsupported_values = find_unsupported_values(
                generated_text=cleaned_sentence,
                evidence_text=LICENSE_PATTERN.sub(
                    "",
                    build_evidence_text(
                        applicable_items,
                        doc_year
                    )
                )
            )

            if unsupported_values:

                errors.append(
                    f"{target_license}의 근거에 없는 수치입니다: "
                    f"{format_values(unsupported_values, all_items)}"
                )

    return errors


# 두 사람을 합한 부부가구 금액을 한 사람 몫처럼 말했는지 확인
def find_couple_price_errors(
    generated_text: str,
    items: list[DocumentItem]
) -> list[str]:

    couple_prices = set()

    for item in items:

        target = " ".join([*item.applies_to, item.section])

        if "부부" in target and "단독" not in target:
            couple_prices |= extract_prices(item.text)

    for sentence in re.split(
        r"\n+|[!?]+|\.(?!\d)",
        generated_text
    ):

        each = EACH_PATTERN.search(sentence)

        # "각각 20%가 깎여 두 분이 559,520원"은 맞는 말이므로
        # "각각"과 금액 사이에 감액 이야기가 있으면 넘어간다
        if each and couple_prices & extract_prices(
            re.split(r"%|감액|깎", sentence[each.end():])[0]
        ):

            return [
                "부부가구 금액은 한 사람 몫이 아니라 "
                "두 사람을 합한 금액입니다."
            ]

    return []


# 문장 하나가 인용한 근거와 맞는지 확인하고 문제를 모두 반환
def find_problems(
    text: str,
    cited_items: list[DocumentItem],
    document: Document,
    license_type: str | None
) -> list[str]:

    problems = []

    # 과태료와 벌금은 다르므로 근거에 적힌 말을 그대로 써야 한다
    if "벌금" in text and not any(
        "벌금" in item.text for item in cited_items
    ):

        problems.append(
            "근거에 벌금이라는 말이 없습니다. "
            "질문한 사람이 벌금이라고 말했어도 과태료라고 쓰세요."
        )

    # 운전면허는 면허 종류별로 나누어 수치를 확인
    if document.doc_category == "license":

        return problems + find_license_condition_errors(
            generated_text=text,
            cited_items=cited_items,
            selected_license=license_type,
            doc_year=document.doc_year,
            targets={
                target
                for item in document.items
                for target in item.applies_to
                if extract_license_types(target)
                and target not in ["1종", "2종"]
            },
            all_items=document.items
        )

    problems += find_checkup_cost_errors(text, document.items)
    problems += find_excluded_checkup_errors(text, document.items)
    problems += find_couple_price_errors(text, document.items)

    unsupported_values = find_unsupported_values(
        generated_text=text,
        evidence_text=build_evidence_text(
            cited_items,
            document.doc_year
        )
    )

    if unsupported_values:

        problems.append(
            "인용한 근거에 없는 수치입니다: "
            f"{format_values(unsupported_values, document.items)}"
        )

    return problems
