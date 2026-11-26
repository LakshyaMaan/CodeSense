import uuid
from decimal import Decimal
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, ConfigDict, Field

class QualityScoreBase(BaseModel):
    composite_score: Decimal = Field(..., ge=Decimal("0.00"), le=Decimal("100.00"))
    pylint_component: Decimal = Field(..., ge=Decimal("0.00"), le=Decimal("100.00"))
    mi_component: Decimal = Field(..., ge=Decimal("0.00"), le=Decimal("100.00"))
    cc_component: Decimal = Field(..., ge=Decimal("0.00"), le=Decimal("100.00"))
    sec_component: Decimal = Field(..., ge=Decimal("0.00"), le=Decimal("100.00"))
    status: str = Field(default="CALCULATED", max_length=32)
    pylint_raw_rating: Optional[Decimal] = None
    mi_raw_score: Optional[Decimal] = None
    cc_total_penalties: int = Field(default=0, ge=0)
    sec_total_deductions: int = Field(default=0, ge=0)
    missing_analyzers: List[str] = Field(default_factory=list)
    weight_breakdown: Dict[str, Any] = Field(
        default_factory=lambda: {"pylint": 0.35, "mi": 0.25, "cc": 0.20, "sec": 0.20}
    )
    formula_version: str = Field(default="1.0.0", max_length=16)

class QualityScoreCreate(QualityScoreBase):
    analysis_run_id: uuid.UUID

class QualityScoreResponse(QualityScoreBase):
    id: uuid.UUID
    analysis_run_id: uuid.UUID
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class QualityAnalysisRequest(BaseModel):
    submission_id: Optional[uuid.UUID] = None
    source_code: Optional[str] = None
    language_version: Optional[str] = "Python 3.10"


class QualityAnalysisResponse(BaseModel):
    score_id: uuid.UUID
    analysis_id: uuid.UUID
    submission_id: uuid.UUID
    composite_score: Optional[Decimal] = None
    score_available: bool = True
    status: str
    formula_version: str = "1.0.0"
    components: Dict[str, Any]
    missing_analyzers: List[str]
    warning_banner: Optional[str] = None
    findings_count: int = 0
    duration_ms: Decimal = Decimal("0.00")
