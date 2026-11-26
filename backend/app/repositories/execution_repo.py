import uuid
from typing import Optional, List
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.execution import ExecutionRun
from app.repositories.base import BaseRepository
from app.schemas.execution import ExecutionRunCreate

class ExecutionRepository(BaseRepository[ExecutionRun]):
    def __init__(self, session: AsyncSession):
        super().__init__(ExecutionRun, session)

    async def create_execution(self, data: ExecutionRunCreate) -> ExecutionRun:
        run = ExecutionRun(
            id=uuid.uuid4(),
            submission_id=data.submission_id,
            status=data.status,
            exit_code=data.exit_code,
            stdout=data.stdout,
            stderr=data.stderr,
            duration_ms=data.duration_ms,
            is_truncated=data.is_truncated,
            oom_killed=data.oom_killed,
            timed_out=data.timed_out,
            container_id=data.container_id,
        )
        return await self.create(run)

    async def get_by_submission(self, submission_id: uuid.UUID) -> List[ExecutionRun]:
        stmt = (
            select(ExecutionRun)
            .where(ExecutionRun.submission_id == submission_id)
            .order_by(desc(ExecutionRun.created_at))
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def list_recent(self, limit: int = 50, offset: int = 0) -> List[ExecutionRun]:
        stmt = (
            select(ExecutionRun)
            .order_by(desc(ExecutionRun.created_at))
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
