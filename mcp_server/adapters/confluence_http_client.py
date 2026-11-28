"""실제 Atlassian Confluence REST API 클라이언트 구현 (App-Level Token 기반)."""
from __future__ import annotations

import base64
from datetime import datetime, timezone
from typing import Iterable

import httpx

from mcp_server.adapters.settings import settings
from mcp_server.domain.exceptions import ConfluenceNotFoundError
from mcp_server.domain.models.confluence import ConfluencePage, ConfluenceSpace
from mcp_server.ports.interfaces import ConfluencePort


class HttpConfluenceClient(ConfluencePort):
    """Atlassian Confluence REST API 클라이언트."""

    mode = "real"

    def __init__(
        self,
        baseUrl: str | None = None,
        userEmail: str | None = None,
        apiToken: str | None = None,
    ) -> None:
        self.baseUrl = (baseUrl or settings.confluenceBaseUrl).rstrip("/")
        self.userEmail = userEmail or settings.confluenceUserEmail
        self.apiToken = apiToken or settings.confluenceApiToken

    def _buildAuthHeaders(self) -> dict[str, str]:
        raw = f"{self.userEmail}:{self.apiToken}".encode("utf-8")
        encoded = base64.b64encode(raw).decode("ascii")
        return {
            "Authorization": f"Basic {encoded}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        }

    async def listAllSpaces(self) -> list[ConfluenceSpace]:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                f"{self.baseUrl}/rest/api/space",
                headers=self._buildAuthHeaders(),
                params={"limit": 100},
            )
            resp.raise_for_status()
            results = resp.json().get("results", [])
            return [
                ConfluenceSpace(
                    key=item["key"],
                    name=item.get("name", item["key"]),
                    description=item.get("description", {})
                    .get("plain", {})
                    .get("value", ""),
                    requiredGroup="CONFLUENCE_GROUP",
                )
                for item in results
            ]

    async def getPageRaw(self, pageId: str) -> ConfluencePage:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                f"{self.baseUrl}/rest/api/content/{pageId}",
                headers=self._buildAuthHeaders(),
                params={"expand": "space,body.storage,version,history"},
            )
            if resp.status_code == 404:
                raise ConfluenceNotFoundError(f"페이지를 찾을 수 없습니다: {pageId}")
            resp.raise_for_status()
            data = resp.json()
            return ConfluencePage(
                id=str(data["id"]),
                spaceKey=data["space"]["key"],
                title=data["title"],
                body=data.get("body", {}).get("storage", {}).get("value", ""),
                author=data.get("history", {})
                .get("createdBy", {})
                .get("displayName", "unknown"),
                updatedAt=data.get("version", {}).get(
                    "when", datetime.now(timezone.utc).isoformat()
                ),
            )

    async def searchPagesInSpaces(
        self, query: str, allowedSpaceKeys: Iterable[str]
    ) -> list[ConfluencePage]:
        spaces = list(allowedSpaceKeys)
        if not spaces:
            return []

        quoted = ", ".join(f'"{k}"' for k in spaces)
        safeQuery = query.replace('"', '\\"')
        cql = f'type = "page" AND space in ({quoted})'
        if safeQuery.strip():
            cql += f' AND text ~ "{safeQuery}"'

        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                f"{self.baseUrl}/rest/api/content/search",
                headers=self._buildAuthHeaders(),
                params={"cql": cql, "limit": 25, "expand": "space,body.storage,version"},
            )
            resp.raise_for_status()
            items = resp.json().get("results", [])
            return [
                ConfluencePage(
                    id=str(item["id"]),
                    spaceKey=item["space"]["key"],
                    title=item["title"],
                    body=item.get("body", {}).get("storage", {}).get("value", ""),
                    author="confluence",
                    updatedAt=item.get("version", {}).get(
                        "when", datetime.now(timezone.utc).isoformat()
                    ),
                )
                for item in items
            ]

    async def createPageRaw(
        self, spaceKey: str, title: str, body: str, author: str
    ) -> ConfluencePage:
        payload = {
            "type": "page",
            "title": title,
            "space": {"key": spaceKey},
            "body": {"storage": {"value": body, "representation": "storage"}},
        }
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                f"{self.baseUrl}/rest/api/content",
                headers=self._buildAuthHeaders(),
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()
            return ConfluencePage(
                id=str(data["id"]),
                spaceKey=spaceKey,
                title=data["title"],
                body=body,
                author=author,
                updatedAt=datetime.now(timezone.utc).isoformat(),
            )
