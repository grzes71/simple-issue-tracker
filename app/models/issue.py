from enum import Enum
from datetime import datetime, timezone
from sqlalchemy import String, Text, Integer, ForeignKey, DateTime, Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base
from app.models.tag import issue_tags

class IssueStatus(str, Enum):
    OPEN = "OPEN"
    IN_PROGRESS = "IN_PROGRESS"
    CLOSED = "CLOSED"

class Issue(Base):
    __tablename__ = "issues"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    
    issue_type_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("issue_types.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )
    status: Mapped[IssueStatus] = mapped_column(
        SQLEnum(IssueStatus, name="issue_status", values_callable=lambda x: [e.value for e in x]),
        default=IssueStatus.OPEN,
        nullable=False,
        index=True
    )
    reporter_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )
    # Optional; once set it never changes (enforced in IssueService)
    project_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("projects.id", ondelete="RESTRICT"),
        nullable=True,
        index=True
    )
    assignee_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False
    )
    closed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    # Relationships
    issue_type = relationship("IssueType", back_populates="issues", lazy="joined")
    project = relationship("Project", back_populates="issues", lazy="joined")
    reporter = relationship(
        "User",
        foreign_keys=[reporter_id],
        back_populates="reported_issues",
        lazy="joined"
    )
    assignee = relationship(
        "User",
        foreign_keys=[assignee_id],
        back_populates="assigned_issues",
        lazy="joined"
    )
    tags = relationship(
        "Tag",
        secondary=issue_tags,
        back_populates="issues",
        lazy="selectin"
    )
    comments = relationship(
        "Comment",
        back_populates="issue",
        cascade="all, delete-orphan",
        order_by="Comment.created_at.asc()",
        lazy="raise_on_sql"  # loaded explicitly in IssueService.get_by_id
    )
    attachments = relationship(
        "Attachment",
        back_populates="issue",
        cascade="all, delete-orphan",
        order_by="Attachment.created_at.asc()",
        lazy="raise_on_sql"  # loaded explicitly in IssueService.get_by_id
    )
