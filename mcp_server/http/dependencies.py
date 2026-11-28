"""인증 FastAPI Depends 함수."""
from __future__ import annotations

from typing import Annotated

from fastapi import Header, HTTPException

from mcp_server.adapters.settings import settings
from mcp_server.domain.exceptions import SSOAuthError
from mcp_server.domain.models.sso import SSOIdentity
from mcp_server.http.container import ssoProvider
from mcp_server.http.middleware import extractBearerToken


def requireUserId(
    authorization: Annotated[str | None, Header(alias="Authorization")] = None,
    xUserId: Annotated[str | None, Header(alias="X-User-Id")] = None,
) -> str:
    bearer = extractBearerToken(authorization)
    if bearer:
        try:
            identity = ssoProvider.verifyToken(bearer)
            return identity.sub
        except SSOAuthError as exc:
            raise HTTPException(status_code=401, detail=str(exc)) from exc

    if settings.ssoAllowHeaderFallback and xUserId:
        return xUserId

    raise HTTPException(
        status_code=401,
        detail="사내 SSO 토큰(Authorization: Bearer <JWT>) 또는 X-User-Id 헤더가 필요합니다.",
    )


def getOptionalSsoIdentity(
    authorization: Annotated[str | None, Header(alias="Authorization")] = None,
) -> SSOIdentity | None:
    bearer = extractBearerToken(authorization)
    if not bearer:
        return None
    try:
        return ssoProvider.verifyToken(bearer)
    except SSOAuthError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
