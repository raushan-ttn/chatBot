from datetime import date

from src.access import filter_passages, team_is_known
from src.db import connection
from src.embed import embed_query, rerank
from src.relevance import filter_relevant, min_vector_score

NOT_FOUND = {"error": "not_found"}
DOCUMENT_TEAM_FILTER_SQL = "%s = ANY (allowed_teams)"
JOINED_TEAM_FILTER_SQL = "%s = ANY (d.allowed_teams)"
CANDIDATES = 20
TOP_K = 5
COSINE_THRESHOLD = min_vector_score()


def not_found() -> dict:
    return dict(NOT_FOUND)


def _iso(value) -> str:
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def _public_fields(row: dict) -> dict:
    return {
        "doc_id": row["doc_id"],
        "title": row["title"],
        "section_id": row["section_id"],
        "section_title": row["section_title"],
        "version": row["version"],
        "updated_at": _iso(row["updated_at"]),
        "body": row["body"],
    }


def search(
    query: str,
    team: str | None,
    limit: int = TOP_K,
    *,
    grounding_question: str | None = None,
) -> list[dict]:
    if not team_is_known(team) or not (query or "").strip():
        return []
    vector = embed_query(query)
    with connection() as conn:
        rows = conn.execute(
            f"""
            SELECT s.doc_id, d.title, s.section_id, s.section_title, s.body,
                   d.version, d.updated_at,
                   1 - (s.embedding <=> %s::vector) AS cosine
            FROM sections s
            JOIN documents d ON d.doc_id = s.doc_id
            WHERE {JOINED_TEAM_FILTER_SQL}
            ORDER BY s.embedding <=> %s::vector
            LIMIT %s
            """,
            (vector, team, vector, CANDIDATES),
        ).fetchall()
    passages = [
        {
            "doc_id": row[0],
            "title": row[1],
            "section_id": row[2],
            "section_title": row[3],
            "body": row[4],
            "version": row[5],
            "updated_at": row[6],
            "vector_score": float(row[7]),
            "rerank_text": f"{row[3]}\n{row[4]}",
        }
        for row in rows
    ]
    ranked = rerank(query, passages)
    ranked = [item for item in ranked if float(item.get("vector_score") or 0) >= COSINE_THRESHOLD]
    public = []
    for item in ranked[:limit]:
        payload = _public_fields(item)
        payload["vector_score"] = item.get("vector_score", 0)
        payload["rerank_score"] = item.get("rerank_score", 0)
        public.append(payload)
    ground = (grounding_question or query).strip()
    return filter_passages(team, filter_relevant(public, ground))


def get_section(doc_id: str, section_id: str, team: str | None) -> dict:
    if not team_is_known(team) or not doc_id or not section_id:
        return not_found()
    with connection() as conn:
        row = conn.execute(
            """
            SELECT s.doc_id, d.title, s.section_id, s.section_title, s.body,
                   d.version, d.updated_at
            FROM sections s
            JOIN documents d ON d.doc_id = s.doc_id
            WHERE s.doc_id = %s
              AND s.section_id = %s
              AND {JOINED_TEAM_FILTER_SQL}
            """.format(JOINED_TEAM_FILTER_SQL=JOINED_TEAM_FILTER_SQL),
            (doc_id, section_id, team),
        ).fetchone()
    if row is None:
        return not_found()
    found = _public_fields(
        {
            "doc_id": row[0],
            "title": row[1],
            "section_id": row[2],
            "section_title": row[3],
            "body": row[4],
            "version": row[5],
            "updated_at": row[6],
        }
    )
    return found


def list_sources(team: str | None) -> list[dict]:
    if not team_is_known(team):
        return []
    with connection() as conn:
        rows = conn.execute(
            """
            SELECT doc_id, title, version, updated_at
            FROM documents
            WHERE {DOCUMENT_TEAM_FILTER_SQL}
            ORDER BY title
            """.format(DOCUMENT_TEAM_FILTER_SQL=DOCUMENT_TEAM_FILTER_SQL),
            (team,),
        ).fetchall()
    return [
        {
            "doc_id": row[0],
            "title": row[1],
            "version": row[2],
            "updated_at": _iso(row[3]),
        }
        for row in rows
    ]
