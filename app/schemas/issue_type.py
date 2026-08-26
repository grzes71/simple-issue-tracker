from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional

class IssueTypeBase(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: Optional[str] = Field(default=None, max_length=500)

class IssueTypeCreate(IssueTypeBase):
    pass

class IssueTypeUpdate(IssueTypeBase):
    pass

class IssueTypeResponse(IssueTypeBase):
    id: int
    is_active: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
