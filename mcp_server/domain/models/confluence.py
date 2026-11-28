"""Confluence 도메인 모델."""
from pydantic import BaseModel


class ConfluenceSpace(BaseModel):
    key: str
    name: str
    description: str
    requiredGroup: str


class ConfluencePage(BaseModel):
    id: str
    spaceKey: str
    title: str
    body: str
    author: str
    updatedAt: str
