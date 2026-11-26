import hashlib
import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import EntityNotFoundException, ValidationException
from app.db.session import get_db_session
from app.models.analysis import AnalysisRun, AnalyzerFinding
from app.models.quality import QualityScore
from app.models.submission import CodeSubmission
from app.repositories.analysis_repo import AnalysisRepository
from app.repositories.quality_repo import QualityRepository
from app.repositories.submission_repo import SubmissionRepository
from app.repositories.workspace_repo import WorkspaceRepository
from app.schemas.analysis import AnalysisRunCreate, AnalysisRunResponse, AnalyzerFindingResponse
from app.schemas.quality import (
    QualityScoreCreate,
    QualityScoreResponse,
    QualityAnalysisRequest,
    QualityAnalysisResponse,
)
from app.services.analyzers.orchestrator import orchestration_service

router = APIRouter(tags=["Analysis & Quality"])


@router.post(
    "/quality",
    response_model=QualityAnalysisResponse,
    status_code=status.HTTP_200_OK,
    summary="Execute comprehensive deterministic quality analysis (AST, Pylint, Radon, Bandit)",
)
@router.post(
    "/analysis/run",
    response_model=QualityAnalysisResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
async def run_quality_analysis(
    payload: QualityAnalysisRequest,
    session: AsyncSession = Depends(get_db_session),
) -> QualityAnalysisResponse:
    sub_repo = SubmissionRepository(session)
    ws_repo = WorkspaceRepository(session)
    analysis_repo = AnalysisRepository(session)
    q_repo = QualityRepository(session)

    submission_id = payload.submission_id
    source_code = payload.source_code

    if submission_id:
        sub = await sub_repo.get_by_id(submission_id)
        if not sub:
            raise EntityNotFoundException("CodeSubmission", submission_id)
        source_code = sub.source_code
    elif source_code is not None:
        code_bytes = source_code.encode("utf-8")
        if len(code_bytes) > 65536:
            raise ValidationException("Source code exceeds maximum allowed size of 64KB (65,536 bytes).")
        lines = source_code.splitlines()
        if len(lines) > 1000:
            raise ValidationException("Source code exceeds maximum allowed line limit of 1,000 lines.")

        ws = await ws_repo.get_or_create_default()
        code_hash = hashlib.sha256(code_bytes).hexdigest()
        new_sub = CodeSubmission(
            id=uuid.uuid4(),
            workspace_id=ws.id,
            source_code=source_code,
            code_hash=code_hash,
            line_count=max(1, len(lines)),
            byte_size=len(code_bytes),
            language_version=payload.language_version or "Python 3.10",
        )
        created_sub = await sub_repo.create(new_sub)
        submission_id = created_sub.id
    else:
        raise ValidationException("Either 'submission_id' or 'source_code' must be provided.")

    # 1. Execute deterministic static analysis
    analysis_res, calculated_score = await orchestration_service.analyze(source_code)
    score_available = calculated_score.status != "UNAVAILABLE_SYNTAX_ERROR"

    # 2. Persist AnalysisRun
    run_id = uuid.uuid4()
    score_display = f"{calculated_score.composite_score}/100" if score_available else "Unavailable (Syntax Error)"
    summary = (
        f"Deterministic static analysis completed ({analysis_res.status}). "
        f"Detected {len(analysis_res.findings)} finding(s). "
        f"Composite Quality Score: {score_display}."
    )
    analysis_run = AnalysisRun(
        id=run_id,
        submission_id=submission_id,
        status="FAILED" if not analysis_res.syntax_valid else ("PARTIAL" if analysis_res.missing_analyzers else "COMPLETED"),
        executive_summary=summary,
        duration_ms=analysis_res.duration_ms,
    )
    saved_run = await analysis_repo.create(analysis_run)

    # 3. Persist AnalyzerFindings
    for f in analysis_res.findings:
        meta = dict(f.raw_metadata or {})
        if f.snippet and "snippet" not in meta:
            meta["snippet"] = f.snippet
        finding = AnalyzerFinding(
            id=uuid.uuid4(),
            analysis_run_id=saved_run.id,
            analyzer_name=f.analyzer_name,
            finding_code=f.finding_code,
            severity=f.severity,
            category=f.category,
            message=f.message,
            line_start=f.line_start,
            line_end=f.line_end,
            col_start=f.col_start,
            col_end=f.col_end,
            raw_metadata=meta,
        )
        await analysis_repo.add_finding(finding)

    # 4. Persist QualityScore (DB enforces 0.00 <= score <= 100.00 constraint)
    score_id = uuid.uuid4()
    quality_score = QualityScore(
        id=score_id,
        analysis_run_id=saved_run.id,
        composite_score=calculated_score.composite_score,
        pylint_component=calculated_score.pylint_component,
        mi_component=calculated_score.mi_component,
        cc_component=calculated_score.cc_component,
        sec_component=calculated_score.sec_component,
        status=calculated_score.status,
        pylint_raw_rating=calculated_score.pylint_raw_rating,
        mi_raw_score=calculated_score.mi_raw_score,
        cc_total_penalties=calculated_score.cc_total_penalties,
        sec_total_deductions=calculated_score.sec_total_deductions,
        missing_analyzers=calculated_score.missing_analyzers,
        weight_breakdown=calculated_score.weight_breakdown,
        formula_version=calculated_score.formula_version,
    )
    saved_qs = await q_repo.create(quality_score)

    # 5. Format response components matching API_CONTRACTS.md
    radon_m = analysis_res.radon_metrics
    bandit_m = analysis_res.bandit_metrics
    wb = calculated_score.weight_breakdown

    components_payload = {
        "ast": analysis_res.ast_details,
        "pylint": {
            "available": "PYLINT" not in calculated_score.missing_analyzers and score_available,
            "score": float(calculated_score.pylint_component) if score_available else None,
            "raw_rating": float(calculated_score.pylint_raw_rating) if calculated_score.pylint_raw_rating is not None else None,
            "weight": wb.get("pylint", 0.0),
            "weighted_contribution": round(float(calculated_score.pylint_component) * wb.get("pylint", 0.0), 2) if score_available else 0.0,
        },
        "maintainability_index": {
            "available": "RADON" not in calculated_score.missing_analyzers and score_available,
            "score": float(calculated_score.mi_component) if score_available else None,
            "raw_score": float(calculated_score.mi_raw_score) if calculated_score.mi_raw_score is not None else None,
            "weight": wb.get("mi", 0.0),
            "weighted_contribution": round(float(calculated_score.mi_component) * wb.get("mi", 0.0), 2) if score_available else 0.0,
            "loc": radon_m.loc if radon_m else 0,
            "sloc": radon_m.sloc if radon_m else 0,
            "comments": radon_m.comments if radon_m else 0,
            "comment_ratio": radon_m.comment_ratio if radon_m else 0.0,
            "halstead": radon_m.halstead if radon_m else {},
        },
        "complexity": {
            "available": "RADON" not in calculated_score.missing_analyzers and score_available,
            "score": float(calculated_score.cc_component) if score_available else None,
            "total_penalties": calculated_score.cc_total_penalties,
            "average_cc": radon_m.cyclomatic_complexity if radon_m else 0.0,
            "max_cc": radon_m.max_complexity if radon_m else 0,
            "max_rank": radon_m.max_rank if radon_m else "A",
            "weight": wb.get("cc", 0.0),
            "weighted_contribution": round(float(calculated_score.cc_component) * wb.get("cc", 0.0), 2) if score_available else 0.0,
            "function_breakdown": [
                {
                    "name": fc.name,
                    "complexity": fc.complexity,
                    "rank": fc.rank,
                    "line_start": fc.line_start,
                    "line_end": fc.line_end,
                    "penalty": fc.penalty,
                }
                for fc in (radon_m.function_complexities if radon_m else [])
            ],
        },
        "security": {
            "available": "BANDIT" not in calculated_score.missing_analyzers and score_available,
            "score": float(calculated_score.sec_component) if score_available else None,
            "total_deductions": calculated_score.sec_total_deductions,
            "weight": wb.get("sec", 0.0),
            "weighted_contribution": round(float(calculated_score.sec_component) * wb.get("sec", 0.0), 2) if score_available else 0.0,
            "issues_detected": len(bandit_m.issues) if bandit_m else 0,
            "issues": [
                {
                    "test_id": iss.test_id,
                    "severity": iss.severity,
                    "confidence": iss.confidence,
                    "issue_text": iss.issue_text,
                    "line_number": iss.line_number,
                    "cwe": iss.cwe,
                    "deduction": iss.deduction,
                }
                for iss in (bandit_m.issues if bandit_m else [])
            ],
        },
    }

    return QualityAnalysisResponse(
        score_id=saved_qs.id,
        analysis_id=saved_run.id,
        submission_id=submission_id,
        composite_score=saved_qs.composite_score if score_available else None,
        score_available=score_available,
        status=saved_qs.status,
        formula_version=saved_qs.formula_version,
        components=components_payload,
        missing_analyzers=saved_qs.missing_analyzers,
        warning_banner=calculated_score.warning_banner,
        findings_count=len(analysis_res.findings),
        duration_ms=saved_run.duration_ms,
    )


@router.post(
    "/review",
    summary="Deterministic Intelligent Code Review (AST, Pylint, Radon, Bandit)",
)
async def review_code(
    payload: QualityAnalysisRequest,
    session: AsyncSession = Depends(get_db_session),
):
    quality_res = await run_quality_analysis(payload, session)
    analysis_repo = AnalysisRepository(session)
    full_run = await analysis_repo.get_with_findings(quality_res.analysis_id)

    findings_list = []
    for f in (full_run.findings if full_run else []):
        meta = f.raw_metadata or {}
        findings_list.append(
            {
                "id": str(f.id),
                "source": f.analyzer_name,
                "severity": "INFORMATIONAL" if f.severity == "INFO" else f.severity,
                "category": f.category,
                "ruleId": f.finding_code,
                "line": f.line_start,
                "endLine": f.line_end,
                "column": f.col_start or 0,
                "message": f.message,
                "snippet": meta.get("snippet"),
                "suggestion": meta.get("remediation"),
                "isDeterministic": True,
            }
        )

    score_val = float(quality_res.composite_score) if quality_res.composite_score is not None else 0.0
    health = (
        "CRITICAL"
        if not quality_res.score_available or score_val < 50
        else ("HEALTHY" if score_val >= 80 else "NEEDS_ATTENTION")
    )

    return {
        "analysis_id": quality_res.analysis_id,
        "submission_id": quality_res.submission_id,
        "composite_score": quality_res.composite_score,
        "score_available": quality_res.score_available,
        "status": quality_res.status,
        "executive_summary": full_run.executive_summary if full_run else "",
        "overallHealth": health,
        "deterministicScore": score_val,
        "issues": findings_list,
        "aiRecommendations": [],
        "missing_analyzers": quality_res.missing_analyzers,
        "warning_banner": quality_res.warning_banner,
    }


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
        id=uuid.uuid4(),
        submission_id=payload.submission_id,
        status=payload.status,
        executive_summary=payload.executive_summary,
        duration_ms=payload.duration_ms,
    )
    repo = AnalysisRepository(session)
    saved_run = await repo.create(analysis_run)

    for finding_in in payload.findings:
        finding = AnalyzerFinding(
            id=uuid.uuid4(),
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


@router.get("/analysis/{analysis_id}/findings", response_model=List[AnalyzerFindingResponse], summary="Get Findings for Analysis Run")
async def get_analysis_findings(
    analysis_id: uuid.UUID,
    session: AsyncSession = Depends(get_db_session),
):
    repo = AnalysisRepository(session)
    run = await repo.get_by_id(analysis_id)
    if not run:
        raise EntityNotFoundException("AnalysisRun", analysis_id)
    return await repo.get_findings_by_analysis(analysis_id)


@router.get("/submissions/{submission_id}/analysis", response_model=List[AnalysisRunResponse], summary="List Analysis Runs for Submission")
async def get_submission_analysis_runs(
    submission_id: uuid.UUID,
    session: AsyncSession = Depends(get_db_session),
):
    repo = AnalysisRepository(session)
    return list(await repo.list_by_submission(submission_id))


@router.get("/submissions/{submission_id}/quality", response_model=Optional[QualityScoreResponse], summary="Get Latest Quality Score for Submission")
async def get_submission_quality_score(
    submission_id: uuid.UUID,
    session: AsyncSession = Depends(get_db_session),
):
    q_repo = QualityRepository(session)
    qs = await q_repo.get_latest_by_submission(submission_id)
    if not qs:
        raise EntityNotFoundException("QualityScore", submission_id)
    return qs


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
        id=uuid.uuid4(),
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
