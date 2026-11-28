"""MCP 호출 사용자 컨텍스트 관리 (대리인 혼동 방지)."""
from __future__ import annotations

from contextvars import ContextVar

from mcp_server.domain.exceptions import IAMUserNotFoundError

currentUserIdCtx: ContextVar[str | None] = ContextVar(
    "currentUserIdCtx", default=None
)


def resolveCallerUserId(explicitUserId: str | None = None) -> str:
    """
    HTTP/MCP 미들웨어가 SSO JWT로 검증하여 바인딩한 `currentUserIdCtx`가 있으면
    LLM/Agent가 넘긴 `explicitUserId`를 무시하고 반드시 검증된 신원을 우선 사용한다.
    """
    ctxUser = currentUserIdCtx.get()
    if ctxUser:
        return ctxUser
    if explicitUserId:
        return explicitUserId
    raise IAMUserNotFoundError(
        "호출 사용자 식별 정보(Authorization: Bearer 또는 X-User-Id)가 없어 요청을 거부합니다."
    )
