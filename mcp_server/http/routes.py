"""MCP 서버 HTTP REST 라우트."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from mcp_server.adapters.settings import settings
from mcp_server.domain.exceptions import (
    ConfluenceNotFoundError,
    IAMUserNotFoundError,
    PermissionDeniedError,
)
from mcp_server.domain.models.sso import SSOIdentity
from mcp_server.http.container import (
    authorizedService,
    casbinEnforcer,
    confluenceClient,
    iamClient,
    ssoProvider,
)
from mcp_server.http.dependencies import getOptionalSsoIdentity, requireUserId

router = APIRouter()


class SSOLoginRequest(BaseModel):
    userId: str


class UpdateUserPermissionsRequest(BaseModel):
    permissionCodes: list[str]


class CreatePageRequest(BaseModel):
    spaceKey: str
    title: str
    body: str


@router.get("/health", tags=["System"])
async def health():
    return {
        "status": "ok",
        "service": "mcp_atlassian_confluence_ReBAC",
        "confluenceMode": getattr(confluenceClient, "mode", settings.confluenceMode),
        "iamMode": settings.iamMode,
        "ssoIssuer": ssoProvider.issuer,
        "mcpEndpoint": "/mcp",
        "dashboardUrl": "/",
    }


@router.post("/sso/login", tags=["Corporate SSO"])
async def ssoLogin(payload: SSOLoginRequest):
    try:
        resp = await ssoProvider.issueToken(payload.userId)
        return resp.model_dump()
    except IAMUserNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/sso/verify", tags=["Corporate SSO"])
async def ssoVerify(identity: SSOIdentity | None = Depends(getOptionalSsoIdentity)):
    if identity is None:
        raise HTTPException(
            status_code=401, detail="Authorization: Bearer <JWT> 헤더가 필요합니다."
        )
    return {"valid": True, "identity": identity.model_dump()}


@router.get("/iam/permissions", tags=["IAM"])
async def listIamPermissions():
    return [p.model_dump() for p in iamClient.listFunctionPermissions()]


@router.get("/iam/users", tags=["IAM"])
async def listIamUsers():
    return [u.model_dump() for u in iamClient.listUsers()]


@router.put("/iam/users/{userId}/permissions", tags=["IAM"])
async def updateMockUserPermissions(
    userId: str, payload: UpdateUserPermissionsRequest
):
    try:
        updated = iamClient.setMockUserPermissions(userId, payload.permissionCodes)
        return updated.model_dump()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/authz/policies", tags=["Casbin ReBAC"])
async def getCasbinPolicies():
    return casbinEnforcer.getPoliciesSnapshot()


@router.get("/authz/audit-logs", tags=["Casbin ReBAC"])
async def getAuditLogs(limit: int = 50):
    return [log.model_dump() for log in casbinEnforcer.getAuditLogs(limit=limit)]


@router.get("/api/confluence/whoami", tags=["Confluence (ReBAC Enforced)"])
async def apiWhoami(userId: str = Depends(requireUserId)):
    try:
        return await authorizedService.whoamiPermissions(userId)
    except IAMUserNotFoundError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc


@router.get("/api/confluence/spaces", tags=["Confluence (ReBAC Enforced)"])
async def apiListSpaces(userId: str = Depends(requireUserId)):
    try:
        spaces = await authorizedService.listSpaces(userId)
        return [s.model_dump() for s in spaces]
    except IAMUserNotFoundError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc


@router.get("/api/confluence/search", tags=["Confluence (ReBAC Enforced)"])
async def apiSearchPages(
    query: str = "",
    spaceKey: str | None = None,
    userId: str = Depends(requireUserId),
):
    try:
        return await authorizedService.searchPages(
            userId=userId, query=query, spaceKey=spaceKey
        )
    except PermissionDeniedError as exc:
        raise HTTPException(status_code=403, detail=exc.decision.model_dump()) from exc
    except IAMUserNotFoundError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc


@router.get("/api/confluence/pages/{pageId}", tags=["Confluence (ReBAC Enforced)"])
async def apiGetPage(pageId: str, userId: str = Depends(requireUserId)):
    try:
        page = await authorizedService.getPage(userId=userId, pageId=pageId)
        return page.model_dump()
    except PermissionDeniedError as exc:
        raise HTTPException(status_code=403, detail=exc.decision.model_dump()) from exc
    except ConfluenceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except IAMUserNotFoundError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc


@router.post("/api/confluence/pages", tags=["Confluence (ReBAC Enforced)"])
async def apiCreatePage(
    payload: CreatePageRequest,
    userId: str = Depends(requireUserId),
):
    try:
        page = await authorizedService.createPage(
            userId=userId,
            spaceKey=payload.spaceKey,
            title=payload.title,
            body=payload.body,
        )
        return page.model_dump()
    except PermissionDeniedError as exc:
        raise HTTPException(status_code=403, detail=exc.decision.model_dump()) from exc
    except ConfluenceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except IAMUserNotFoundError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
