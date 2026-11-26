import uuid
from decimal import Decimal
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field

class ExecutionRequest(BaseModel):
    submission_id: Optional[uuid.UUID] = None
    source_code: Optional[str] = None
    language_version: Optional[str] = "Python 3.10"
    stdin_data: Optional[str] = Field(default="", max_length=16384)
    timeout_seconds: Optional[float] = Field(default=5.0, ge=0.5, le=10.0)
    memory_limit: Optional[str] = "256m"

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
    execution_id: Optional[uuid.UUID] = None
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
