import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from ocr.schema import BLANK, UNREADABLE, Document, DocumentItem, RecognitionResult

EXAMPLES = sorted((Path(__file__).parents[1] / "examples").glob("*.json"))


def item(**changes):
    base = dict(id="p1-01", page=1, section="수수료", type="text",
                applies_to=["전체"], data={}, text="13,000원", status="ok")
    return base | changes


def document(*items, **changes):
    base = dict(doc_id="d1", doc_category="license", doc_type="안내문",
                doc_year=2023, items=list(items) or [item()])
    return base | changes


def unclear(**changes):
    return item(id="p1-02", section="연기제도", text=UNREADABLE, status="unclear") | changes


def result(**changes):
    base = dict(status="ok", retake_count=0, can_retry=True, document=document())
    return base | changes


def test_examples_exist():
    assert {p.stem for p in EXAMPLES} == {
        "license", "basic_pension", "health_checkup", "partial", "retake"}


@pytest.mark.parametrize("path", EXAMPLES, ids=lambda p: p.stem)
def test_example_is_valid(path):
    RecognitionResult.model_validate(json.loads(path.read_text(encoding="utf-8")))


@pytest.mark.parametrize("good", [
    item(),
    item(data={"단계1": "접속", "단계2": "신청"}, text="접속 → 신청"),
    item(type="table", data={"항목": "위암", "비용부담": BLANK}, text=f"항목: 위암, 비용부담: {BLANK}"),
    item(data={"금액": "13000원"}, text="13,000 원"),
    unclear(),
])
def test_good_items(good):
    DocumentItem.model_validate(good)


@pytest.mark.parametrize("bad", [
    item(text=""),
    item(text=" "),
    item(applies_to=[]),
    item(type="steps"),
    item(type="table"),
    item(extra="값"),
    item(data={"steps": ["접속"]}, text="접속"),
    item(data={"비용부담": ""}),
    item(data={"금액": "18,000원"}, text="13,000원"),
    item(data={"금액": "3,000원"}, text="13,000원"),
    item(data={"기관": "강남"}, text="강남 1577-1120"),
    item(text=UNREADABLE),
    unclear(text="13,000원"),
    unclear(data={"금액": "13,000원"}),
    unclear(applies_to=["1종"]),
])
def test_bad_items(bad):
    with pytest.raises(ValidationError):
        DocumentItem.model_validate(bad)


@pytest.mark.parametrize("bad", [
    document(item(), item()),
    document(item(applies_to=["1종 보통"])),
    document(items=[]),
    document(source_type="official"),
])
def test_bad_documents(bad):
    with pytest.raises(ValidationError):
        Document.model_validate(bad)


def test_non_license_targets_are_free():
    Document.model_validate(document(item(applies_to=["40세 이상"]), doc_category="health_checkup"))


@pytest.mark.parametrize("good", [
    result(),
    result(status="partial", missing=["연기제도"], document=document(item(), unclear())),
    result(status="partial", retake_count=2, can_retry=False, document=document(item(), unclear())),
    result(status="retake", retake_reason="blurry", retake_page=1, document=None),
])
def test_good_results(good):
    RecognitionResult.model_validate(good)


@pytest.mark.parametrize("bad", [
    result(document=None),
    result(document=document(item(), unclear())),
    result(status="partial"),
    result(status="partial", missing=["수수료"], document=document(item(), unclear())),
    result(status="retake", retake_reason="blurry"),
    result(status="retake", document=None),
    result(retake_count=2),
    result(retake_count=3, can_retry=False),
    result(retake_reason="blurry"),
])
def test_bad_results(bad):
    with pytest.raises(ValidationError):
        RecognitionResult.model_validate(bad)


def test_error_hides_document_text():
    with pytest.raises(ValidationError) as error:
        DocumentItem.model_validate(item(data={"이름": "홍길동"}, text="다른 글"))
    assert "홍길동" not in str(error.value)
