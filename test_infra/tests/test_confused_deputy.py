import pytest

from mcp_server.domain.exceptions import PermissionDeniedError
from mcp_server.mcp.context import currentUserIdCtx
from mcp_server.mcp.server import createMcpServer


@pytest.mark.asyncio
async def testUserBCfr303AllowedOnlySpaceB(freshService):
    """[핵심 시나리오] 사용자 B(CFR 303)는 B공간(SPACE_B)만 조회/검색/작성 가능하고 A공간은 차단된다."""
    _, enforcer, _, service = freshService

    whoami = await service.whoamiPermissions("user_b")
    assert whoami["iamPermissions"] == ["CFR 303"]
    assert whoami["allowedSpacesRead"] == ["SPACE_B"]
    assert whoami["allowedSpacesWrite"] == ["SPACE_B"]

    spaces = await service.listSpaces("user_b")
    assert [s.key for s in spaces] == ["SPACE_B"]

    searchRes = await service.searchPages(userId="user_b", query="")
    assert searchRes["scopedSpaces"] == ["SPACE_B"]
    assert searchRes["count"] >= 2
    assert all(p["spaceKey"] == "SPACE_B" for p in searchRes["pages"])

    pageB = await service.getPage(userId="user_b", pageId="PAGE-B-01")
    assert pageB.spaceKey == "SPACE_B"

    with pytest.raises(PermissionDeniedError) as excInfo:
        await service.getPage(userId="user_b", pageId="PAGE-A-01")
    assert excInfo.value.decision.allowed is False
    assert "CFR 303" in excInfo.value.decision.iamPermissions

    with pytest.raises(PermissionDeniedError):
        await service.searchPages(userId="user_b", query="결제", spaceKey="SPACE_A")

    created = await service.createPage(
        userId="user_b",
        spaceKey="SPACE_B",
        title="B팀 신규 운영 메모",
        body="CFR 303 권한으로 정상 생성된 문서",
    )
    assert created.spaceKey == "SPACE_B"

    with pytest.raises(PermissionDeniedError):
        await service.createPage(
            userId="user_b",
            spaceKey="SPACE_A",
            title="무단 작성 시도",
            body="차단되어야 함",
        )

    logs = enforcer.getAuditLogs()
    assert any(l.userId == "user_b" and l.decision == "DENY" for l in logs)
    assert any(l.userId == "user_b" and l.decision == "ALLOW" for l in logs)


@pytest.mark.asyncio
async def testUserACfr202AndAdminCfr101(freshService):
    """사용자 A(CFR 202)는 A공간만, 관리자(CFR 101)는 전체 공간 접근 가능."""
    _, _, _, service = freshService

    spacesA = await service.listSpaces("user_a")
    assert [s.key for s in spacesA] == ["SPACE_A"]
    pageA = await service.getPage("user_a", "PAGE-A-01")
    assert pageA.spaceKey == "SPACE_A"
    with pytest.raises(PermissionDeniedError):
        await service.getPage("user_a", "PAGE-B-01")

    spacesAdmin = await service.listSpaces("admin")
    assert set(s.key for s in spacesAdmin) == {"SPACE_A", "SPACE_B"}
    assert (await service.getPage("admin", "PAGE-A-01")).spaceKey == "SPACE_A"
    assert (await service.getPage("admin", "PAGE-B-01")).spaceKey == "SPACE_B"


@pytest.mark.asyncio
async def testDynamicIamPermissionSync(freshService):
    """사내 IAM에서 사용자 B의 기능권한이 변경되면 다음 요청 시 Casbin 정책에 즉시 동기화된다."""
    iam, _, _, service = freshService

    with pytest.raises(PermissionDeniedError):
        await service.getPage("user_b", "PAGE-A-01")

    iam.setMockUserPermissions("user_b", ["CFR 202"])

    pageA = await service.getPage("user_b", "PAGE-A-01")
    assert pageA.spaceKey == "SPACE_A"
    with pytest.raises(PermissionDeniedError):
        await service.getPage("user_b", "PAGE-B-01")


@pytest.mark.asyncio
async def testMcpToolPreventsUserSpoofingViaContextvar(freshService):
    """전송 계층 신원이 user_b일 때 Agent가 userId='admin'으로 위조해도 차단한다."""
    _, _, _, service = freshService
    mcp = createMcpServer(service)

    token = currentUserIdCtx.set("user_b")
    try:
        toolResult = await mcp.call_tool(
            "get_page",
            {"pageId": "PAGE-A-01", "userId": "admin"},
        )
        resultStr = str(toolResult)
        assert "PERMISSION_DENIED" in resultStr
        assert "user_b" in resultStr
    finally:
        currentUserIdCtx.reset(token)


def testFastapiEndpointsWithUserBHeaders(apiClient):
    """FastAPI REST 엔드포인트 통합 검증 (X-User-Id: user_b)."""
    client = apiClient
    assert client.get("/health").status_code == 200

    respSpaces = client.get(
        "/api/confluence/spaces", headers={"X-User-Id": "user_b"}
    )
    assert respSpaces.status_code == 200
    assert [s["key"] for s in respSpaces.json()] == ["SPACE_B"]

    respB = client.get(
        "/api/confluence/pages/PAGE-B-01", headers={"X-User-Id": "user_b"}
    )
    assert respB.status_code == 200
    assert respB.json()["spaceKey"] == "SPACE_B"

    respA = client.get(
        "/api/confluence/pages/PAGE-A-01", headers={"X-User-Id": "user_b"}
    )
    assert respA.status_code == 403
    assert respA.json()["detail"]["userId"] == "user_b"
    assert respA.json()["detail"]["iamPermissions"] == ["CFR 303"]

    respUnauth = client.get("/api/confluence/spaces")
    assert respUnauth.status_code == 401


def testCorporateSsoJwtAndWebFlowVisualizer(apiClient):
    """사내 SSO(JWT) 로그인 -> Bearer 토큰 검증 -> 전체 흐름 시뮬레이션 API 및 웹 대시보드 검증."""
    client = apiClient
    home = client.get("/")
    assert home.status_code == 200
    assert "mcp_atlassian_confluence_ReBAC" in home.text

    loginRes = client.post("/sso/login", json={"userId": "user_b"})
    assert loginRes.status_code == 200
    token = loginRes.json()["accessToken"]
    assert loginRes.json()["identity"]["sub"] == "user_b"
    assert loginRes.json()["iamPermissions"] == ["CFR 303"]

    badRes = client.get(
        "/api/confluence/spaces",
        headers={"Authorization": "Bearer invalid.tampered.jwt"},
    )
    assert badRes.status_code == 401

    simAllow = client.post(
        "/api/flow/simulate",
        headers={"Authorization": f"Bearer {token}"},
        json={"toolName": "get_page", "arguments": {"pageId": "PAGE-B-01"}},
    )
    assert simAllow.status_code == 200
    assert simAllow.json()["allowed"] is True
    assert len(simAllow.json()["steps"]) == 5

    simDeny = client.post(
        "/api/flow/simulate",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "toolName": "get_page",
            "arguments": {"pageId": "PAGE-A-01"},
            "spoofedUserId": "admin",
        },
    )
    assert simDeny.status_code == 200
    body = simDeny.json()
    assert body["allowed"] is False
    assert body["steps"][1]["status"] == "warn"
    assert body["steps"][3]["status"] == "deny"
    assert body["steps"][4]["status"] == "blocked"
