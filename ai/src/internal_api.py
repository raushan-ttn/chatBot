from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from src.agent import answer_question
from src.internal_auth import InternalAuthMiddleware, team_from_request
from src.retrieve import get_section, list_sources, search


async def health(_: Request) -> JSONResponse:
    return JSONResponse({"status": "ok"})


async def ask(request: Request) -> JSONResponse:
    body = await request.json()
    question = str(body.get("question") or "")
    team = team_from_request(request, body)
    result = answer_question(question, team)
    return JSONResponse(result)


async def search_route(request: Request) -> JSONResponse:
    body = await request.json()
    query = str(body.get("query") or "")
    team = team_from_request(request, body)
    rows = search(query, team)
    public = [
        {key: row[key] for key in ("doc_id", "title", "section_id", "section_title", "version", "updated_at", "body")}
        for row in rows
    ]
    return JSONResponse({"sections": public})


async def sources(request: Request) -> JSONResponse:
    team = team_from_request(request)
    return JSONResponse({"sources": list_sources(team)})


async def section(request: Request) -> JSONResponse:
    found = get_section(
        request.query_params.get("doc_id") or "",
        request.query_params.get("section_id") or "",
        team_from_request(request),
    )
    if found.get("error") == "not_found":
        return JSONResponse(found, status_code=404)
    return JSONResponse(found)


app = Starlette(
    routes=[
        Route("/health", health, methods=["GET"]),
        Route("/internal/ask", ask, methods=["POST"]),
        Route("/internal/search", search_route, methods=["POST"]),
        Route("/internal/sources", sources, methods=["GET"]),
        Route("/internal/sections", section, methods=["GET"]),
    ]
)
app.add_middleware(InternalAuthMiddleware)
