"""Call from C with a server-owned store, trusted callbacks and an authenticated client."""
from dajeongi_knowledge import official_portable as api


def retrieve(index, clauses, *, as_of, current, rights, authorize, client):
    # Use one read-only store per worker. No raw OCR, credentials or user state in clauses.
    return api.lookup(clauses, index=index, engine="qdrant", as_of=as_of,
                      current=current, rights=rights, authorize=authorize,
                      embed_once=api.client_adapter(client))


def changes(index, result, reviewed_claims, *, as_of, recent_days, current):
    return api.highlights(result, reviewed_claims, index=index, on=as_of,
                          recent_days=recent_days, current=current)
