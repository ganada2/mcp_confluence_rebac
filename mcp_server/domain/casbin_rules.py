"""Casbin ReBAC 정책 및 IAM 기능권한 상수."""
from mcp_server.domain.models.iam import IAMFunctionPermission

IAM_FUNCTION_PERMISSIONS: dict[str, IAMFunctionPermission] = {
    "CFR 101": IAMFunctionPermission(
        code="CFR 101",
        name="관리자 전체권한",
        confluenceGroup="CFR 101",
        scopeDescription="Confluence 전체공간 (SPACE_A, SPACE_B 등 모든 공간)",
    ),
    "CFR 202": IAMFunctionPermission(
        code="CFR 202",
        name="A 팀 사용자",
        confluenceGroup="CFR 202",
        scopeDescription="Confluence A공간 (SPACE_A)",
    ),
    "CFR 303": IAMFunctionPermission(
        code="CFR 303",
        name="B 팀 사용자",
        confluenceGroup="CFR 303",
        scopeDescription="Confluence B공간 (SPACE_B)",
    ),
}
