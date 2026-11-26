import uuid
from typing import List
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db_session
from app.repositories.submission_repo import SubmissionRepository
from app.repositories.workspace_repo import WorkspaceRepository
from app.models.submission import CodeSubmission
from app.models.analysis import AnalysisRun, AnalyzerFinding
from app.models.execution import ExecutionRun
from app.models.quality import QualityScore
from app.schemas.submission import (
    CodeSubmissionCreate,
    CodeSubmissionResponse,
    CodeSubmissionListItem,
)
from app.core.exceptions import EntityNotFoundException

router = APIRouter(tags=["Code Submissions"])


@router.post("/submissions", response_model=CodeSubmissionResponse, status_code=201, summary="Submit Code Snapshot")
async def create_submission(
    payload: CodeSubmissionCreate,
    session: AsyncSession = Depends(get_db_session),
):
    workspace_repo = WorkspaceRepository(session)
    if payload.workspace_id is not None:
        target_workspace = await workspace_repo.get_by_id(payload.workspace_id)
        if not target_workspace:
            raise EntityNotFoundException("Workspace", payload.workspace_id)
    else:
        target_workspace = await workspace_repo.get_or_create_default()

    metrics = payload.compute_metrics()
    submission = CodeSubmission(
        workspace_id=target_workspace.id,
        source_code=payload.source_code,
        code_hash=metrics["code_hash"],
        line_count=metrics["line_count"],
        byte_size=metrics["byte_size"],
        language_version=payload.language_version,
    )

    repo = SubmissionRepository(session)
    saved = await repo.create(submission)
    return saved

@router.get("/submissions", response_model=List[CodeSubmissionListItem], summary="List Submission History")
async def list_submissions(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    session: AsyncSession = Depends(get_db_session),
):
    workspace_repo = WorkspaceRepository(session)
    default_workspace = await workspace_repo.get_or_create_default()

    repo = SubmissionRepository(session)
    submissions = await repo.list_by_workspace(default_workspace.id, offset=offset, limit=limit)

    return [
        CodeSubmissionListItem(
            id=s.id,
            workspace_id=s.workspace_id,
            code_hash=s.code_hash,
            line_count=s.line_count,
            byte_size=s.byte_size,
            snippet=s.source_code[:80].replace("\n", " "),
            created_at=s.created_at,
        )
        for s in submissions
    ]


@router.get("/history/submissions", summary="List Enriched Submission & Analysis History")
async def list_enriched_submission_history(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=30, ge=1, le=100),
    session: AsyncSession = Depends(get_db_session),
):
    workspace_repo = WorkspaceRepository(session)
    default_workspace = await workspace_repo.get_or_create_default()
    repo = SubmissionRepository(session)
    submissions = await repo.list_by_workspace(default_workspace.id, offset=offset, limit=limit)

    enriched = []
    for sub in submissions:
        exec_res = await session.execute(
            select(ExecutionRun)
            .where(ExecutionRun.submission_id == sub.id)
            .order_by(desc(ExecutionRun.created_at))
            .limit(1)
        )
        latest_exec = exec_res.scalars().first()

        analysis_res = await session.execute(
            select(AnalysisRun)
            .where(AnalysisRun.submission_id == sub.id)
            .order_by(desc(AnalysisRun.created_at))
            .limit(1)
        )
        latest_analysis = analysis_res.scalars().first()

        quality_score_val = None
        issues_count = 0
        if latest_analysis is not None:
            q_res = await session.execute(
                select(QualityScore).where(QualityScore.analysis_run_id == latest_analysis.id).limit(1)
            )
            qs = q_res.scalars().first()
            if qs is not None:
                quality_score_val = float(qs.composite_score)

            f_res = await session.execute(
                select(AnalyzerFinding).where(AnalyzerFinding.analysis_run_id == latest_analysis.id)
            )
            issues_count = len(f_res.scalars().all())

        enriched.append({
            "id": str(sub.id),
            "session_id": str(sub.workspace_id),
            "timestamp": sub.created_at.isoformat() if sub.created_at else "",
            "code_snippet": sub.source_code[:80].replace("\n", " "),
            "full_code": sub.source_code,
            "line_count": sub.line_count,
            "quality_score": quality_score_val,
            "execution_status": latest_exec.status if latest_exec else "NOT_RUN",
            "issues_count": issues_count,
            "duration_ms": float(latest_exec.duration_ms) if latest_exec else 0.0,
        })
    return enriched


@router.get("/submissions/{submission_id}", response_model=CodeSubmissionResponse, summary="Get Submission Detail")
async def get_submission(
    submission_id: uuid.UUID,
    session: AsyncSession = Depends(get_db_session),
):
    repo = SubmissionRepository(session)
    submission = await repo.get_by_id(submission_id)
    if not submission:
        raise EntityNotFoundException("CodeSubmission", submission_id)
    return submission
