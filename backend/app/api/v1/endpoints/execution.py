import hashlib
import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ResourceNotFoundException, ValidationException
from app.db.session import get_db_session
from app.models.submission import CodeSubmission
from app.repositories.execution_repo import ExecutionRepository
from app.repositories.submission_repo import SubmissionRepository
from app.repositories.workspace_repo import WorkspaceRepository
from app.schemas.execution import ExecutionRequest, ExecutionRunCreate, ExecutionRunResponse
from app.services.docker_runner import execution_service

router = APIRouter(tags=["execution"])


@router.post(
    "/execute",
    response_model=ExecutionRunResponse,
    status_code=status.HTTP_200_OK,
    summary="Execute Python code in isolated Docker container",
)
@router.post(
    "/execution/run",
    response_model=ExecutionRunResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
async def execute_code(
    payload: ExecutionRequest,
    db: AsyncSession = Depends(get_db_session),
) -> ExecutionRunResponse:
    sub_repo = SubmissionRepository(db)
    exec_repo = ExecutionRepository(db)
    ws_repo = WorkspaceRepository(db)

    submission_id = payload.submission_id
    source_code = payload.source_code

    if submission_id:
        sub = await sub_repo.get_by_id(submission_id)
        if not sub:
            raise ResourceNotFoundException(f"Code submission '{submission_id}' not found.")
        source_code = sub.source_code
    elif source_code is not None:
        # Validate inline payload
        code_bytes = source_code.encode("utf-8")
        if len(code_bytes) > 65536:
            raise ValidationException("Source code exceeds maximum allowed size of 64KB (65,536 bytes).")
        lines = source_code.splitlines()
        if len(lines) > 1000:
            raise ValidationException("Source code exceeds maximum allowed line limit of 1,000 lines.")

        # Persist submission automatically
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

    # Execute inside isolated container
    exec_res = await execution_service.execute_code(
        source_code=source_code,
        stdin_data=payload.stdin_data or "",
        timeout_seconds=payload.timeout_seconds,
        memory_limit=payload.memory_limit,
    )

    # Persist execution run outcome
    run_create = ExecutionRunCreate(
        submission_id=submission_id,
        status=exec_res.status,
        exit_code=exec_res.exit_code,
        stdout=exec_res.stdout,
        stderr=exec_res.stderr,
        duration_ms=exec_res.duration_ms,
        is_truncated=exec_res.is_truncated,
        oom_killed=exec_res.oom_killed,
        timed_out=exec_res.timed_out,
        container_id=exec_res.container_id,
    )
    saved_run = await exec_repo.create_execution(run_create)

    return ExecutionRunResponse(
        id=saved_run.id,
        execution_id=saved_run.id,
        submission_id=saved_run.submission_id,
        status=saved_run.status,
        exit_code=saved_run.exit_code,
        stdout=saved_run.stdout,
        stderr=saved_run.stderr,
        duration_ms=saved_run.duration_ms,
        is_truncated=saved_run.is_truncated,
        oom_killed=saved_run.oom_killed,
        timed_out=saved_run.timed_out,
        container_id=saved_run.container_id,
        created_at=saved_run.created_at,
    )


@router.get(
    "/execution/history",
    response_model=List[ExecutionRunResponse],
    status_code=status.HTTP_200_OK,
    summary="List recent execution runs",
)
async def list_execution_history(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db_session),
) -> List[ExecutionRunResponse]:
    exec_repo = ExecutionRepository(db)
    runs = await exec_repo.list_recent(limit=limit, offset=offset)
    return [
        ExecutionRunResponse(
            id=r.id,
            execution_id=r.id,
            submission_id=r.submission_id,
            status=r.status,
            exit_code=r.exit_code,
            stdout=r.stdout,
            stderr=r.stderr,
            duration_ms=r.duration_ms,
            is_truncated=r.is_truncated,
            oom_killed=r.oom_killed,
            timed_out=r.timed_out,
            container_id=r.container_id,
            created_at=r.created_at,
        )
        for r in runs
    ]


@router.get(
    "/execution/{id}",
    response_model=ExecutionRunResponse,
    status_code=status.HTTP_200_OK,
    summary="Get execution run details by ID",
)
async def get_execution_run(
    id: uuid.UUID,
    db: AsyncSession = Depends(get_db_session),
) -> ExecutionRunResponse:
    exec_repo = ExecutionRepository(db)
    run = await exec_repo.get_by_id(id)
    if not run:
        raise ResourceNotFoundException(f"Execution run '{id}' not found.")
    return ExecutionRunResponse(
        id=run.id,
        execution_id=run.id,
        submission_id=run.submission_id,
        status=run.status,
        exit_code=run.exit_code,
        stdout=run.stdout,
        stderr=run.stderr,
        duration_ms=run.duration_ms,
        is_truncated=run.is_truncated,
        oom_killed=run.oom_killed,
        timed_out=run.timed_out,
        container_id=run.container_id,
        created_at=run.created_at,
    )


@router.get(
    "/submissions/{submission_id}/executions",
    response_model=List[ExecutionRunResponse],
    status_code=status.HTTP_200_OK,
    summary="List execution runs for a submission",
)
async def get_submission_executions(
    submission_id: uuid.UUID,
    db: AsyncSession = Depends(get_db_session),
) -> List[ExecutionRunResponse]:
    exec_repo = ExecutionRepository(db)
    runs = await exec_repo.get_by_submission(submission_id)
    return [
        ExecutionRunResponse(
            id=r.id,
            execution_id=r.id,
            submission_id=r.submission_id,
            status=r.status,
            exit_code=r.exit_code,
            stdout=r.stdout,
            stderr=r.stderr,
            duration_ms=r.duration_ms,
            is_truncated=r.is_truncated,
            oom_killed=r.oom_killed,
            timed_out=r.timed_out,
            container_id=r.container_id,
            created_at=r.created_at,
        )
        for r in runs
    ]
