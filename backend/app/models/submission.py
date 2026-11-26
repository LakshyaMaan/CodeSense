import uuid
from typing import List, TYPE_CHECKING
from sqlalchemy import String, Text, Integer, CheckConstraint, ForeignKey, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base, UUIDPrimaryKeyMixin, TimestampMixin

if TYPE_CHECKING:
    from app.models.workspace import Workspace
    from app.models.analysis import AnalysisRun
    from app.models.execution import ExecutionRun
    from app.models.test_suite import GeneratedTestSuite
    from app.models.patch import CodePatch
    from app.models.chat import ChatMessage


class CodeSubmission(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "code_submissions"
    __table_args__ = (
        CheckConstraint("line_count >= 1 AND line_count <= 1000", name="chk_submissions_line_count"),
        CheckConstraint("byte_size >= 1 AND byte_size <= 65536", name="chk_submissions_byte_size"),
        Index("idx_submissions_workspace_id", "workspace_id"),
        Index("idx_submissions_code_hash", "code_hash"),
        Index("idx_submissions_created_at", "created_at"),
    )

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
    )
    source_code: Mapped[str] = mapped_column(Text, nullable=False)
    code_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    line_count: Mapped[int] = mapped_column(Integer, nullable=False)
    byte_size: Mapped[int] = mapped_column(Integer, nullable=False)
    language_version: Mapped[str] = mapped_column(String(32), nullable=False, default="Python 3.10+")

    # Relationships
    workspace: Mapped["Workspace"] = relationship("Workspace", back_populates="submissions")
    analysis_runs: Mapped[List["AnalysisRun"]] = relationship(
        "AnalysisRun",
        back_populates="submission",
        cascade="all, delete-orphan",
    )
    execution_runs: Mapped[List["ExecutionRun"]] = relationship(
        "ExecutionRun",
        back_populates="submission",
        cascade="all, delete-orphan",
    )
    test_suites: Mapped[List["GeneratedTestSuite"]] = relationship(
        "GeneratedTestSuite",
        back_populates="submission",
        cascade="all, delete-orphan",
    )
    patches: Mapped[List["CodePatch"]] = relationship(
        "CodePatch",
        back_populates="submission",
        cascade="all, delete-orphan",
    )
    chat_messages: Mapped[List["ChatMessage"]] = relationship(
        "ChatMessage",
        back_populates="submission",
    )
