"""HTTP IAM 클라이언트 구현 (실제 사내 IAM REST API 연동용)."""
from __future__ import annotations

import httpx

from mcp_server.adapters.settings import settings
from mcp_server.domain.casbin_rules import IAM_FUNCTION_PERMISSIONS
from mcp_server.domain.exceptions import IAMUserNotFoundError
from mcp_server.domain.models.iam import IAMFunctionPermission, IAMUserProfile
from mcp_server.ports.interfaces import IAMPort


class HttpIAMClient(IAMPort):
    """사내 IAM REST API 호출 클라이언트."""

    def __init__(self, baseUrl: str | None = None) -> None:
        self.baseUrl = (baseUrl or settings.iamBaseUrl).rstrip("/")

    def listFunctionPermissions(self) -> list[IAMFunctionPermission]:
        return list(IAM_FUNCTION_PERMISSIONS.values())

    def listUsers(self) -> list[IAMUserProfile]:
        return []

    async def getUserProfile(self, userId: str) -> IAMUserProfile:
        if not userId or not userId.strip():
            raise IAMUserNotFoundError("사용자 ID(userId)가 비어 있습니다.")
        normalizedId = userId.strip()

        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(
                f"{self.baseUrl}/api/v1/users/{normalizedId}/permissions"
            )
            if resp.status_code == 404:
                raise IAMUserNotFoundError(
                    f"사내 IAM에서 사용자 '{normalizedId}'를 찾을 수 없습니다."
                )
            resp.raise_for_status()
            return IAMUserProfile(**resp.json())

    def setMockUserPermissions(
        self, userId: str, permissionCodes: list[str]
    ) -> IAMUserProfile:
        raise NotImplementedError("HTTP IAM 모드에서는 런타임 목업 권한 변경을 지원하지 않습니다.")
