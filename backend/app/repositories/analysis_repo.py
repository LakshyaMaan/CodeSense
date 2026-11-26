import uuid
from typing import Optional, Sequence, List
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from app.repositories.base import BaseRepository
from app.models.analysis import AnalysisRun, AnalyzerFinding

class AnalysisRepository(BaseRepository[AnalysisRun]):
    def __init__(self, session: AsyncSession):
        super().__init__(AnalysisRun, session)

    async def get_with_findings(self, run_id: uuid.UUID) -> Optional[AnalysisRun]:
        stmt = (
            select(AnalysisRun)
            .where(AnalysisRun.id == run_id)
            .options(selectinload(AnalysisRun.findings), selectinload(AnalysisRun.quality_score))
            .execution_options(populate_existing=True)
        )
        result = await self.session.execute(stmt)
        return result.scalars().first()

    async def list_by_submission(self, submission_id: uuid.UUID) -> Sequence[AnalysisRun]:
        stmt = (
            select(AnalysisRun)
            .where(AnalysisRun.submission_id == submission_id)
            .options(selectinload(AnalysisRun.findings), selectinload(AnalysisRun.quality_score))
            .order_by(AnalysisRun.created_at.desc())
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def add_finding(self, finding: AnalyzerFinding) -> AnalyzerFinding:
        self.session.add(finding)
        await self.session.flush()
        return finding

    async def get_findings_by_analysis(self, analysis_id: uuid.UUID) -> List[AnalyzerFinding]:
        stmt = (
            select(AnalyzerFinding)
            .where(AnalyzerFinding.analysis_run_id == analysis_id)
            .order_by(AnalyzerFinding.line_start.asc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
