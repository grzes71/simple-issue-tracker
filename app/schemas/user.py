from pydantic import BaseModel, EmailStr, Field
from datetime import datetime
from app.models.user import UserRole

class UserBase(BaseModel):
    email: EmailStr
    name: str = Field(min_length=1, max_length=255)
    role: UserRole = UserRole.USER

class UserCreate(UserBase):
    password: str = Field(min_length=12)

class UserResponse(UserBase):
    id: int
    is_active: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class PasswordChangeRequest(BaseModel):
    current_password: str = Field(min_length=1)
    new_password: str = Field(min_length=12)
    confirm_password: str = Field(min_length=12)

class PasswordChangeResponse(BaseModel):
    status: str = "ok"
    message: str = "Hasło zostało pomyślnie zmienione."
