"""읽은 결과로 ok, partial, retake를 정하고 최종 JSON을 만든다."""

from uuid import uuid4

from ocr.schema import MAX_RETAKES, UNREADABLE, Document, DocumentItem, RecognitionResult


def retake(reason, page, retake_count, missing=()):
    return RecognitionResult(
        status="retake", retake_reason=reason, retake_page=page, retake_count=retake_count,
        can_retry=retake_count < MAX_RETAKES, missing=list(missing))


def decide(form, pages, year, retake_count) -> RecognitionResult:
    items, missing, lost = [], [], None
    for page_form, page in zip(form["pages"], pages):
        number = 0
        for section in page_form["sections"]:
            name = section["name"]
            entries = page.sections[name]
            if not any(e.clear for e in entries):
                missing.append(name)
                if section["required"] and name in page.missing and lost is None:
                    lost = page.page
                entries = entries[:1] or [None]
            for entry in entries:
                number += 1
                clear = entry is not None and entry.clear
                items.append(DocumentItem(
                    id=f"p{page.page}-{number:02}", page=page.page, section=name,
                    type="table" if clear and section["kind"] == "table" else "text",
                    applies_to=list(entry.applies_to) if clear else ["전체"],
                    data=dict(entry.data) if clear else {},
                    text=entry.text if clear else UNREADABLE,
                    status="ok" if clear else "unclear"))
    for page_form in form["pages"][len(pages):]:
        # 찍지 않은 면도 빠진 내용으로 알린다.
        for number, section in enumerate(page_form["sections"], 1):
            missing.append(section["name"])
            if section["required"] and lost is None:
                lost = page_form["page"]
            items.append(DocumentItem(
                id=f"p{page_form['page']}-{number:02}", page=page_form["page"], section=section["name"],
                type="text", applies_to=["전체"], text=UNREADABLE, status="unclear"))
    readable = any(i.status == "ok" for i in items)
    if (lost is not None and retake_count < MAX_RETAKES) or not readable:
        return retake("required_missing", lost or 1, retake_count, missing)
    return RecognitionResult(
        status="partial" if any(i.status == "unclear" for i in items) else "ok",
        retake_count=retake_count, can_retry=retake_count < MAX_RETAKES, missing=missing,
        document=Document(
            doc_id=f"{form['doc_category']}-{uuid4().hex[:12]}", doc_category=form["doc_category"],
            doc_type=form["doc_type"], doc_year=year, items=items))
