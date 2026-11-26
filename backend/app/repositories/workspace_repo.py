import uuid
from typing import Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.repositories.base import BaseRepository
from app.models.workspace import Workspace

DEFAULT_WORKSPACE_SESSION = "local-single-user-session-2026"

class WorkspaceRepository(BaseRepository[Workspace]):
    def __init__(self, session: AsyncSession):
        super().__init__(Workspace, session)

    async def get_by_session_token(self, token: str) -> Optional[Workspace]:
        stmt = select(Workspace).where(Workspace.session_token == token)
        result = await self.session.execute(stmt)
        return result.scalars().first()

    async def get_or_create_default(self) -> Workspace:
        workspace = await self.get_by_session_token(DEFAULT_WORKSPACE_SESSION)
        if not workspace:
            workspace = Workspace(
                name="Default Local Workspace",
                session_token=DEFAULT_WORKSPACE_SESSION,
            )
            self.session.add(workspace)
            await self.session.flush()
        return workspace
