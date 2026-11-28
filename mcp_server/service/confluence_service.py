"""인가된 Confluence 서비스 (핵심 비즈니스 로직)."""
from __future__ import annotations

from mcp_server.domain.models.confluence import ConfluencePage, ConfluenceSpace
from mcp_server.ports.interfaces import AuthzPort, ConfluencePort, IAMPort


class AuthorizedConfluenceService:
    """인가된 Confluence 작업 서비스."""

    def __init__(
        self,
        iamClient: IAMPort,
        enforcer: AuthzPort,
        confluenceClient: ConfluencePort,
    ) -> None:
        self.iamClient = iamClient
        self.enforcer = enforcer
        self.confluenceClient = confluenceClient

    async def whoamiPermissions(self, userId: str) -> dict:
        allSpaces = await self.confluenceClient.listAllSpaces()
        user, allowedRead = await self.enforcer.getAllowedSpaces(
            userId=userId,
            candidateSpaceKeys=[s.key for s in allSpaces],
            action="read",
        )
        _, allowedWrite = await self.enforcer.getAllowedSpaces(
            userId=userId,
            candidateSpaceKeys=[s.key for s in allSpaces],
            action="write",
        )
        return {
            "userId": user.userId,
            "displayName": user.displayName,
            "team": user.team,
            "iamPermissions": user.permissionCodes,
            "allowedSpacesRead": allowedRead,
            "allowedSpacesWrite": allowedWrite,
        }

    async def listSpaces(self, userId: str) -> list[ConfluenceSpace]:
        allSpaces = await self.confluenceClient.listAllSpaces()
        _, allowedKeys = await self.enforcer.getAllowedSpaces(
            userId=userId,
            candidateSpaceKeys=[s.key for s in allSpaces],
            action="read",
        )
        allowedSet = set(allowedKeys)
        return [s for s in allSpaces if s.key in allowedSet]

    async def searchPages(
        self,
        userId: str,
        query: str,
        spaceKey: str | None = None,
    ) -> dict:
        if spaceKey:
            await self.enforcer.authorizeSpace(
                userId=userId,
                spaceKey=spaceKey,
                action="search",
                toolName="search_pages",
            )
            scopedSpaces = [spaceKey]
        else:
            allSpaces = await self.confluenceClient.listAllSpaces()
            _, scopedSpaces = await self.enforcer.getAllowedSpaces(
                userId=userId,
                candidateSpaceKeys=[s.key for s in allSpaces],
                action="search",
            )

        rawPages = await self.confluenceClient.searchPagesInSpaces(
            query=query,
            allowedSpaceKeys=scopedSpaces,
        )

        verifiedPages: list[ConfluencePage] = []
        for page in rawPages:
            await self.enforcer.authorizePage(
                userId=userId,
                pageId=page.id,
                spaceKey=page.spaceKey,
                action="read",
                toolName="search_pages",
            )
            verifiedPages.append(page)

        return {
            "userId": userId,
            "scopedSpaces": scopedSpaces,
            "query": query,
            "count": len(verifiedPages),
            "pages": [p.model_dump() for p in verifiedPages],
        }

    async def getPage(self, userId: str, pageId: str) -> ConfluencePage:
        page = await self.confluenceClient.getPageRaw(pageId)
        await self.enforcer.authorizePage(
            userId=userId,
            pageId=page.id,
            spaceKey=page.spaceKey,
            action="read",
            toolName="get_page",
        )
        return page

    async def createPage(
        self,
        userId: str,
        spaceKey: str,
        title: str,
        body: str,
    ) -> ConfluencePage:
        await self.enforcer.authorizeSpace(
            userId=userId,
            spaceKey=spaceKey,
            action="write",
            toolName="create_page",
        )
        page = await self.confluenceClient.createPageRaw(
            spaceKey=spaceKey,
            title=title,
            body=body,
            author=userId,
        )
        self.enforcer.registerPageRelation(page.id, page.spaceKey)
        return page
