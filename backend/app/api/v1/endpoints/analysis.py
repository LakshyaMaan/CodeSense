import uuid
from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db_session
from app.repositories.analysis_repo import AnalysisRepository
from app.repositories.quality_repo import QualityRepository
from app.repositories.submission_repo import SubmissionRepository
from app.models.analysis import AnalysisRun, AnalyzerFinding
from app.models.quality import QualityScore
from app.schemas.analysis import AnalysisRunCreate, AnalysisRunResponse
from app.schemas.quality import QualityScoreCreate, QualityScoreResponse
from app.core.exceptions import EntityNotFoundException

router = APIRouter(tags=["Analysis & Quality"])

@router.post("/analysis", response_model=AnalysisRunResponse, status_code=201, summary="Save Analysis Run")
async def create_analysis_run(
    payload: AnalysisRunCreate,
    session: AsyncSession = Depends(get_db_session),
):
    sub_repo = SubmissionRepository(session)
    submission = await sub_repo.get_by_id(payload.submission_id)
    if not submission:
        raise EntityNotFoundException("CodeSubmission", payload.submission_id)

    analysis_run = AnalysisRun(
        submission_id=payload.submission_id,
        status=payload.status,
        executive_summary=payload.executive_summary,
        duration_ms=payload.duration_ms,
    )
    repo = AnalysisRepository(session)
    saved_run = await repo.create(analysis_run)

    for finding_in in payload.findings:
        finding = AnalyzerFinding(
            analysis_run_id=saved_run.id,
            analyzer_name=finding_in.analyzer_name,
            finding_code=finding_in.finding_code,
            severity=finding_in.severity,
            category=finding_in.category,
            message=finding_in.message,
            line_start=finding_in.line_start,
            line_end=finding_in.line_end,
            col_start=finding_in.col_start,
            col_end=finding_in.col_end,
            raw_metadata=finding_in.raw_metadata,
        )
        await repo.add_finding(finding)

    full_run = await repo.get_with_findings(saved_run.id)
    return full_run

@router.get("/analysis/{analysis_id}", response_model=AnalysisRunResponse, summary="Get Analysis Run Detail")
async def get_analysis_run(
    analysis_id: uuid.UUID,
    session: AsyncSession = Depends(get_db_session),
):
    repo = AnalysisRepository(session)
    run = await repo.get_with_findings(analysis_id)
    if not run:
        raise EntityNotFoundException("AnalysisRun", analysis_id)
    return run

@router.post("/submissions/{submission_id}/quality", response_model=QualityScoreResponse, status_code=201, summary="Persist Quality Score")
async def persist_quality_score(
    submission_id: uuid.UUID,
    payload: QualityScoreCreate,
    session: AsyncSession = Depends(get_db_session),
):
    analysis_repo = AnalysisRepository(session)
    analysis_run = await analysis_repo.get_by_id(payload.analysis_run_id)
    if not analysis_run:
        raise EntityNotFoundException("AnalysisRun", payload.analysis_run_id)

    quality_score = QualityScore(
        analysis_run_id=payload.analysis_run_id,
        composite_score=payload.composite_score,
        pylint_component=payload.pylint_component,
        mi_component=payload.mi_component,
        cc_component=payload.cc_component,
        sec_component=payload.sec_component,
        status=payload.status,
        pylint_raw_rating=payload.pylint_raw_rating,
        mi_raw_score=payload.mi_raw_score,
        cc_total_penalties=payload.cc_total_penalties,
        sec_total_deductions=payload.sec_total_deductions,
        missing_analyzers=payload.missing_analyzers,
        weight_breakdown=payload.weight_breakdown,
        formula_version=payload.formula_version,
    )
    q_repo = QualityRepository(session)
    saved_qs = await q_repo.create(quality_score)
    return saved_qs
