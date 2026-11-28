"""테스트 인프라 HTTP 라우트 (웹 대시보드 + 시뮬레이터)."""
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from mcp_server.domain.exceptions import IAMUserNotFoundError
from mcp_server.domain.models.sso import SSOIdentity
from mcp_server.http.container import (
    authorizedService,
    casbinEnforcer,
    confluenceClient,
    iamClient,
    ssoProvider,
)
from mcp_server.http.dependencies import getOptionalSsoIdentity, requireUserId
from test_infra.simulator.flow_simulator import FlowSimulator

STATIC_DIR = Path(__file__).resolve().parent / "static"

flowSimulator = FlowSimulator(
    iamClient=iamClient,
    ssoProvider=ssoProvider,
    casbinEnforcer=casbinEnforcer,
    confluenceClient=confluenceClient,
    authorizedService=authorizedService,
)

router = APIRouter()


class FlowSimulateRequest(BaseModel):
    toolName: str
    arguments: dict[str, Any] = {}
    spoofedUserId: str | None = None


@router.get("/", include_in_schema=False)
async def serveDashboard():
    """테스트용 파이프라인 시각화 웹페이지."""
    return FileResponse(STATIC_DIR / "index.html")


@router.post("/api/flow/simulate", tags=["Test Simulator"])
async def simulateFullFlow(
    payload: FlowSimulateRequest,
    userId: str = Depends(requireUserId),
    ssoIdentity: SSOIdentity | None = Depends(getOptionalSsoIdentity),
):
    try:
        return await flowSimulator.simulate(
            toolName=payload.toolName,
            arguments=payload.arguments,
            userId=userId,
            ssoIdentity=ssoIdentity,
            spoofedUserId=payload.spoofedUserId,
        )
    except IAMUserNotFoundError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
