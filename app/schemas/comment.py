from pydantic import BaseModel, Field
from datetime import datetime
from app.schemas.user import UserResponse

class CommentCreate(BaseModel):
    content: str = Field(min_length=1)

class CommentUpdate(BaseModel):
    content: str = Field(min_length=1)

class CommentResponse(BaseModel):
    id: int
    issue_id: int
    author: UserResponse
    content: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
