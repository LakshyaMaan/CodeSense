import uuid
from typing import Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.repositories.base import BaseRepository
from app.models.quality import QualityScore

class QualityRepository(BaseRepository[QualityScore]):
    def __init__(self, session: AsyncSession):
        super().__init__(QualityScore, session)

    async def get_by_analysis_run(self, analysis_run_id: uuid.UUID) -> Optional[QualityScore]:
        stmt = select(QualityScore).where(QualityScore.analysis_run_id == analysis_run_id)
        result = await self.session.execute(stmt)
        return result.scalars().first()
