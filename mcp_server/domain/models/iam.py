"""IAM 도메인 모델."""
from pydantic import BaseModel, Field


class IAMFunctionPermission(BaseModel):
    code: str = Field(..., description="사내 IAM 기능권한 코드 (예: CFR 101, CFR 202, CFR 303)")
    name: str = Field(..., description="권한 설명")
    confluenceGroup: str = Field(..., description="매핑되는 Confluence 그룹권한 코드")
    scopeDescription: str = Field(..., description="허용 공간 범위 설명")


class IAMUserProfile(BaseModel):
    userId: str
    displayName: str
    team: str
    permissionCodes: list[str] = Field(
        default_factory=list,
        description="IAM에 명시된 사용자가 보유한 기능권한 레벨 목록",
    )
