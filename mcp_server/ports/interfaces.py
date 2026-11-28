"""애플리케이션 포트 인터페이스 (Hexagonal Architecture)."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Iterable

from mcp_server.domain.models.authz import AuditLogEntry, AuthzDecision
from mcp_server.domain.models.confluence import ConfluencePage, ConfluenceSpace
from mcp_server.domain.models.iam import IAMFunctionPermission, IAMUserProfile
from mcp_server.domain.models.sso import SSOIdentity, SSOLoginResponse


class IAMPort(ABC):
    @abstractmethod
    def listFunctionPermissions(self) -> list[IAMFunctionPermission]: ...

    @abstractmethod
    def listUsers(self) -> list[IAMUserProfile]: ...

    @abstractmethod
    async def getUserProfile(self, userId: str) -> IAMUserProfile: ...

    @abstractmethod
    def setMockUserPermissions(
        self, userId: str, permissionCodes: list[str]
    ) -> IAMUserProfile: ...


class ConfluencePort(ABC):
    @abstractmethod
    async def listAllSpaces(self) -> list[ConfluenceSpace]: ...

    @abstractmethod
    async def getPageRaw(self, pageId: str) -> ConfluencePage: ...

    @abstractmethod
    async def searchPagesInSpaces(
        self, query: str, allowedSpaceKeys: Iterable[str]
    ) -> list[ConfluencePage]: ...

    @abstractmethod
    async def createPageRaw(
        self, spaceKey: str, title: str, body: str, author: str
    ) -> ConfluencePage: ...


class AuthzPort(ABC):
    @abstractmethod
    async def authorizeSpace(
        self, userId: str, spaceKey: str, action: str, toolName: str
    ) -> AuthzDecision: ...

    @abstractmethod
    async def authorizePage(
        self,
        userId: str,
        pageId: str,
        spaceKey: str,
        action: str,
        toolName: str,
    ) -> AuthzDecision: ...

    @abstractmethod
    async def getAllowedSpaces(
        self, userId: str, candidateSpaceKeys: Iterable[str], action: str = "read"
    ) -> tuple[IAMUserProfile, list[str]]: ...

    @abstractmethod
    def registerPageRelation(self, pageId: str, spaceKey: str) -> None: ...

    @abstractmethod
    def getPoliciesSnapshot(self) -> dict[str, list[list[str]]]: ...

    @abstractmethod
    def getAuditLogs(self, limit: int = 50) -> list[AuditLogEntry]: ...


class SSOPort(ABC):
    @abstractmethod
    async def issueToken(self, userId: str) -> SSOLoginResponse: ...

    @abstractmethod
    def verifyToken(self, token: str) -> SSOIdentity: ...
