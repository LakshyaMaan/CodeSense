import uuid
from datetime import datetime, timezone
from typing import List, TYPE_CHECKING
from sqlalchemy import String, DateTime, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base, UUIDPrimaryKeyMixin, TimestampMixin

if TYPE_CHECKING:
    from app.models.submission import CodeSubmission
    from app.models.chat import AIConversation


class Workspace(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "workspaces"

    name: Mapped[str] = mapped_column(String(255), nullable=False, default="Default Workspace")
    session_token: Mapped[str] = mapped_column(String(128), nullable=False, unique=True, index=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    submissions: Mapped[List["CodeSubmission"]] = relationship(
        "CodeSubmission",
        back_populates="workspace",
        cascade="all, delete-orphan",
        order_by="desc(CodeSubmission.created_at)",
    )
    conversations: Mapped[List["AIConversation"]] = relationship(
        "AIConversation",
        back_populates="workspace",
        cascade="all, delete-orphan",
    )
