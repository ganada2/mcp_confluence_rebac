"""SSO 도메인 모델."""
from pydantic import BaseModel


class SSOIdentity(BaseModel):
    sub: str
    displayName: str
    team: str
    iss: str
    aud: str
    jti: str
    authMethod: str = "corp-sso-oidc"
    iat: int
    exp: int


class SSOLoginResponse(BaseModel):
    accessToken: str
    tokenType: str = "Bearer"
    expiresIn: int
    identity: SSOIdentity
    iamPermissions: list[str]
