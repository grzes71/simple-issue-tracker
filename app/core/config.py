from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field
import os

class Settings(BaseSettings):
    DATABASE_URL: str = Field(
        default="postgresql+asyncpg://postgres:postgres@localhost:5432/issue_tracker",
        description="Async database connection string"
    )
    SECRET_KEY: str = Field(
        default="development-secret-key-change-in-production-min-32-chars",
        description="Secret key for signing session cookies and CSRF tokens"
    )
    ADMIN_EMAIL: str = Field(default="admin@example.com", description="First admin email")
    ADMIN_PASSWORD: str = Field(default="AdminPassword123!", description="First admin password")
    ADMIN_NAME: str = Field(default="Administrator", description="First admin display name")
    
    DOMAIN: str = Field(default="localhost", description="Target domain for deployment")
    PORT: int = Field(default=8000, description="Web server port")
    ENVIRONMENT: str = Field(default="development", description="development / production")
    
    SESSION_COOKIE_NAME: str = "issue_tracker_session"
    SESSION_MAX_AGE: int = 60 * 60 * 24 * 7  # 7 days in seconds
    
    # Attachments configuration
    UPLOAD_DIR: str = Field(default="data/uploads", description="Directory path for file uploads")
    MAX_UPLOAD_SIZE: int = Field(default=10 * 1024 * 1024, description="Maximum file upload size in bytes (default: 10MB)")
    THUMBNAIL_MAX_SIZE: int = Field(default=240, description="Max width/height of image thumbnails in pixels")

    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.lower() == "production"

settings = Settings()
