"""Apache Casbin 기반 ReBAC 인가 어댑터."""
from __future__ import annotations

import threading
from collections import deque
from typing import Iterable

import casbin

from mcp_server.adapters.settings import settings
from mcp_server.domain.exceptions import PermissionDeniedError
from mcp_server.domain.models.authz import AuditLogEntry, AuthzDecision
from mcp_server.domain.models.iam import IAMUserProfile
from mcp_server.ports.interfaces import AuthzPort, IAMPort


class CasbinReBACEnforcer(AuthzPort):
    """Apache Casbin 기반 ReBAC 권한 검증기."""

    def __init__(
        self,
        iamClient: IAMPort,
        modelPath: str | None = None,
        policyPath: str | None = None,
    ) -> None:
        self.iamClient = iamClient
        self.modelPath = modelPath or settings.casbinModelPath
        self.policyPath = policyPath or settings.casbinPolicyPath
        self._lock = threading.RLock()
        self._enforcer = casbin.Enforcer(self.modelPath, self.policyPath)
        self._enforcer.enable_auto_save(False)
        self._auditLogs: deque[AuditLogEntry] = deque(maxlen=500)

    def _syncUserIamRoles(self, user: IAMUserProfile) -> None:
        with self._lock:
            self._enforcer.remove_filtered_grouping_policy(0, user.userId)
            for permCode in user.permissionCodes:
                self._enforcer.add_grouping_policy(user.userId, permCode)

    def registerPageRelation(self, pageId: str, spaceKey: str) -> None:
        pageRes = f"page:{pageId}"
        spaceRes = f"space:{spaceKey}"
        with self._lock:
            self._enforcer.remove_filtered_named_grouping_policy("g2", 0, pageRes)
            self._enforcer.add_named_grouping_policy("g2", pageRes, spaceRes)

    async def authorizeSpace(
        self,
        userId: str,
        spaceKey: str,
        action: str,
        toolName: str,
    ) -> AuthzDecision:
        user = await self.iamClient.getUserProfile(userId)
        resource = f"space:{spaceKey}"

        with self._lock:
            self._syncUserIamRoles(user)
            allowed = bool(self._enforcer.enforce(user.userId, resource, action))

        reason = (
            f"허용: 사용자 '{user.userId}'(IAM 권한: {user.permissionCodes})는 "
            f"리소스 '{resource}'에 대한 '{action}' 권한이 있습니다."
            if allowed
            else f"거부(Confused Deputy 차단): 사용자 '{user.userId}'(IAM 권한: {user.permissionCodes})는 "
            f"리소스 '{resource}'에 대한 '{action}' 권한이 없습니다."
        )

        decision = AuthzDecision(
            allowed=allowed,
            userId=user.userId,
            iamPermissions=user.permissionCodes,
            resource=resource,
            action=action,
            reason=reason,
        )
        self._recordAudit(user, toolName, resource, action, allowed, reason)

        if not allowed:
            raise PermissionDeniedError(decision)
        return decision

    async def authorizePage(
        self,
        userId: str,
        pageId: str,
        spaceKey: str,
        action: str,
        toolName: str,
    ) -> AuthzDecision:
        user = await self.iamClient.getUserProfile(userId)
        pageRes = f"page:{pageId}"
        spaceRes = f"space:{spaceKey}"

        with self._lock:
            self._syncUserIamRoles(user)
            self.registerPageRelation(pageId, spaceKey)
            allowed = bool(self._enforcer.enforce(user.userId, pageRes, action))
            if not allowed:
                allowed = bool(self._enforcer.enforce(user.userId, spaceRes, action))

        reason = (
            f"허용: 사용자 '{user.userId}'(IAM 권한: {user.permissionCodes})는 "
            f"페이지 '{pageId}'(소속 공간: '{spaceKey}')에 대한 '{action}' 권한이 있습니다."
            if allowed
            else f"거부(Confused Deputy 차단): 사용자 '{user.userId}'(IAM 권한: {user.permissionCodes})는 "
            f"페이지 '{pageId}'(소속 공간: '{spaceKey}')에 대한 '{action}' 권한이 없습니다."
        )

        decision = AuthzDecision(
            allowed=allowed,
            userId=user.userId,
            iamPermissions=user.permissionCodes,
            resource=f"{pageRes} ({spaceRes})",
            action=action,
            reason=reason,
        )
        self._recordAudit(
            user, toolName, f"{pageRes} ({spaceRes})", action, allowed, reason
        )

        if not allowed:
            raise PermissionDeniedError(decision)
        return decision

    async def getAllowedSpaces(
        self,
        userId: str,
        candidateSpaceKeys: Iterable[str],
        action: str = "read",
    ) -> tuple[IAMUserProfile, list[str]]:
        user = await self.iamClient.getUserProfile(userId)
        allowedKeys: list[str] = []

        with self._lock:
            self._syncUserIamRoles(user)
            for key in candidateSpaceKeys:
                if self._enforcer.enforce(user.userId, f"space:{key}", action):
                    allowedKeys.append(key)

        return user, allowedKeys

    def getPoliciesSnapshot(self) -> dict[str, list[list[str]]]:
        with self._lock:
            return {
                "p": self._enforcer.get_policy(),
                "g": self._enforcer.get_grouping_policy(),
                "g2": self._enforcer.get_named_grouping_policy("g2"),
            }

    def getAuditLogs(self, limit: int = 50) -> list[AuditLogEntry]:
        return list(self._auditLogs)[-limit:]

    def _recordAudit(
        self,
        user: IAMUserProfile,
        toolName: str,
        resource: str,
        action: str,
        allowed: bool,
        detail: str,
    ) -> None:
        self._auditLogs.append(
            AuditLogEntry(
                userId=user.userId,
                iamPermissions=list(user.permissionCodes),
                toolName=toolName,
                resource=resource,
                action=action,
                decision="ALLOW" if allowed else "DENY",
                detail=detail,
            )
        )
