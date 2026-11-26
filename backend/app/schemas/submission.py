import uuid
import hashlib
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator
from app.core.exceptions import PayloadTooLargeException, LineLimitExceededException

MAX_BYTES = 65536  # 64 KB
MAX_LINES = 1000

class CodeSubmissionCreate(BaseModel):
    workspace_id: Optional[uuid.UUID] = Field(default=None, description="Optional target workspace UUID")
    source_code: str = Field(..., description="Python source code to review or execute")
    language_version: str = Field(default="Python 3.10+", max_length=32)

    @field_validator("source_code")
    @classmethod
    def validate_source_code_bounds(cls, v: str) -> str:
        byte_size = len(v.encode("utf-8"))
        if byte_size > MAX_BYTES:
            raise PayloadTooLargeException(max_bytes=MAX_BYTES, actual_bytes=byte_size)
        
        line_count = len(v.splitlines()) or (1 if v else 0)
        if line_count > MAX_LINES:
            raise LineLimitExceededException(max_lines=MAX_LINES, actual_lines=line_count)
        
        return v

    def compute_metrics(self) -> dict:
        encoded = self.source_code.encode("utf-8")
        return {
            "code_hash": hashlib.sha256(encoded).hexdigest(),
            "byte_size": len(encoded),
            "line_count": len(self.source_code.splitlines()) or (1 if self.source_code else 0),
        }

class CodeSubmissionResponse(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    source_code: str
    code_hash: str
    line_count: int
    byte_size: int
    language_version: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class CodeSubmissionListItem(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    code_hash: str
    line_count: int
    byte_size: int
    snippet: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
