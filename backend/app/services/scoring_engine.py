from decimal import Decimal
from typing import Optional, List, Dict, Any
from dataclasses import dataclass, field

from app.services.analyzers.models import PylintMetrics, RadonMetrics, BanditMetrics


@dataclass
class ComponentScoreDetail:
    score: float
    raw_value: Optional[float]
    base_weight: float
    effective_weight: float
    weighted_contribution: float


@dataclass
class CalculatedQualityScore:
    composite_score: Decimal
    pylint_component: Decimal
    mi_component: Decimal
    cc_component: Decimal
    sec_component: Decimal
    status: str  # 'CALCULATED', 'DEGRADED_PARTIAL', 'UNAVAILABLE_SYNTAX_ERROR'
    pylint_raw_rating: Optional[Decimal]
    mi_raw_score: Optional[Decimal]
    cc_total_penalties: int
    sec_total_deductions: int
    missing_analyzers: List[str]
    weight_breakdown: Dict[str, Any]
    formula_version: str = "1.0.0"
    warning_banner: Optional[str] = None
    components_detail: Dict[str, Any] = field(default_factory=dict)


class QualityScoringEngine:
    """Official CodeSense Deterministic Quality-Scoring Engine.
    Formula: Q = 0.40 * S_pylint + 0.30 * S_mi + 0.15 * S_cc + 0.15 * S_sec
    All components clamped to [0, 100].
    Proportional weight renormalization applied during degraded partial executions.
    The LLM has zero authority over this calculation.
    """

    BASE_WEIGHTS = {
        "pylint": 0.40,
        "mi": 0.30,
        "cc": 0.15,
        "sec": 0.15,
    }

    @staticmethod
    def clamp(value: float, min_val: float = 0.0, max_val: float = 100.0) -> float:
        return max(min_val, min(max_val, value))

    def calculate(
        self,
        syntax_valid: bool,
        pylint_metrics: Optional[PylintMetrics],
        radon_metrics: Optional[RadonMetrics],
        bandit_metrics: Optional[BanditMetrics],
        missing_analyzers: List[str],
    ) -> CalculatedQualityScore:
        # Case 1: Syntax Error -> Scoring unavailable
        if not syntax_valid:
            return CalculatedQualityScore(
                composite_score=Decimal("0.00"),
                pylint_component=Decimal("0.00"),
                mi_component=Decimal("0.00"),
                cc_component=Decimal("0.00"),
                sec_component=Decimal("0.00"),
                status="UNAVAILABLE_SYNTAX_ERROR",
                pylint_raw_rating=None,
                mi_raw_score=None,
                cc_total_penalties=0,
                sec_total_deductions=0,
                missing_analyzers=["AST", "PYLINT", "RADON", "BANDIT"],
                weight_breakdown=self.BASE_WEIGHTS,
                warning_banner="Syntax error detected. Deterministic quality scoring is deferred until syntax is valid.",
                components_detail={},
            )

        # 1. Calculate Component Scores
        # Pylint: S_pylint = clamp(rating * 10, 0, 100)
        pylint_score = 0.0
        pylint_raw = None
        has_pylint = "PYLINT" not in missing_analyzers and pylint_metrics is not None
        if has_pylint:
            pylint_raw = pylint_metrics.global_rating
            pylint_score = self.clamp(pylint_raw * 10.0)

        # Maintainability: S_mi = clamp(raw_mi, 0, 100)
        mi_score = 0.0
        mi_raw = None
        has_mi = "RADON" not in missing_analyzers and radon_metrics is not None
        if has_mi:
            mi_raw = radon_metrics.maintainability_index
            mi_score = self.clamp(mi_raw)

        # Complexity: S_cc = clamp(100 - penalties, 0, 100)
        cc_score = 0.0
        cc_penalties = 0
        has_cc = "RADON" not in missing_analyzers and radon_metrics is not None
        if has_cc:
            cc_penalties = sum(fc.penalty for fc in radon_metrics.function_complexities)
            cc_score = self.clamp(100.0 - cc_penalties)

        # Security: S_sec = clamp(100 - deductions, 0, 100)
        sec_score = 0.0
        sec_deductions = 0
        has_sec = "BANDIT" not in missing_analyzers and bandit_metrics is not None
        if has_sec:
            sec_deductions = bandit_metrics.total_deductions
            sec_score = self.clamp(100.0 - sec_deductions)

        # 2. Renormalize weights for available components
        active_components = {}
        if has_pylint:
            active_components["pylint"] = pylint_score
        if has_mi:
            active_components["mi"] = mi_score
        if has_cc:
            active_components["cc"] = cc_score
        if has_sec:
            active_components["sec"] = sec_score

        if not active_components:
            return CalculatedQualityScore(
                composite_score=Decimal("0.00"),
                pylint_component=Decimal("0.00"),
                mi_component=Decimal("0.00"),
                cc_component=Decimal("0.00"),
                sec_component=Decimal("0.00"),
                status="UNAVAILABLE_SYNTAX_ERROR",
                pylint_raw_rating=None,
                mi_raw_score=None,
                cc_total_penalties=0,
                sec_total_deductions=0,
                missing_analyzers=missing_analyzers,
                weight_breakdown=self.BASE_WEIGHTS,
                warning_banner="All static analyzers were unavailable. Quality score cannot be determined.",
                components_detail={},
            )

        total_base_weight = sum(self.BASE_WEIGHTS[comp] for comp in active_components)
        renormalized_weights = {}
        components_detail = {}
        composite = 0.0

        for comp, score in active_components.items():
            base_w = self.BASE_WEIGHTS[comp]
            effective_w = base_w / total_base_weight
            renormalized_weights[comp] = round(effective_w, 4)
            weighted_contrib = round(score * effective_w, 2)
            composite += score * effective_w

            components_detail[comp] = {
                "score": round(score, 2),
                "base_weight": base_w,
                "effective_weight": round(effective_w, 4),
                "weighted_contribution": weighted_contrib,
            }

        composite_clamped = self.clamp(composite)

        # 3. Determine status and warnings
        is_degraded = len(missing_analyzers) > 0
        status = "DEGRADED_PARTIAL" if is_degraded else "CALCULATED"
        warning_banner = None
        if is_degraded:
            missing_names = ", ".join(missing_analyzers)
            warning_banner = (
                f"Notice: Analyzer(s) [{missing_names}] were unavailable. "
                "Composite score is marked DEGRADED (Partial) and calculated using proportionally renormalized weights."
            )

        return CalculatedQualityScore(
            composite_score=Decimal(str(round(composite_clamped, 2))),
            pylint_component=Decimal(str(round(pylint_score, 2))),
            mi_component=Decimal(str(round(mi_score, 2))),
            cc_component=Decimal(str(round(cc_score, 2))),
            sec_component=Decimal(str(round(sec_score, 2))),
            status=status,
            pylint_raw_rating=Decimal(str(round(pylint_raw, 2))) if pylint_raw is not None else None,
            mi_raw_score=Decimal(str(round(mi_raw, 2))) if mi_raw is not None else None,
            cc_total_penalties=cc_penalties,
            sec_total_deductions=sec_deductions,
            missing_analyzers=missing_analyzers,
            weight_breakdown=renormalized_weights,
            formula_version="1.0.0",
            warning_banner=warning_banner,
            components_detail=components_detail,
        )


scoring_engine = QualityScoringEngine()
