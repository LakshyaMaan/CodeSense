import uuid
from typing import List, Optional, TYPE_CHECKING
from decimal import Decimal
from sqlalchemy import String, Text, Integer, Numeric, Boolean, CheckConstraint, ForeignKey, Index
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base, UUIDPrimaryKeyMixin, TimestampMixin

if TYPE_CHECKING:
    from app.models.submission import CodeSubmission
    from app.models.execution import ExecutionRun
    from app.models.patch import PatchVerificationRun


class GeneratedTestSuite(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "generated_test_suites"
    __table_args__ = (
        CheckConstraint("test_count >= 1", name="chk_test_suites_count"),
        CheckConstraint(
            "grounding_source IN ('DOCSTRING', 'TYPE_HINTS', 'EXAMPLES', 'USER_CONSTRAINTS', 'INFERRED_UNVERIFIED')",
            name="chk_test_suites_grounding",
        ),
        Index("idx_test_suites_submission", "submission_id"),
        Index("idx_test_suites_grounding", "grounding_source"),
    )

    submission_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("code_submissions.id", ondelete="CASCADE"),
        nullable=False,
    )
    suite_code: Mapped[str] = mapped_column(Text, nullable=False)
    test_count: Mapped[int] = mapped_column(Integer, nullable=False)
    partition_distribution: Mapped[dict] = mapped_column(JSONB, nullable=False)
    grounding_source: Mapped[str] = mapped_column(String(64), nullable=False)
    is_user_confirmed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    validation_status: Mapped[str] = mapped_column(String(32), nullable=False, default="VALID")
    suite_metadata: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)

    # Relationships
    submission: Mapped["CodeSubmission"] = relationship("CodeSubmission", back_populates="test_suites")
    results: Mapped[List["TestResult"]] = relationship(
        "TestResult",
        back_populates="test_suite",
        cascade="all, delete-orphan",
    )
    verification_runs: Mapped[List["PatchVerificationRun"]] = relationship(
        "PatchVerificationRun",
        back_populates="test_suite",
        cascade="all, delete-orphan",
    )


class TestResult(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __test__ = False
    __tablename__ = "test_results"
    __table_args__ = (
        CheckConstraint(
            "partition_name IN ('NORMAL', 'BOUNDARY', 'INVALID', 'EMPTY', 'SCALE')",
            name="chk_test_results_partition",
        ),
        CheckConstraint(
            "status IN ('PASSED', 'FAILED', 'ERROR', 'SKIPPED', 'TIMEOUT')",
            name="chk_test_results_status",
        ),
        Index("idx_test_results_suite", "test_suite_id"),
        Index("idx_test_results_status", "status"),
    )

    test_suite_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("generated_test_suites.id", ondelete="CASCADE"),
        nullable=False,
    )
    execution_run_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("execution_runs.id", ondelete="SET NULL"),
        nullable=True,
    )
    test_name: Mapped[str] = mapped_column(String(255), nullable=False)
    partition_name: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    assertion_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    duration_ms: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False, default=Decimal("0.00"))
    assertion_provenance: Mapped[str] = mapped_column(String(32), nullable=False, default="DOCUMENTED")
    is_inferred: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_user_confirmed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    expected_value: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    actual_value: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    source_line: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    traceback: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    test_suite: Mapped["GeneratedTestSuite"] = relationship("GeneratedTestSuite", back_populates="results")
    execution_run: Mapped[Optional["ExecutionRun"]] = relationship("ExecutionRun", back_populates="test_results")
