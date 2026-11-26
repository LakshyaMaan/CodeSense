import uuid
from typing import List, Optional, TYPE_CHECKING
from decimal import Decimal
from sqlalchemy import String, Text, Numeric, Integer, CheckConstraint, ForeignKey, Index
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base, UUIDPrimaryKeyMixin, TimestampMixin

if TYPE_CHECKING:
    from app.models.submission import CodeSubmission
    from app.models.quality import QualityScore


class AnalysisRun(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "analysis_runs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING', 'RUNNING', 'COMPLETED', 'FAILED', 'PARTIAL')",
            name="chk_analysis_runs_status",
        ),
        Index("idx_analysis_runs_submission", "submission_id"),
        Index("idx_analysis_runs_status", "status"),
    )

    submission_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("code_submissions.id", ondelete="CASCADE"),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="PENDING")
    executive_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    duration_ms: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))

    # Relationships
    submission: Mapped["CodeSubmission"] = relationship("CodeSubmission", back_populates="analysis_runs")
    findings: Mapped[List["AnalyzerFinding"]] = relationship(
        "AnalyzerFinding",
        back_populates="analysis_run",
        cascade="all, delete-orphan",
    )
    quality_score: Mapped[Optional["QualityScore"]] = relationship(
        "QualityScore",
        back_populates="analysis_run",
        uselist=False,
        cascade="all, delete-orphan",
    )


class AnalyzerFinding(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "analyzer_findings"
    __table_args__ = (
        CheckConstraint("analyzer_name IN ('AST', 'PYLINT', 'RADON', 'BANDIT')", name="chk_findings_analyzer"),
        CheckConstraint("severity IN ('INFO', 'LOW', 'MEDIUM', 'HIGH', 'CRITICAL')", name="chk_findings_severity"),
        CheckConstraint("category IN ('SYNTAX', 'STYLE', 'COMPLEXITY', 'SECURITY', 'MAINTAINABILITY')", name="chk_findings_category"),
        CheckConstraint("line_start >= 1", name="chk_findings_line_start"),
        CheckConstraint("line_end >= line_start", name="chk_findings_line_end"),
        Index("idx_findings_analysis_run_id", "analysis_run_id"),
        Index("idx_findings_analyzer_name", "analyzer_name"),
        Index("idx_findings_severity", "severity"),
    )

    analysis_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("analysis_runs.id", ondelete="CASCADE"),
        nullable=False,
    )
    analyzer_name: Mapped[str] = mapped_column(String(32), nullable=False)
    finding_code: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    line_start: Mapped[int] = mapped_column(Integer, nullable=False)
    line_end: Mapped[int] = mapped_column(Integer, nullable=False)
    col_start: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    col_end: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    raw_metadata: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)

    # Relationships
    analysis_run: Mapped["AnalysisRun"] = relationship("AnalysisRun", back_populates="findings")
