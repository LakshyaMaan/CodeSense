import uuid
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field

class WorkspaceBase(BaseModel):
    name: str = Field(default="Default Workspace", max_length=255)

class WorkspaceCreate(WorkspaceBase):
    pass

class WorkspaceResponse(WorkspaceBase):
    id: uuid.UUID
    session_token: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
