"""MCP Server 툴 정의."""
from __future__ import annotations

from mcp.server.mcpserver import MCPServer

from mcp_server.domain.exceptions import (
    ConfluenceNotFoundError,
    IAMUserNotFoundError,
    PermissionDeniedError,
)
from mcp_server.mcp.context import resolveCallerUserId
from mcp_server.service.confluence_service import AuthorizedConfluenceService


def createMcpServer(service: AuthorizedConfluenceService) -> MCPServer:
    mcp = MCPServer(
        name="mcp_atlassian_confluence_ReBAC",
        instructions=(
            "Atlassian Confluence MCP Server with Apache Casbin ReBAC. "
            "모든 Confluence 호출은 사내 IAM 기능권한(CFR 101/202/303)을 기준으로 "
            "대리인 혼동(Confused Deputy) 없이 사용자별 최소 권한으로 실행됩니다."
        ),
    )

    @mcp.tool()
    async def whoami_permissions(userId: str | None = None) -> dict:
        """현재 호출 사용자의 사내 IAM 기능권한(CFR 코드)과 접근 가능한 Confluence 공간 목록을 조회합니다."""
        caller = resolveCallerUserId(userId)
        return await service.whoamiPermissions(caller)

    @mcp.tool()
    async def list_spaces(userId: str | None = None) -> list[dict]:
        """현재 사용자가 Casbin ReBAC 정책상 접근할 수 있는 Confluence 공간(Space) 목록만 반환합니다."""
        caller = resolveCallerUserId(userId)
        spaces = await service.listSpaces(caller)
        return [s.model_dump() for s in spaces]

    @mcp.tool()
    async def search_pages(
        query: str = "",
        spaceKey: str | None = None,
        userId: str | None = None,
    ) -> dict:
        """Confluence 문서를 검색합니다 (사용자 권한으로 공간 자동 스코핑)."""
        caller = resolveCallerUserId(userId)
        try:
            return await service.searchPages(
                userId=caller,
                query=query,
                spaceKey=spaceKey,
            )
        except (PermissionDeniedError, IAMUserNotFoundError) as exc:
            return {"error": "PERMISSION_DENIED", "message": str(exc)}

    @mcp.tool()
    async def get_page(pageId: str, userId: str | None = None) -> dict:
        """특정 Confluence 페이지 상세 내용을 조회합니다."""
        caller = resolveCallerUserId(userId)
        try:
            page = await service.getPage(userId=caller, pageId=pageId)
            return {"status": "ok", "page": page.model_dump()}
        except PermissionDeniedError as exc:
            return {
                "error": "PERMISSION_DENIED",
                "message": str(exc),
                "decision": exc.decision.model_dump(),
            }
        except (ConfluenceNotFoundError, IAMUserNotFoundError) as exc:
            return {"error": "NOT_FOUND_OR_UNAUTHENTICATED", "message": str(exc)}

    @mcp.tool()
    async def create_page(
        spaceKey: str,
        title: str,
        body: str,
        userId: str | None = None,
    ) -> dict:
        """특정 Confluence 공간에 새 페이지를 작성합니다."""
        caller = resolveCallerUserId(userId)
        try:
            page = await service.createPage(
                userId=caller,
                spaceKey=spaceKey,
                title=title,
                body=body,
            )
            return {"status": "created", "page": page.model_dump()}
        except PermissionDeniedError as exc:
            return {
                "error": "PERMISSION_DENIED",
                "message": str(exc),
                "decision": exc.decision.model_dump(),
            }
        except (ConfluenceNotFoundError, IAMUserNotFoundError) as exc:
            return {"error": "NOT_FOUND_OR_UNAUTHENTICATED", "message": str(exc)}

    return mcp
