"""사내 SSO JWT 검증 및 ContextVar 바인딩 미들웨어."""
from __future__ import annotations

from fastapi import Request
from fastapi.responses import JSONResponse

from mcp_server.adapters.settings import settings
from mcp_server.domain.exceptions import SSOAuthError
from mcp_server.http.container import ssoProvider
from mcp_server.mcp.context import currentUserIdCtx


def extractBearerToken(authorization: str | None) -> str | None:
    if not authorization:
        return None
    parts = authorization.strip().split(" ", 1)
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1].strip()
    return None


async def bindAuthenticatedUserMiddleware(request: Request, callNext):
    """모든 HTTP 및 /mcp 요청에서 사내 SSO JWT를 검증해 sub를 ContextVar에 바인딩."""
    bearer = extractBearerToken(request.headers.get("Authorization"))
    resolvedUserId: str | None = None

    if bearer:
        try:
            identity = ssoProvider.verifyToken(bearer)
            resolvedUserId = identity.sub
        except SSOAuthError as exc:
            return JSONResponse(status_code=401, content={"detail": str(exc)})
    elif settings.ssoAllowHeaderFallback:
        resolvedUserId = request.headers.get("X-User-Id")

    token = currentUserIdCtx.set(resolvedUserId)
    try:
        return await callNext(request)
    finally:
        currentUserIdCtx.reset(token)
