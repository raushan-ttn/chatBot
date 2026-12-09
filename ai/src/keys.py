import hashlib

from src.db import connection


def hash_key(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def team_for_key(raw: str | None) -> str | None:
    if not raw:
        return None
    digest = hash_key(raw.strip())
    with connection() as conn:
        row = conn.execute(
            "SELECT team FROM api_keys WHERE key_hash = %s",
            (digest,),
        ).fetchone()
    if row is None:
        return None
    return row[0]
