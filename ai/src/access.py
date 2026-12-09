"""Server-side document access checks. Permissions are enforced here, not in prompts."""

from src.db import connection

TEAMS = frozenset({"general", "hr", "finance"})


def team_is_known(team: str | None) -> bool:
    return bool(team) and team in TEAMS


def allowed_doc_ids(team: str | None, doc_ids: list[str]) -> set[str]:
    if not team_is_known(team) or not doc_ids:
        return set()
    unique = list(dict.fromkeys(doc_id for doc_id in doc_ids if doc_id))
    if not unique:
        return set()
    with connection() as conn:
        rows = conn.execute(
            """
            SELECT doc_id
            FROM documents
            WHERE doc_id = ANY(%s)
              AND %s = ANY (allowed_teams)
            """,
            (unique, team),
        ).fetchall()
    return {row[0] for row in rows}


def is_doc_allowed(team: str | None, doc_id: str) -> bool:
    if not doc_id:
        return False
    return doc_id in allowed_doc_ids(team, [doc_id])


def filter_passages(team: str | None, passages: list[dict]) -> list[dict]:
    if not passages:
        return []
    allowed = allowed_doc_ids(team, [str(item.get("doc_id") or "") for item in passages])
    return [item for item in passages if item.get("doc_id") in allowed]


def filter_citations(team: str | None, citations: list[dict]) -> list[dict]:
    if not citations:
        return []
    allowed = allowed_doc_ids(team, [str(item.get("doc_id") or "") for item in citations])
    kept = []
    for item in citations:
        if item.get("doc_id") in allowed:
            kept.append(item)
    return kept