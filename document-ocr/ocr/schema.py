"""A가 내보내는 JSON의 형식과 검사 규칙.

필드 이름은 C의 Document 형식과 같다. 값을 적는 방법은 B의 코드도 받을 수 있게 정했다.
- data에는 글자나 정수만 넣는다. 순서는 "단계1", "단계2"처럼 나눈다.
- 원래 빈칸은 BLANK, 읽지 못한 항목은 status="unclear"와 UNREADABLE로 구분한다.
"""

import re
import unicodedata
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

BLANK = "(빈칸)"
UNREADABLE = "읽지 못함"
MAX_RETAKES = 2
LICENSE_TARGETS = {"전체", "1종", "2종"}

Text = Annotated[str, StringConstraints(pattern=r"\S")]
RetakeReason = Literal[
    "blurry", "dark", "glare", "cropped", "tilted",
    "name_not_found", "unknown_form", "required_missing",
]


def _compact(value: object) -> str:
    text = unicodedata.normalize("NFKC", str(value))
    return re.sub(r"(?<=\d),(?=\d)", "", re.sub(r"\s+", "", text))


def _numbers(text: str) -> list[str]:
    return sorted(re.findall(r"\d+(?:\.\d+)?", text))


class StrictModel(BaseModel):
    # 오류 메시지에 문서 내용이 섞여 로그에 남지 않도록 입력값을 숨긴다.
    model_config = ConfigDict(strict=True, extra="forbid", hide_input_in_errors=True)


class DocumentItem(StrictModel):
    id: Text
    page: int = Field(ge=1)
    section: Text
    type: Literal["text", "table"]
    applies_to: list[Text] = Field(min_length=1)
    data: dict[Text, Text | int] = Field(default_factory=dict)
    text: Text
    status: Literal["ok", "unclear"]

    @model_validator(mode="after")
    def check_values(self):
        if self.status == "unclear":
            # 확인하지 못한 값이 뒤 단계에서 쓰이거나 조건에 걸러지지 않게 한다.
            if self.text != UNREADABLE or self.data or self.applies_to != ["전체"]:
                raise ValueError("unclear 항목에는 읽은 값이나 추측한 대상을 넣을 수 없습니다")
            return self
        if self.text == UNREADABLE:
            raise ValueError("읽지 못한 항목은 status가 unclear여야 합니다")
        if self.type == "table" and not self.data:
            raise ValueError("table 항목에는 data가 필요합니다")
        if self.data:
            text = _compact(self.text)
            values = [_compact(v) for v in self.data.values()]
            if not all(v in text for v in values):
                raise ValueError("data의 값이 text에 없습니다")
            if _numbers(text) != _numbers(" ".join(values)):
                raise ValueError("data와 text의 숫자가 다릅니다")
        return self


class Document(StrictModel):
    doc_id: Text
    doc_category: Literal["license", "pension", "health_checkup"]
    doc_type: Text
    doc_year: int | None = Field(default=None, ge=1900, le=2100)
    source_type: Literal["captured"] = "captured"
    source_url: None = None
    items: list[DocumentItem] = Field(min_length=1)

    @model_validator(mode="after")
    def check_items(self):
        ids = [item.id for item in self.items]
        if len(ids) != len(set(ids)):
            raise ValueError("항목 id가 겹칩니다")
        if self.doc_category == "license":
            for item in self.items:
                if not LICENSE_TARGETS.intersection(item.applies_to):
                    raise ValueError("운전면허 항목에는 전체, 1종, 2종 중 하나가 필요합니다")
        return self


class RecognitionResult(StrictModel):
    """recognize()가 돌려주는 판단 결과. C에게는 document만 보낸다."""

    status: Literal["ok", "partial", "retake"]
    retake_reason: RetakeReason | None = None
    retake_page: int | None = Field(default=None, ge=1)
    retake_count: int = Field(ge=0, le=MAX_RETAKES)
    can_retry: bool
    missing: list[Text] = Field(default_factory=list)
    document: Document | None = None

    @model_validator(mode="after")
    def check_decision(self):
        if self.can_retry != (self.retake_count < MAX_RETAKES):
            raise ValueError("can_retry가 재촬영 횟수와 맞지 않습니다")
        if self.status == "retake":
            if self.document is not None or self.retake_reason is None:
                raise ValueError("retake에는 이유가 필요하고 document는 null이어야 합니다")
            return self
        if self.document is None or self.retake_reason or self.retake_page:
            raise ValueError("ok와 partial에는 document가 필요하고 재촬영 이유는 없어야 합니다")
        unclear = {i.section for i in self.document.items if i.status == "unclear"}
        if not set(self.missing) <= unclear:
            raise ValueError("missing 구역은 unclear 항목으로도 있어야 합니다")
        if (self.status == "partial") != bool(unclear):
            raise ValueError("unclear 항목이 있으면 partial, 없으면 ok여야 합니다")
        return self
