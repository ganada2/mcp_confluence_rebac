"""Mock IAM 클라이언트 (테스트/개발 인프라)."""
from __future__ import annotations

from mcp_server.domain.casbin_rules import IAM_FUNCTION_PERMISSIONS
from mcp_server.domain.exceptions import IAMUserNotFoundError
from mcp_server.domain.models.iam import IAMFunctionPermission, IAMUserProfile
from mcp_server.ports.interfaces import IAMPort

DEFAULT_IAM_USERS: dict[str, IAMUserProfile] = {
    "admin": IAMUserProfile(
        userId="admin",
        displayName="관리자",
        team="플랫폼 보안팀",
        permissionCodes=["CFR 101"],
    ),
    "user_a": IAMUserProfile(
        userId="user_a",
        displayName="사용자 A",
        team="A 팀",
        permissionCodes=["CFR 202"],
    ),
    "user_b": IAMUserProfile(
        userId="user_b",
        displayName="사용자 B",
        team="B 팀",
        permissionCodes=["CFR 303"],
    ),
}


class MockIAMClient(IAMPort):
    """메모리 기반 Mock IAM 클라이언트."""

    def __init__(self) -> None:
        self._mockUsers: dict[str, IAMUserProfile] = {
            uid: profile.model_copy(deep=True)
            for uid, profile in DEFAULT_IAM_USERS.items()
        }

    def listFunctionPermissions(self) -> list[IAMFunctionPermission]:
        return list(IAM_FUNCTION_PERMISSIONS.values())

    def listUsers(self) -> list[IAMUserProfile]:
        return list(self._mockUsers.values())

    async def getUserProfile(self, userId: str) -> IAMUserProfile:
        if not userId or not userId.strip():
            raise IAMUserNotFoundError("사용자 ID(userId)가 비어 있습니다.")

        normalizedId = userId.strip()
        profile = self._mockUsers.get(normalizedId)
        if profile is None:
            raise IAMUserNotFoundError(
                f"사내 IAM에 등록되지 않은 사용자입니다: '{normalizedId}'"
            )
        return profile.model_copy(deep=True)

    def setMockUserPermissions(
        self, userId: str, permissionCodes: list[str]
    ) -> IAMUserProfile:
        unknown = [c for c in permissionCodes if c not in IAM_FUNCTION_PERMISSIONS]
        if unknown:
            raise ValueError(f"알 수 없는 IAM 기능권한 코드입니다: {unknown}")

        if userId in self._mockUsers:
            self._mockUsers[userId].permissionCodes = list(permissionCodes)
        else:
            self._mockUsers[userId] = IAMUserProfile(
                userId=userId,
                displayName=userId,
                team="Custom",
                permissionCodes=list(permissionCodes),
            )
        return self._mockUsers[userId].model_copy(deep=True)
