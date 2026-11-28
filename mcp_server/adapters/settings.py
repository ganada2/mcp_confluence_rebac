"""애플리케이션 설정 (Pydantic Settings)."""
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    confluenceMode: str = Field(default="mock", validation_alias="CONFLUENCE_MODE")
    confluenceBaseUrl: str = Field(
        default="https://your-domain.atlassian.net/wiki",
        validation_alias="CONFLUENCE_BASE_URL",
    )
    confluenceUserEmail: str = Field(
        default="mcp-service-bot@company.com",
        validation_alias="CONFLUENCE_USER_EMAIL",
    )
    confluenceApiToken: str = Field(
        default="app-level-all-space-token-mock",
        validation_alias="CONFLUENCE_API_TOKEN",
    )

    iamMode: str = Field(default="mock", validation_alias="IAM_MODE")
    iamBaseUrl: str = Field(
        default="https://iam.internal.company.com",
        validation_alias="IAM_BASE_URL",
    )

    ssoIssuer: str = Field(
        default="https://sso.internal.company.com",
        validation_alias="SSO_ISSUER",
    )
    ssoAudience: str = Field(
        default="mcp-atlassian-confluence-rebac",
        validation_alias="SSO_AUDIENCE",
    )
    ssoJwtSecret: str = Field(
        default="corp-sso-demo-signing-key-change-in-prod-32bytes",
        validation_alias="SSO_JWT_SECRET",
    )
    ssoJwtAlgorithm: str = Field(default="HS256", validation_alias="SSO_JWT_ALGORITHM")
    ssoTokenTtlSeconds: int = Field(
        default=3600, validation_alias="SSO_TOKEN_TTL_SECONDS"
    )
    ssoAllowHeaderFallback: bool = Field(
        default=True, validation_alias="SSO_ALLOW_HEADER_FALLBACK"
    )

    casbinModelPath: str = Field(
        default=str(PROJECT_ROOT / "mcp_server" / "adapters" / "casbin_model.conf"),
        validation_alias="CASBIN_MODEL_PATH",
    )
    casbinPolicyPath: str = Field(
        default=str(PROJECT_ROOT / "mcp_server" / "adapters" / "casbin_policy.csv"),
        validation_alias="CASBIN_POLICY_PATH",
    )

    host: str = Field(default="0.0.0.0", validation_alias="HOST")
    port: int = Field(default=8000, validation_alias="PORT")


settings = Settings()
