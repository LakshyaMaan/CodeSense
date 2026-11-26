import uuid
from typing import Optional, List, TYPE_CHECKING
from decimal import Decimal
from sqlalchemy import String, Text, Integer, Numeric, Boolean, CheckConstraint, ForeignKey, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base, UUIDPrimaryKeyMixin, TimestampMixin

if TYPE_CHECKING:
    from app.models.submission import CodeSubmission
    from app.models.test_suite import TestResult


class ExecutionRun(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "execution_runs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('SUCCESS', 'RUNTIME_ERROR', 'TIMEOUT', 'OOM', 'UNKNOWN_TERMINATION', 'CONTAINER_FAILURE')",
            name="chk_execution_runs_status",
        ),
        CheckConstraint("duration_ms >= 0.00", name="chk_execution_duration"),
        Index("idx_execution_runs_submission", "submission_id"),
        Index("idx_execution_runs_status", "status"),
    )

    submission_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("code_submissions.id", ondelete="CASCADE"),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    exit_code: Mapped[int] = mapped_column(Integer, nullable=False)
    stdout: Mapped[str] = mapped_column(Text, nullable=False, default="")
    stderr: Mapped[str] = mapped_column(Text, nullable=False, default="")
    duration_ms: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    is_truncated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    oom_killed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    timed_out: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    container_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    # Relationships
    submission: Mapped["CodeSubmission"] = relationship("CodeSubmission", back_populates="execution_runs")
    test_results: Mapped[List["TestResult"]] = relationship("TestResult", back_populates="execution_run")
