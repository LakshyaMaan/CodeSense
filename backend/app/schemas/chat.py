import uuid
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, ConfigDict, Field

class ChatMessageCreate(BaseModel):
    role: str = Field(..., pattern="^(USER|ASSISTANT|SYSTEM)$")
    content: str = Field(..., min_length=1)
    submission_id: Optional[uuid.UUID] = None
    context_snapshot: Dict[str, Any] = Field(default_factory=dict)
    token_count: int = Field(default=0, ge=0)

class ChatMessageResponse(BaseModel):
    id: uuid.UUID
    conversation_id: uuid.UUID
    submission_id: Optional[uuid.UUID] = None
    role: str
    content: str
    context_snapshot: Dict[str, Any]
    token_count: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class AIConversationCreate(BaseModel):
    workspace_id: uuid.UUID
    title: str = Field(default="Code Exploration Session", max_length=255)

class AIConversationResponse(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    title: str
    created_at: datetime
    updated_at: datetime
    messages: List[ChatMessageResponse] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)
