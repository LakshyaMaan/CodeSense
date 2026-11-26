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
