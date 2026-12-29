
from uuid import uuid4

from app.database import SessionLocal
from app.models.document import DocumentModel

from app.schemas.document import (
    Document,
    DocumentItem
)

from app.services.official_document import (
    save_official_document,
    get_official_document,
    list_official_documents,
    get_official_item,
    DocumentAlreadyExistsError
)


# 다른 문서와 충돌하지 않는 테스트 ID
test_doc_id = f"db-test-{uuid4().hex}"


document = Document(
    doc_id=test_doc_id,
    doc_category="license",
    doc_type="DB 저장 테스트용 가상 문서",
    doc_year=2026,
    source_type="official",
    source_url=None,
    items=[
        DocumentItem(
            id="p1-01",
            page=1,
            section="수수료",
            type="table",
            applies_to=["전체"],
            data={"금액": 13000},
            text="테스트 수수료는 13,000원입니다.",
            status="ok"
        ),
        DocumentItem(
            id="p1-02",
            page=1,
            section="준비물",
            type="text",
            applies_to=["전체"],
            data={"사진": 2},
            text="테스트 준비물은 사진 2장입니다.",
            status="ok"
        )
    ]
)


with SessionLocal() as db:

    try:

        # TEST 1. 공식 문서 저장
        saved = save_official_document(
            db=db,
            document=document
        )

        assert saved.status == "success"
        assert saved.total_items == 2

        print("[PASS] 공식 문서 저장")

        # TEST 2. 문서 상세 조회
        retrieved = get_official_document(
            db=db,
            doc_id=test_doc_id
        )

        assert retrieved.total_items == 2

        print("[PASS] 공식 문서 상세 조회")

        # TEST 3. JSONB 데이터 조회
        assert retrieved.items[0].data["금액"] == 13000

        print("[PASS] JSONB 데이터 조회")

        # TEST 4. 고유 항목 ID 조회
        item = get_official_item(
            db=db,
            item_id=f"{test_doc_id}:p1-01"
        )

        assert item.id == "p1-01"
        assert item.data["금액"] == 13000

        print("[PASS] 고유 항목 ID 조회")

        # TEST 5. 문서 종류별 조회
        documents = list_official_documents(
            db=db,
            doc_category="license"
        )

        assert any(
            doc.doc_id == test_doc_id
            for doc in documents.documents
        )

        print("[PASS] 문서 종류별 조회")

        # TEST 6. 중복 문서 저장 차단
        try:

            save_official_document(
                db=db,
                document=document
            )

        except DocumentAlreadyExistsError:

            print("[PASS] 중복 문서 저장 차단")

        else:

            raise AssertionError(
                "중복 문서 저장 차단 실패"
            )

        # TEST 7. 개인 촬영 문서 저장 차단
        captured_document = document.model_copy(
            update={
                "doc_id": f"{test_doc_id}-captured",
                "source_type": "captured"
            }
        )

        try:

            save_official_document(
                db=db,
                document=captured_document
            )

        except ValueError:

            print("[PASS] 개인 촬영 문서 저장 차단")

        else:

            raise AssertionError(
                "개인 촬영 문서 저장 차단 실패"
            )

        print("모든 PostgreSQL 테스트 성공!")

    finally:

        # 테스트용 데이터만 삭제
        db.rollback()

        test_document = db.get(
            DocumentModel,
            test_doc_id
        )

        if test_document is not None:

            db.delete(test_document)
            db.commit()

            print("테스트 데이터 정리 완료")
