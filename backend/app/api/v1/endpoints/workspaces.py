from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db_session
from app.repositories.workspace_repo import WorkspaceRepository
from app.schemas.workspace import WorkspaceCreate, WorkspaceResponse

router = APIRouter(prefix="/workspaces", tags=["Workspaces"])

@router.post("", response_model=WorkspaceResponse, summary="Create Workspace")
async def create_workspace(
    payload: WorkspaceCreate,
    session: AsyncSession = Depends(get_db_session),
):
    import uuid
    repo = WorkspaceRepository(session)
    from app.models.workspace import Workspace
    workspace = Workspace(
        name=payload.name,
        session_token=f"session-{uuid.uuid4().hex[:16]}",
    )
    saved = await repo.create(workspace)
    return saved

@router.get("/default", response_model=WorkspaceResponse, summary="Retrieve Default Workspace")
async def get_default_workspace(
    session: AsyncSession = Depends(get_db_session),
):
    repo = WorkspaceRepository(session)
    workspace = await repo.get_or_create_default()
    return workspace
