from pydantic import BaseModel
from datetime import datetime
from typing import Optional
from app.schemas.user import UserResponse

class AttachmentResponse(BaseModel):
    id: int
    original_filename: str
    content_type: str
    file_size: int
    is_image: bool
    thumbnail_path: Optional[str] = None
    created_at: datetime
    uploaded_by: UserResponse
    issue_id: Optional[int] = None
    comment_id: Optional[int] = None

    class Config:
        from_attributes = True
