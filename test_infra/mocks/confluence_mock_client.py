"""Mock Confluence 클라이언트 (테스트/개발 인프라)."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Iterable

from mcp_server.domain.exceptions import ConfluenceNotFoundError
from mcp_server.domain.models.confluence import ConfluencePage, ConfluenceSpace
from mcp_server.ports.interfaces import ConfluencePort

DEFAULT_SPACES: dict[str, ConfluenceSpace] = {
    "SPACE_A": ConfluenceSpace(
        key="SPACE_A",
        name="A공간 (A팀 전용 워크스페이스)",
        description="A팀 프로젝트 설계서, API 명세, 내부 기밀 문서 공간",
        requiredGroup="CFR 202",
    ),
    "SPACE_B": ConfluenceSpace(
        key="SPACE_B",
        name="B공간 (B팀 전용 워크스페이스)",
        description="B팀 서비스 운영 가이드, 장애 대응 매뉴얼, 스프린트 문서 공간",
        requiredGroup="CFR 303",
    ),
}

DEFAULT_PAGES: dict[str, ConfluencePage] = {
    "PAGE-A-01": ConfluencePage(
        id="PAGE-A-01",
        spaceKey="SPACE_A",
        title="A팀 차세대 결제 아키텍처 (기밀)",
        body="A팀 전용 문서입니다. 외부 및 타 팀(B팀) 공유 금지. 정산 배치 키 로테이션 정책 포함.",
        author="user_a",
        updatedAt="2026-11-20T09:00:00Z",
    ),
    "PAGE-A-02": ConfluencePage(
        id="PAGE-A-02",
        spaceKey="SPACE_A",
        title="A팀 2026 Q4 로드맵",
        body="A공간 내부 기획 문서: 신규 파트너 온보딩 일정 및 예산 계획.",
        author="user_a",
        updatedAt="2026-11-22T14:30:00Z",
    ),
    "PAGE-B-01": ConfluencePage(
        id="PAGE-B-01",
        spaceKey="SPACE_B",
        title="B팀 서비스 장애 대응 런북",
        body="B팀 전용 운영 문서입니다. 알림 수신 시 5분 내 롤백 절차 및 온콜 담당자 연락망 안내.",
        author="user_b",
        updatedAt="2026-11-24T11:15:00Z",
    ),
    "PAGE-B-02": ConfluencePage(
        id="PAGE-B-02",
        spaceKey="SPACE_B",
        title="B팀 2026 Q4 스프린트 회고",
        body="B공간 스프린트 회고: 배포 자동화 시간 40% 단축 및 모니터링 대시보드 개선 완료.",
        author="user_b",
        updatedAt="2026-11-26T17:45:00Z",
    ),
}


class MockConfluenceClient(ConfluencePort):
    """메모리 기반 Mock Confluence 클라이언트."""

    mode = "mock"

    def __init__(self) -> None:
        self._spaces: dict[str, ConfluenceSpace] = {
            k: v.model_copy(deep=True) for k, v in DEFAULT_SPACES.items()
        }
        self._pages: dict[str, ConfluencePage] = {
            k: v.model_copy(deep=True) for k, v in DEFAULT_PAGES.items()
        }
        self._pageSeq = 100

    async def listAllSpaces(self) -> list[ConfluenceSpace]:
        return [s.model_copy(deep=True) for s in self._spaces.values()]

    async def getPageRaw(self, pageId: str) -> ConfluencePage:
        page = self._pages.get(pageId)
        if page is None:
            raise ConfluenceNotFoundError(f"페이지를 찾을 수 없습니다: {pageId}")
        return page.model_copy(deep=True)

    async def searchPagesInSpaces(
        self, query: str, allowedSpaceKeys: Iterable[str]
    ) -> list[ConfluencePage]:
        spaces = list(allowedSpaceKeys)
        if not spaces:
            return []

        qLower = query.strip().lower()
        allowedSet = set(spaces)
        matched: list[ConfluencePage] = []
        for page in self._pages.values():
            if page.spaceKey not in allowedSet:
                continue
            if not qLower or (
                qLower in page.title.lower() or qLower in page.body.lower()
            ):
                matched.append(page.model_copy(deep=True))
        return matched

    async def createPageRaw(
        self, spaceKey: str, title: str, body: str, author: str
    ) -> ConfluencePage:
        if spaceKey not in self._spaces:
            raise ConfluenceNotFoundError(f"존재하지 않는 공간입니다: {spaceKey}")

        self._pageSeq += 1
        newId = f"PAGE-{spaceKey.replace('SPACE_', '')}-{self._pageSeq}"
        newPage = ConfluencePage(
            id=newId,
            spaceKey=spaceKey,
            title=title,
            body=body,
            author=author,
            updatedAt=datetime.now(timezone.utc).isoformat(),
        )
        self._pages[newId] = newPage
        return newPage.model_copy(deep=True)
