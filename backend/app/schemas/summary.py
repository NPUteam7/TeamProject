
from pydantic import BaseModel


class SummaryResponse(BaseModel):
    status: str
    doc_id: str
    doc_type: str
    summary: str
    source_ids: list[str]
    unclear_ids: list[str]
    warnings: list[str]
