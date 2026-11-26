import uuid
from typing import Optional, Sequence
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.repositories.base import BaseRepository
from app.models.submission import CodeSubmission

class SubmissionRepository(BaseRepository[CodeSubmission]):
    def __init__(self, session: AsyncSession):
        super().__init__(CodeSubmission, session)

    async def list_by_workspace(
        self,
        workspace_id: uuid.UUID,
        offset: int = 0,
        limit: int = 50,
    ) -> Sequence[CodeSubmission]:
        stmt = (
            select(CodeSubmission)
            .where(CodeSubmission.workspace_id == workspace_id)
            .order_by(CodeSubmission.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def get_by_hash(self, workspace_id: uuid.UUID, code_hash: str) -> Optional[CodeSubmission]:
        stmt = (
            select(CodeSubmission)
            .where(
                CodeSubmission.workspace_id == workspace_id,
                CodeSubmission.code_hash == code_hash,
            )
            .order_by(CodeSubmission.created_at.desc())
        )
        result = await self.session.execute(stmt)
        return result.scalars().first()
