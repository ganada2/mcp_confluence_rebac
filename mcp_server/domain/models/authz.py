"""권한 인가 도메인 모델."""
from datetime import datetime, timezone
from typing import Literal
from pydantic import BaseModel, Field


class AuthzDecision(BaseModel):
    allowed: bool
    userId: str
    iamPermissions: list[str]
    resource: str
    action: str
    reason: str
    evaluatedAt: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class AuditLogEntry(BaseModel):
    timestamp: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    userId: str
    iamPermissions: list[str]
    toolName: str
    resource: str
    action: str
    decision: Literal["ALLOW", "DENY"]
    detail: str
