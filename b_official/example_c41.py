"""Thin synchronous server adapter. Pass only trusted callbacks and de-identified clauses."""
from dajeongi_knowledge import official_portable as api, official_v41 as policy


def search(index, clauses, *, as_of, current, rights, authorize, authorize_batch, client, batch_size=1, compact=False):
    record = policy.retrieve(clauses, index=index, as_of=as_of, engine="qdrant",
                             current=current, rights=rights, authorize=authorize,
                             authorize_batch=authorize_batch, batch_size=batch_size, compact=compact,
                             embed_batch=policy.batch_adapter(client))
    packet = policy.review_packet(record, current=current, rights=rights)
    return record, packet


def map_one_clause(record, packet, ref, *, doc_ids, as_of, current, rights):
    """C internal mapping of a single clause. Keep record + packet for provenance.
    doc_ids must be a server-maintained mapping, never invented document identifiers.
    """
    api.require_current(current)
    if packet != policy.review_packet(record,current=current,rights=rights):
        raise PermissionError("result mismatch")
    row, = [r for r in record["clauses"] if r["ref"] == ref]
    if row["status"] == "restricted":
        raise PermissionError("query restricted")
    by_id = {c["evidence_id"]: c for c in packet["evidence"]}
    result = []
    for key in row["priority_ids"]:
        c = by_id[key]
        if c["change_meta"]["as_of"] != as_of.isoformat() or not doc_ids.get(key):
            raise ValueError("missing trusted document map or inconsistent date")
        result.append(dict(chunk_id=key, doc_id=doc_ids[key], title=c["title"],
                           text=c["content"], source_type="official", source_url=c["url"],
                           doc_year=None, page=c["page"] if type(c["page"]) is int else None,
                           score=row["scores"][key]))
    api.require_current(current)
    return result
