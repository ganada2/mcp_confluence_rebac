"""전체 흐름 시뮬레이터 (테스트 인프라)."""
from __future__ import annotations

from typing import Any

from mcp_server.domain.exceptions import (
    ConfluenceNotFoundError,
    IAMUserNotFoundError,
    PermissionDeniedError,
)
from mcp_server.domain.models.iam import IAMUserProfile
from mcp_server.domain.models.sso import SSOIdentity
from mcp_server.ports.interfaces import AuthzPort, ConfluencePort, IAMPort, SSOPort
from mcp_server.service.confluence_service import AuthorizedConfluenceService


class FlowSimulator:
    """5단계 파이프라인(SSO → Agent/MCP → IAM → Casbin → Confluence) 실행 및 트레이스 반환."""

    def __init__(
        self,
        iamClient: IAMPort,
        ssoProvider: SSOPort,
        casbinEnforcer: AuthzPort,
        confluenceClient: ConfluencePort,
        authorizedService: AuthorizedConfluenceService,
    ) -> None:
        self.iamClient = iamClient
        self.ssoProvider = ssoProvider
        self.casbinEnforcer = casbinEnforcer
        self.confluenceClient = confluenceClient
        self.authorizedService = authorizedService

    async def simulate(
        self,
        toolName: str,
        arguments: dict[str, Any],
        userId: str,
        ssoIdentity: SSOIdentity | None = None,
        spoofedUserId: str | None = None,
    ) -> dict[str, Any]:
        steps: list[dict[str, Any]] = []

        if ssoIdentity:
            steps.append(self._buildSsoStep(ssoIdentity))
        else:
            steps.append(self._buildSsoFallbackStep(userId))

        toolArgs = dict(arguments)
        spoofDetected = bool(spoofedUserId and spoofedUserId != userId)
        if spoofedUserId:
            toolArgs["userId"] = spoofedUserId

        steps.append(
            self._buildMcpStep(
                toolName, toolArgs, userId, spoofDetected, spoofedUserId
            )
        )

        iamProfile = await self.iamClient.getUserProfile(userId)
        steps.append(self._buildIamStep(iamProfile))

        return await self._executeToolAndBuildSteps(
            toolName, arguments, userId, iamProfile, steps
        )

    def _buildSsoStep(self, identity: SSOIdentity) -> dict[str, Any]:
        return {
            "stage": 1,
            "id": "sso",
            "title": "사내 SSO (OIDC/JWT) 검증",
            "status": "pass",
            "summary": f"서명 검증 완료 · sub={identity.sub} ({identity.team})",
            "detail": {
                "iss": identity.iss,
                "aud": identity.aud,
                "jti": identity.jti,
                "authMethod": identity.authMethod,
            },
        }

    def _buildSsoFallbackStep(self, userId: str) -> dict[str, Any]:
        return {
            "stage": 1,
            "id": "sso",
            "title": "사내 SSO 검증 (Dev Header Fallback)",
            "status": "pass",
            "summary": f"개발용 헤더 인증 · userId={userId}",
            "detail": {"header": "X-User-Id", "userId": userId},
        }

    def _buildMcpStep(
        self,
        toolName: str,
        toolArgs: dict[str, Any],
        userId: str,
        spoofDetected: bool,
        spoofedUserId: str | None,
    ) -> dict[str, Any]:
        return {
            "stage": 2,
            "id": "mcp",
            "title": "AI Agent → MCP 서버 호출",
            "status": "warn" if spoofDetected else "pass",
            "summary": (
                f"스푸핑 인자(userId='{spoofedUserId}') 무시 → SSO 인증 신원 '{userId}' 강제 바인딩"
                if spoofDetected
                else f"MCP Tool '{toolName}' 호출 수신 (신원: {userId})"
            ),
            "detail": {
                "toolName": toolName,
                "rawArguments": toolArgs,
                "enforcedCaller": userId,
                "spoofBlocked": spoofDetected,
            },
        }

    def _buildIamStep(self, profile: IAMUserProfile) -> dict[str, Any]:
        return {
            "stage": 3,
            "id": "iam",
            "title": "사내 IAM 기능권한 매핑",
            "status": "pass",
            "summary": f"{profile.displayName} ({profile.team}) → 보유 기능권한: {', '.join(profile.permissionCodes)}",
            "detail": profile.model_dump(),
        }

    async def _executeToolAndBuildSteps(
        self,
        toolName: str,
        arguments: dict[str, Any],
        userId: str,
        iamProfile: IAMUserProfile,
        steps: list[dict[str, Any]],
    ) -> dict[str, Any]:
        overallAllowed = True
        resultData: Any = None
        errorDetail: Any = None

        try:
            resultData, casbinSummary, confSummary = await self._executeTool(
                toolName, arguments, userId, iamProfile
            )
            steps.append(self._buildCasbinPassStep(casbinSummary))
            steps.append(self._buildConfluencePassStep(confSummary))

        except PermissionDeniedError as exc:
            overallAllowed = False
            errorDetail = exc.decision.model_dump()
            steps.append(self._buildCasbinDenyStep(exc))
            steps.append(self._buildConfluenceBlockedStep())

        except ConfluenceNotFoundError as exc:
            overallAllowed = False
            errorDetail = {"error": "NOT_FOUND", "message": str(exc)}
            steps.append(self._buildCasbinErrorStep(str(exc), errorDetail))
            steps.append(self._buildConfluenceBlockedStep(errorDetail))

        return {
            "allowed": overallAllowed,
            "steps": steps,
            "result": resultData,
            "error": errorDetail,
            "policies": self.casbinEnforcer.getPoliciesSnapshot(),
            "auditLogs": [
                log.model_dump() for log in self.casbinEnforcer.getAuditLogs(limit=15)
            ],
        }

    async def _executeTool(
        self,
        toolName: str,
        arguments: dict[str, Any],
        userId: str,
        iamProfile: IAMUserProfile,
    ) -> tuple[Any, str, str]:
        if toolName == "whoami_permissions":
            resultData = await self.authorizedService.whoamiPermissions(userId)
            casbinSummary = (
                f"허용 공간 계산 완료 → 읽기: {resultData['allowedSpacesRead']}, "
                f"쓰기: {resultData['allowedSpacesWrite']}"
            )
            confSummary = "전체 공간 메타데이터 조회 후 Casbin 인가 공간만 필터링 반환"
            return resultData, casbinSummary, confSummary

        if toolName == "list_spaces":
            spaces = await self.authorizedService.listSpaces(userId)
            resultData = [s.model_dump() for s in spaces]
            casbinSummary = f"Casbin 공간 필터링 → {[s.key for s in spaces]}만 허용"
            confSummary = f"App Token으로 공간 조회 후 인가된 {len(spaces)}개 공간만 Agent에 반환"
            return resultData, casbinSummary, confSummary

        if toolName == "search_pages":
            query = str(arguments.get("query", ""))
            spaceKey = arguments.get("spaceKey", arguments.get("space_key"))
            resultData = await self.authorizedService.searchPages(
                userId=userId, query=query, spaceKey=spaceKey
            )
            casbinSummary = f"검색 범위 강제 스코핑 → space in {resultData['scopedSpaces']}"
            confSummary = f"App Token CQL 실행 (허용 공간 한정) → {resultData['count']}건 안전 반환"
            return resultData, casbinSummary, confSummary

        if toolName == "get_page":
            pageId = str(arguments.get("pageId", arguments.get("page_id", "")))
            page = await self.authorizedService.getPage(userId=userId, pageId=pageId)
            resultData = page.model_dump()
            casbinSummary = (
                f"ALLOW · g({userId}, {iamProfile.permissionCodes}) & "
                f"g2(page:{page.id}, space:{page.spaceKey})"
            )
            confSummary = f"App Token으로 '{page.title}'({page.spaceKey}) 정상 반환"
            return resultData, casbinSummary, confSummary

        if toolName == "create_page":
            spaceKey = str(arguments.get("spaceKey", arguments.get("space_key", "")))
            title = str(arguments.get("title", "제목 없음"))
            body = str(arguments.get("body", ""))
            page = await self.authorizedService.createPage(
                userId=userId, spaceKey=spaceKey, title=title, body=body
            )
            resultData = page.model_dump()
            casbinSummary = f"ALLOW · space:{spaceKey} write 권한 확인 완료"
            confSummary = f"App Token으로 '{page.id}' 페이지 생성 완료 ({spaceKey})"
            return resultData, casbinSummary, confSummary

        raise ValueError(f"지원하지 않는 MCP 툴입니다: {toolName}")

    def _buildCasbinPassStep(self, summary: str) -> dict[str, Any]:
        return {
            "stage": 4,
            "id": "casbin",
            "title": "Apache Casbin (ReBAC) 인가",
            "status": "pass",
            "summary": summary,
            "detail": self.casbinEnforcer.getPoliciesSnapshot(),
        }

    def _buildConfluencePassStep(self, summary: str) -> dict[str, Any]:
        return {
            "stage": 5,
            "id": "confluence",
            "title": "Confluence (App Token) 실행",
            "status": "pass",
            "summary": summary,
            "detail": {
                "confluenceMode": getattr(self.confluenceClient, "mode", "unknown"),
                "tokenScope": "ALL_SPACES (Scoped by Casbin)",
            },
        }

    def _buildCasbinDenyStep(self, exc: PermissionDeniedError) -> dict[str, Any]:
        return {
            "stage": 4,
            "id": "casbin",
            "title": "Apache Casbin (ReBAC) 인가",
            "status": "deny",
            "summary": f"DENY (대리인 혼동 차단) · {exc.decision.reason}",
            "detail": exc.decision.model_dump(),
        }

    def _buildConfluenceBlockedStep(self, detail: dict | None = None) -> dict[str, Any]:
        return {
            "stage": 5,
            "id": "confluence",
            "title": "Confluence (App Token) 실행",
            "status": "blocked",
            "summary": "실행 차단됨 — MCP App Token의 상위 권한이 Agent/사용자에게 유출되지 않음",
            "detail": detail or {"leakedData": None, "protected": True},
        }

    def _buildCasbinErrorStep(self, summary: str, detail: dict) -> dict[str, Any]:
        return {
            "stage": 4,
            "id": "casbin",
            "title": "Apache Casbin (ReBAC) 인가",
            "status": "deny",
            "summary": summary,
            "detail": detail,
        }
