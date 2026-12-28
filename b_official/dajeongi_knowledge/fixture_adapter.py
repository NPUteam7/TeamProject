"""B 전용 합성 자료 입력. 공통 ParsedDocument 또는 A의 판독 결과가 아니다."""

from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Text = Annotated[str, StringConstraints(pattern=r"\S")]
Positive = Annotated[int, Field(gt=0)]


class _Fixture(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", hide_input_in_errors=True)


class Segment(_Fixture):
    segment_id: Text
    page: Positive
    heading: Text
    text: Text


class MockCriticalField(_Fixture):
    kind: Text
    segment_id: Text
    raw_value: Text
    normalized_value: str | None = None
    verification_status: Text


class MockAnnotations(_Fixture):
    critical_fields: list[MockCriticalField] | None = None
    # The draft does not yet define the inner shape of an unreadable region.
    unreadable_regions: list[dict] | None = None


class MockNotice(MockAnnotations):
    session_id: Text
    document_id: Text
    document_type: Text
    domain: Text
    page_count: Positive
    status: Literal["ready", "needs_confirmation", "needs_recapture", "error"]
    fixture_type: Literal["synthetic_only"]
    images: list[Text]
    segments: list[Segment] = Field(min_length=1)
    test_purpose: Text

    @property
    def missing_fields(self) -> tuple[str, ...]:
        return tuple(
            k for k in ("critical_fields", "unreadable_regions") if k not in self.model_fields_set
        )

    @model_validator(mode="after")
    def check_layout(self) -> Self:
        if len(self.images) != self.page_count or len(set(self.images)) != self.page_count:
            raise ValueError("expected one distinct image per page")
        if {s.page for s in self.segments} != set(range(1, self.page_count + 1)):
            raise ValueError("segments must cover exactly the declared pages")
        if len({s.segment_id for s in self.segments}) != len(self.segments):
            raise ValueError("duplicate segment_id")
        self._check_references(self)
        return self

    def _check_references(self, annotations: MockAnnotations) -> None:
        ids = {s.segment_id for s in self.segments}
        if any(f.segment_id not in ids for f in annotations.critical_fields or []):
            raise ValueError("unknown critical field segment_id")

    def to_b_input(self, *, supplements: MockAnnotations | None = None) -> dict:
        """Keep fixture metadata and test-only annotations outside the document."""
        metadata = {"domain", "fixture_type", "images", "test_purpose"}
        if supplements is not None:
            if not supplements.model_fields_set.issubset(self.missing_fields):
                raise ValueError("test supplements cannot override supplied fields")
            self._check_references(supplements)
        return {
            "mode": "mock",
            "document": self.model_dump(exclude=metadata, exclude_unset=True),
            "fixture": self.model_dump(include=metadata),
            "missing_fields": self.missing_fields,
            "test_supplements": supplements.model_dump(exclude_unset=True) if supplements else {},
        }


class MockIndex(_Fixture):
    mode: Literal["mock"]
    warning: Text
    documents: list[MockNotice] = Field(min_length=1)

    @model_validator(mode="after")
    def unique_documents(self) -> Self:
        if len({d.document_id for d in self.documents}) != len(self.documents):
            raise ValueError("duplicate document_id")
        return self


def load_mock_index(data_dir: Path) -> MockIndex:
    source = data_dir / "fixtures" / "mock_notice_index.json"
    return MockIndex.model_validate_json(source.read_text(encoding="utf-8-sig"))
