"""FastAPI + MCP 서버 엔트리포인트."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from mcp_server.http.container import mcpHttpApp, mcpServer
from mcp_server.http.middleware import bindAuthenticatedUserMiddleware
from mcp_server.http.routes import router as coreRouter


@asynccontextmanager
async def lifespan(_app: FastAPI):
    async with mcpServer.session_manager.run():
        yield


def createApp() -> FastAPI:
    application = FastAPI(
        title="mcp_atlassian_confluence_ReBAC",
        description=(
            "사내 SSO(OIDC/JWT) + 사내 IAM 기능권한(CFR 101/202/303) + Apache Casbin ReBAC를 적용하여 "
            "AI Agent의 대리인 혼동(Confused Deputy)을 방지하는 Atlassian Confluence MCP FastAPI 서버"
        ),
        version="0.3.0",
        lifespan=lifespan,
    )

    application.middleware("http")(bindAuthenticatedUserMiddleware)
    application.include_router(coreRouter)

    # 테스트/시뮬레이션 인프라가 존재할 때만 대시보드 및 시뮬레이터 라우트 연결
    try:
        from test_infra.simulator.flow_routes import router as simulatorRouter

        application.include_router(simulatorRouter)
    except ImportError:
        pass

    application.mount("/mcp", mcpHttpApp)
    return application


app = createApp()
