import json
from contextvars import ContextVar

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

from src.audit import write_audit
from src.keys import team_for_key
from src.retrieve import get_section as read_section
from src.retrieve import list_sources as allowed_sources
from src.retrieve import not_found, search

team_context: ContextVar[str | None] = ContextVar("team", default=None)

mcp = FastMCP(
    "company-knowledge",
    host="0.0.0.0",
    port=8080,
    stateless_http=True,
    json_response=True,
    transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
)


def current_team() -> str | None:
    return team_context.get()


@mcp.tool()
def search_knowledge(query: str) -> list[dict]:
    """Search the documents this team is allowed to read. Returns ranked sections."""
    team = current_team()
    rows = search(query, team)
    public = [
        {
            "doc_id": row["doc_id"],
            "title": row["title"],
            "section_id": row["section_id"],
            "section_title": row["section_title"],
            "version": row["version"],
            "updated_at": row["updated_at"],
            "body": row["body"],
        }
        for row in rows
    ]
    write_audit(
        email="",
        team=team or "",
        source="mcp",
        name="search_knowledge",
        query=query or "",
        outcome="answered" if public else "not_found",
    )
    return public


@mcp.tool()
def get_document_section(doc_id: str, section_id: str) -> dict:
    """Read one section. A hidden section looks the same as a missing one."""
    team = current_team()
    found = read_section(doc_id, section_id, team)
    missing = found.get("error") == "not_found"
    write_audit(
        email="",
        team=team or "",
        source="mcp",
        name="get_document_section",
        query=f"{doc_id}/{section_id}",
        outcome="not_found" if missing else "answered",
    )
    return found


@mcp.tool()
def list_sources() -> list[dict]:
    """List documents this team is allowed to see."""
    team = current_team()
    rows = allowed_sources(team)
    write_audit(
        email="",
        team=team or "",
        source="mcp",
        name="list_sources",
        query="",
        outcome="answered",
    )
    return rows


@mcp.resource("knowledge://sources")
def sources_resource() -> str:
    team = current_team()
    rows = allowed_sources(team)
    write_audit(
        email="",
        team=team or "",
        source="mcp",
        name="knowledge://sources",
        query="knowledge://sources",
        outcome="answered",
    )
    return json.dumps({"sources": rows})


@mcp.resource("knowledge://sources/{doc_id}/{section_id}")
def section_resource(doc_id: str, section_id: str) -> str:
    team = current_team()
    found = read_section(doc_id, section_id, team)
    missing = found.get("error") == "not_found"
    write_audit(
        email="",
        team=team or "",
        source="mcp",
        name="knowledge://sources/{doc_id}/{section_id}",
        query=f"knowledge://sources/{doc_id}/{section_id}",
        outcome="not_found" if missing else "answered",
    )
    if missing:
        return json.dumps(not_found())
    return json.dumps(found)


class ApiKeyMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = {key.decode("latin1").lower(): value.decode("latin1") for key, value in scope.get("headers", [])}
        raw = headers.get("authorization", "")
        token = raw[7:].strip() if raw.lower().startswith("bearer ") else ""
        team = team_for_key(token) if token else None
        if not team:
            body = b'{"error":"unauthorized"}'
            await send(
                {
                    "type": "http.response.start",
                    "status": 401,
                    "headers": [
                        (b"content-type", b"application/json"),
                        (b"content-length", str(len(body)).encode()),
                    ],
                }
            )
            await send({"type": "http.response.body", "body": body})
            return
        context = team_context.set(team)
        try:
            await self.app(scope, receive, send)
        finally:
            team_context.reset(context)


def build_app():
    return ApiKeyMiddleware(mcp.streamable_http_app())
