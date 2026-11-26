import uuid
from typing import List, TYPE_CHECKING
from sqlalchemy import String, Text, Integer, Boolean, CheckConstraint, ForeignKey, Index
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base, UUIDPrimaryKeyMixin, TimestampMixin

if TYPE_CHECKING:
    from app.models.submission import CodeSubmission
    from app.models.test_suite import GeneratedTestSuite


class CodePatch(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "code_patches"
    __table_args__ = (
        CheckConstraint(
            "status IN ('DRAFT', 'SYNTAX_VALIDATED', 'VERIFIED', 'REJECTED')",
            name="chk_code_patches_status",
        ),
        Index("idx_patches_submission", "submission_id"),
        Index("idx_patches_status", "status"),
    )

    submission_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("code_submissions.id", ondelete="CASCADE"),
        nullable=False,
    )
    root_cause: Mapped[str] = mapped_column(Text, nullable=False)
    fix_explanation: Mapped[str] = mapped_column(Text, nullable=False)
    patched_code: Mapped[str] = mapped_column(Text, nullable=False)
    unified_diff: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="SYNTAX_VALIDATED")
    ast_validated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    # Relationships
    submission: Mapped["CodeSubmission"] = relationship("CodeSubmission", back_populates="patches")
    verification_runs: Mapped[List["PatchVerificationRun"]] = relationship(
        "PatchVerificationRun",
        back_populates="patch",
        cascade="all, delete-orphan",
    )


class PatchVerificationRun(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "patch_verification_runs"
    __table_args__ = (
        Index("idx_patch_verification_patch", "patch_id"),
        Index("idx_patch_verification_suite", "test_suite_id"),
    )

    patch_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("code_patches.id", ondelete="CASCADE"),
        nullable=False,
    )
    test_suite_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("generated_test_suites.id", ondelete="CASCADE"),
        nullable=False,
    )
    pre_passed_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    pre_failed_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    post_passed_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    post_failed_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    regressions_observed: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    disclaimer_acknowledged: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    verification_details: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)

    # Relationships
    patch: Mapped["CodePatch"] = relationship("CodePatch", back_populates="verification_runs")
    test_suite: Mapped["GeneratedTestSuite"] = relationship("GeneratedTestSuite", back_populates="verification_runs")
