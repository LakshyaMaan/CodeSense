import uuid
from decimal import Decimal
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field

class ExecutionRunCreate(BaseModel):
    submission_id: uuid.UUID
    status: str = Field(..., max_length=32)
    exit_code: int
    stdout: str = Field(default="")
    stderr: str = Field(default="")
    duration_ms: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    is_truncated: bool = False
    oom_killed: bool = False
    timed_out: bool = False
    container_id: Optional[str] = None

class ExecutionRunResponse(BaseModel):
    id: uuid.UUID
    submission_id: uuid.UUID
    status: str
    exit_code: int
    stdout: str
    stderr: str
    duration_ms: Decimal
    is_truncated: bool
    oom_killed: bool
    timed_out: bool
    container_id: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
