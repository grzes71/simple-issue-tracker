from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional, List
from app.models.issue import IssueStatus
from app.schemas.user import UserResponse
from app.schemas.issue_type import IssueTypeResponse
from app.schemas.tag import TagResponse
from app.schemas.comment import CommentResponse

class IssueBase(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: Optional[str] = None
    issue_type_id: int
    assignee_id: Optional[int] = None

class IssueCreate(IssueBase):
    tags: Optional[str] = None

class IssueUpdate(IssueBase):
    tags: Optional[str] = None

class IssueStatusUpdate(BaseModel):
    status: IssueStatus

class IssueResponse(BaseModel):
    id: int
    title: str
    description: Optional[str]
    status: IssueStatus
    issue_type: IssueTypeResponse
    reporter: UserResponse
    assignee: Optional[UserResponse]
    tags: List[TagResponse]
    created_at: datetime
    updated_at: datetime
    closed_at: Optional[datetime]

    class Config:
        from_attributes = True
