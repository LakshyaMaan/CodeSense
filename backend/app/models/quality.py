import uuid
from typing import Optional, TYPE_CHECKING
from decimal import Decimal
from sqlalchemy import String, Numeric, Integer, CheckConstraint, ForeignKey, Index
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base, UUIDPrimaryKeyMixin, TimestampMixin

if TYPE_CHECKING:
    from app.models.analysis import AnalysisRun


class QualityScore(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "quality_scores"
    __table_args__ = (
        CheckConstraint("composite_score >= 0.00 AND composite_score <= 100.00", name="chk_qs_composite_range"),
        CheckConstraint("pylint_component >= 0.00 AND pylint_component <= 100.00", name="chk_qs_pylint_range"),
        CheckConstraint("mi_component >= 0.00 AND mi_component <= 100.00", name="chk_qs_mi_range"),
        CheckConstraint("cc_component >= 0.00 AND cc_component <= 100.00", name="chk_qs_cc_range"),
        CheckConstraint("sec_component >= 0.00 AND sec_component <= 100.00", name="chk_qs_sec_range"),
        CheckConstraint("status IN ('CALCULATED', 'DEGRADED_PARTIAL', 'UNAVAILABLE_SYNTAX_ERROR')", name="chk_qs_status"),
        Index("idx_quality_scores_run", "analysis_run_id"),
        Index("idx_quality_scores_status", "status"),
        Index("idx_quality_scores_composite", "composite_score"),
    )

    analysis_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("analysis_runs.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    composite_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    pylint_component: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    mi_component: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    cc_component: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    sec_component: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="CALCULATED")

    pylint_raw_rating: Mapped[Optional[Decimal]] = mapped_column(Numeric(4, 2), nullable=True)
    mi_raw_score: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 2), nullable=True)
    cc_total_penalties: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    sec_total_deductions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    missing_analyzers: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    weight_breakdown: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=lambda: {"pylint": 0.35, "mi": 0.25, "cc": 0.20, "sec": 0.20},
    )
    formula_version: Mapped[str] = mapped_column(String(16), nullable=False, default="1.0.0")

    # Relationships
    analysis_run: Mapped["AnalysisRun"] = relationship("AnalysisRun", back_populates="quality_score")
