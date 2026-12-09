from src.db import connection

MAX_QUERY = 2000


def write_audit(*, email: str, team: str, source: str, name: str, query: str, outcome: str) -> None:
    text = (query or "")[:MAX_QUERY]
    with connection() as conn:
        conn.execute(
            """
            INSERT INTO audit_events (email, team, source, name, query, outcome)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (email or "", team or "", source, name, text, outcome),
        )
