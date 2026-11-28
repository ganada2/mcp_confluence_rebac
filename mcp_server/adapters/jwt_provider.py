"""사내 SSO (OIDC/JWT) 인증 프로바이더 구현."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import jwt

from mcp_server.adapters.settings import settings
from mcp_server.domain.exceptions import SSOAuthError
from mcp_server.domain.models.sso import SSOIdentity, SSOLoginResponse
from mcp_server.ports.interfaces import IAMPort, SSOPort


class JwtSSOProvider(SSOPort):
    """OIDC/JWT 기반 사내 SSO 토큰 발급 및 검증기."""

    def __init__(self, iamClient: IAMPort) -> None:
        self.iamClient = iamClient
        self.secret = settings.ssoJwtSecret
        self.algorithm = settings.ssoJwtAlgorithm
        self.issuer = settings.ssoIssuer
        self.audience = settings.ssoAudience
        self.ttlSeconds = settings.ssoTokenTtlSeconds

    async def issueToken(self, userId: str) -> SSOLoginResponse:
        profile = await self.iamClient.getUserProfile(userId)
        now = datetime.now(timezone.utc)
        exp = now + timedelta(seconds=self.ttlSeconds)
        jti = f"sso-{uuid.uuid4().hex[:12]}"

        payload = {
            "sub": profile.userId,
            "displayName": profile.displayName,
            "team": profile.team,
            "iss": self.issuer,
            "aud": self.audience,
            "jti": jti,
            "authMethod": "corp-sso-oidc",
            "iat": int(now.timestamp()),
            "exp": int(exp.timestamp()),
        }
        token = jwt.encode(payload, self.secret, algorithm=self.algorithm)

        return SSOLoginResponse(
            accessToken=token,
            expiresIn=self.ttlSeconds,
            identity=SSOIdentity(**payload),
            iamPermissions=profile.permissionCodes,
        )

    def verifyToken(self, token: str) -> SSOIdentity:
        try:
            decoded = jwt.decode(
                token,
                self.secret,
                algorithms=[self.algorithm],
                audience=self.audience,
                issuer=self.issuer,
            )
            return SSOIdentity(**decoded)
        except jwt.ExpiredSignatureError as exc:
            raise SSOAuthError("사내 SSO 토큰이 만료되었습니다. 다시 로그인해 주세요.") from exc
        except jwt.InvalidTokenError as exc:
            raise SSOAuthError(f"유효하지 않은 사내 SSO 토큰입니다: {exc}") from exc
