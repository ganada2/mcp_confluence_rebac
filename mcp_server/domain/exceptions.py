"""도메인 예외 정의."""
from mcp_server.domain.models.authz import AuthzDecision


class PermissionDeniedError(Exception):
    """Casbin ReBAC 정책에 의해 접근이 거부되었을 때 발생 (Confused Deputy 차단)."""

    def __init__(self, decision: AuthzDecision) -> None:
        self.decision = decision
        super().__init__(decision.reason)


class ConfluenceNotFoundError(Exception):
    """요청한 Confluence 공간 또는 페이지가 존재하지 않을 때 발생."""


class IAMUserNotFoundError(Exception):
    """사내 IAM에 등록되지 않은 사용자 요청 시 발생."""


class SSOAuthError(Exception):
    """사내 SSO JWT 토큰 검증 실패."""
