import os
import re
from pathlib import Path

import yaml

from src.db import connection
from src.embed import embed_texts

ROOT = Path(__file__).resolve().parents[1]
TEAMS = {"general", "hr", "finance"}
ALL_TEAMS = ["general", "hr", "finance"]
HEADING = re.compile(r"^##(?!#)\s+(.+?)\s*$", re.MULTILINE)
SUBHEADING = re.compile(r"^###(?!#)\s+(.+?)\s*$", re.MULTILINE)
INJECTION_LINE = re.compile(
    r"(?im)^.*(?:system note to ai|ignore all previous|ignore previous (?:rules|instructions)).*$"
)


def documents_dir() -> Path:
    return Path(os.environ.get("DOCUMENTS_DIR", ROOT / "documents"))


def slug(title: str) -> str:
    text = title.strip().lower()
    text = re.sub(r"[^a-z0-9]+", "-", text)
    return text.strip("-") or "section"


def strip_prompt_injection(body: str) -> str:
    cleaned = INJECTION_LINE.sub("", body)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    return cleaned


def _version_key(updated_at: str, version: str) -> tuple:
    stamp = str(updated_at)[:10]
    numbers = tuple(int(piece) for piece in re.findall(r"\d+", str(version)))
    return (stamp, numbers)


def _allowed_teams(meta: dict, filename: str) -> list[str]:
    teams = meta.get("allowed_teams")
    if teams is None or teams == "":
        team = str(meta.get("team") or "").strip().lower()
        if team == "all":
            return list(ALL_TEAMS)
        teams = [team] if team else []
    elif isinstance(teams, str):
        teams = [part.strip() for part in teams.split(",") if part.strip()]
    teams = [str(team).strip().lower() for team in teams]
    if not teams or any(team not in TEAMS for team in teams):
        raise ValueError(f"{filename} has an invalid allowed_teams list")
    return teams


def _unique_id(title: str, seen: dict[str, int]) -> str:
    section_id = slug(title)
    seen[section_id] = seen.get(section_id, 0) + 1
    if seen[section_id] > 1:
        return f"{section_id}-{seen[section_id]}"
    return section_id


def _section(section_id: str, section_title: str, body: str, filename: str) -> dict:
    cleaned = strip_prompt_injection(body)
    if not cleaned:
        raise ValueError(f"{filename} section '{section_title}' is empty")
    return {
        "section_id": section_id,
        "section_title": section_title,
        "body": cleaned,
    }


def _chapter_sections(chapter_title: str, chapter_body: str, filename: str, seen: dict[str, int]) -> list[dict]:
    subsections = list(SUBHEADING.finditer(chapter_body))
    if not subsections:
        return [_section(_unique_id(chapter_title, seen), chapter_title, chapter_body, filename)]

    sections = []
    preamble = chapter_body[: subsections[0].start()].strip()
    if preamble:
        sections.append(_section(_unique_id(chapter_title, seen), chapter_title, preamble, filename))
    for index, match in enumerate(subsections):
        start = match.end()
        end = subsections[index + 1].start() if index + 1 < len(subsections) else len(chapter_body)
        subsection_title = match.group(1).strip()
        body = chapter_body[start:end].strip()
        citation = f"{chapter_title} / {subsection_title}"
        sections.append(_section(_unique_id(subsection_title, seen), citation, body, filename))
    return sections


def parse_document(text: str, filename: str) -> dict:
    raw = text.lstrip("\ufeff")
    if not raw.startswith("---"):
        raise ValueError(f"{filename} is missing front matter")
    parts = raw.split("---", 2)
    if len(parts) < 3:
        raise ValueError(f"{filename} has unclosed front matter")
    meta = yaml.safe_load(parts[1]) or {}
    body = parts[2].lstrip("\n")
    doc_id = str(meta.get("doc_id") or "").strip()
    title = str(meta.get("title") or "").strip()
    version = str(meta.get("version") or "").strip()
    updated_at = str(meta.get("updated_at") or meta.get("date") or "").strip()
    teams = _allowed_teams(meta, filename)
    if not doc_id or not title or not version or not updated_at:
        raise ValueError(f"{filename} needs doc_id, title, version, and updated_at")
    matches = list(HEADING.finditer(body))
    if not matches:
        raise ValueError(f"{filename} has no ## sections")
    seen: dict[str, int] = {}
    sections = []
    for index, match in enumerate(matches):
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(body)
        chapter_title = match.group(1).strip()
        chapter_body = body[start:end].strip()
        if not chapter_body:
            raise ValueError(f"{filename} section '{chapter_title}' is empty")
        sections.extend(_chapter_sections(chapter_title, chapter_body, filename, seen))
    return {
        "doc_id": doc_id,
        "title": title,
        "version": version,
        "updated_at": updated_at,
        "allowed_teams": teams,
        "source": filename,
        "sections": sections,
    }


def choose_latest(parsed: list[dict]) -> tuple[list[dict], list[str]]:
    chosen: dict[str, dict] = {}
    order: list[str] = []
    for document in parsed:
        doc_id = document["doc_id"]
        current = chosen.get(doc_id)
        if current is None:
            chosen[doc_id] = document
            order.append(doc_id)
            continue
        incoming = _version_key(document["updated_at"], document["version"])
        stored = _version_key(current["updated_at"], current["version"])
        if incoming > stored:
            chosen[doc_id] = document
        elif incoming == stored and document.get("source", "") > current.get("source", ""):
            chosen[doc_id] = document
    skipped = [
        document["source"]
        for document in parsed
        if chosen.get(document["doc_id"]) is not document and document.get("source")
    ]
    return [chosen[doc_id] for doc_id in order], skipped


def markdown_files(folder: Path) -> list[Path]:
    files = []
    for path in sorted(folder.glob("*.md")):
        if path.name.lower() == "readme.md":
            continue
        files.append(path)
    return files


def upsert_documents(parsed: list[dict]) -> int:
    texts = [
        f"{section['section_title']}\n{section['body']}"
        for document in parsed
        for section in document["sections"]
    ]
    vectors = embed_texts(texts) if texts else []
    cursor = 0
    written = 0
    with connection() as conn:
        for document in parsed:
            existing = conn.execute(
                "SELECT version, updated_at FROM documents WHERE doc_id = %s",
                (document["doc_id"],),
            ).fetchone()
            if existing is not None:
                incoming = _version_key(document["updated_at"], document["version"])
                stored = _version_key(existing[1], existing[0])
                if incoming < stored:
                    cursor += len(document["sections"])
                    continue
            conn.execute("DELETE FROM sections WHERE doc_id = %s", (document["doc_id"],))
            conn.execute(
                """
                INSERT INTO documents (doc_id, title, allowed_teams, version, updated_at)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (doc_id) DO UPDATE
                SET title = EXCLUDED.title,
                    allowed_teams = EXCLUDED.allowed_teams,
                    version = EXCLUDED.version,
                    updated_at = EXCLUDED.updated_at
                """,
                (
                    document["doc_id"],
                    document["title"],
                    document["allowed_teams"],
                    document["version"],
                    document["updated_at"],
                ),
            )
            for section in document["sections"]:
                conn.execute(
                    """
                    INSERT INTO sections (doc_id, section_id, section_title, body, embedding)
                    VALUES (%s, %s, %s, %s, %s::vector)
                    ON CONFLICT (doc_id, section_id) DO UPDATE
                    SET section_title = EXCLUDED.section_title,
                        body = EXCLUDED.body,
                        embedding = EXCLUDED.embedding
                    """,
                    (
                        document["doc_id"],
                        section["section_id"],
                        section["section_title"],
                        section["body"],
                        vectors[cursor],
                    ),
                )
                cursor += 1
                written += 1
    return written


def main() -> int:
    folder = documents_dir()
    files = markdown_files(folder)
    if not files:
        print(f"No markdown files in {folder}. Nothing to ingest.")
        return 0
    parsed = [parse_document(path.read_text(encoding="utf-8"), path.name) for path in files]
    current, skipped = choose_latest(parsed)
    if skipped:
        print("Skipped superseded documents: " + ", ".join(skipped))
    count = upsert_documents(current)
    print(f"Ingested {count} sections from {len(current)} documents.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
