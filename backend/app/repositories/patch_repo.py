import uuid
from typing import Optional, Sequence
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.patch import CodePatch
from app.repositories.base import BaseRepository


class PatchRepository(BaseRepository[CodePatch]):
    def __init__(self, session: AsyncSession):
        super().__init__(CodePatch, session)

    async def list_by_submission(self, submission_id: uuid.UUID, limit: int = 20) -> Sequence[CodePatch]:
        stmt = (
            select(CodePatch)
            .where(CodePatch.submission_id == submission_id)
            .order_by(desc(CodePatch.created_at))
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def get_latest_by_submission(self, submission_id: uuid.UUID) -> Optional[CodePatch]:
        stmt = (
            select(CodePatch)
            .where(CodePatch.submission_id == submission_id)
            .order_by(desc(CodePatch.created_at))
            .limit(1)
        )
        result = await self.session.execute(stmt)
        return result.scalars().first()
