import os
from contextvars import ContextVar

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from src.access import team_is_known

internal_team: ContextVar[str | None] = ContextVar("internal_team", default=None)


def internal_service_token() -> str:
    return os.environ.get("INTERNAL_SERVICE_TOKEN", "").strip()


def current_internal_team() -> str | None:
    return internal_team.get()


def team_from_request(request: Request, body: dict | None = None) -> str:
    resolved = current_internal_team()
    if resolved:
        return resolved
    if body and "team" in body:
        return str(body.get("team") or "")
    return str(request.query_params.get("team") or "")


class InternalAuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if not request.url.path.startswith("/internal/"):
            return await call_next(request)
        token = internal_service_token()
        if not token:
            return await call_next(request)
        auth = request.headers.get("authorization", "")
        if auth != f"Bearer {token}":
            return JSONResponse({"error": "unauthorized"}, status_code=401)
        team = request.headers.get("x-knowledge-team", "").strip()
        if not team_is_known(team):
            return JSONResponse({"error": "unauthorized"}, status_code=401)
        context = internal_team.set(team)
        try:
            return await call_next(request)
        finally:
            internal_team.reset(context)