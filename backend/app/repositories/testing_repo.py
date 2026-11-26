import uuid
from typing import Optional, Sequence
from sqlalchemy import select, desc, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.test_suite import GeneratedTestSuite, TestResult
from app.models.patch import PatchVerificationRun
from app.repositories.base import BaseRepository


class TestSuiteRepository(BaseRepository[GeneratedTestSuite]):
    def __init__(self, session: AsyncSession):
        super().__init__(GeneratedTestSuite, session)

    async def list_by_submission(
        self, submission_id: uuid.UUID, limit: int = 20
    ) -> Sequence[GeneratedTestSuite]:
        stmt = (
            select(GeneratedTestSuite)
            .where(GeneratedTestSuite.submission_id == submission_id)
            .order_by(desc(GeneratedTestSuite.created_at))
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def get_latest_by_submission(
        self, submission_id: uuid.UUID
    ) -> Optional[GeneratedTestSuite]:
        stmt = (
            select(GeneratedTestSuite)
            .where(GeneratedTestSuite.submission_id == submission_id)
            .order_by(desc(GeneratedTestSuite.created_at))
            .limit(1)
        )
        result = await self.session.execute(stmt)
        return result.scalars().first()


class TestResultRepository(BaseRepository[TestResult]):
    def __init__(self, session: AsyncSession):
        super().__init__(TestResult, session)

    async def list_by_suite(self, test_suite_id: uuid.UUID) -> Sequence[TestResult]:
        stmt = (
            select(TestResult)
            .where(TestResult.test_suite_id == test_suite_id)
            .order_by(desc(TestResult.created_at))
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def list_by_execution(self, execution_run_id: uuid.UUID) -> Sequence[TestResult]:
        stmt = (
            select(TestResult)
            .where(TestResult.execution_run_id == execution_run_id)
            .order_by(TestResult.created_at)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def replace_for_suite(
        self, test_suite_id: uuid.UUID, items: Sequence[TestResult]
    ) -> Sequence[TestResult]:
        await self.session.execute(
            delete(TestResult).where(TestResult.test_suite_id == test_suite_id)
        )
        for item in items:
            self.session.add(item)
        await self.session.flush()
        return items


class PatchVerificationRepository(BaseRepository[PatchVerificationRun]):
    def __init__(self, session: AsyncSession):
        super().__init__(PatchVerificationRun, session)

    async def list_by_patch(
        self, patch_id: uuid.UUID, limit: int = 20
    ) -> Sequence[PatchVerificationRun]:
        stmt = (
            select(PatchVerificationRun)
            .where(PatchVerificationRun.patch_id == patch_id)
            .order_by(desc(PatchVerificationRun.created_at))
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()
