import uuid
from decimal import Decimal
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, ConfigDict, Field

class AnalyzerFindingBase(BaseModel):
    analyzer_name: str = Field(..., max_length=32)
    finding_code: str = Field(..., max_length=64)
    severity: str = Field(..., max_length=16)
    category: str = Field(..., max_length=32)
    message: str
    line_start: int = Field(..., ge=1)
    line_end: int = Field(..., ge=1)
    col_start: Optional[int] = Field(default=None, ge=0)
    col_end: Optional[int] = Field(default=None, ge=0)
    raw_metadata: Dict[str, Any] = Field(default_factory=dict)

class AnalyzerFindingCreate(AnalyzerFindingBase):
    pass

class AnalyzerFindingResponse(AnalyzerFindingBase):
    id: uuid.UUID
    analysis_run_id: uuid.UUID
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class AnalysisRunCreate(BaseModel):
    submission_id: uuid.UUID
    status: str = Field(default="COMPLETED", max_length=32)
    executive_summary: Optional[str] = None
    duration_ms: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    findings: List[AnalyzerFindingCreate] = Field(default_factory=list)

class AnalysisRunResponse(BaseModel):
    id: uuid.UUID
    submission_id: uuid.UUID
    status: str
    executive_summary: Optional[str] = None
    duration_ms: Decimal
    created_at: datetime
    findings: List[AnalyzerFindingResponse] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)
