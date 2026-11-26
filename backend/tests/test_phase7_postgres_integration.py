import uuid
from decimal import Decimal
from typing import AsyncGenerator
from unittest.mock import patch, AsyncMock

import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy import select, delete
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.db.session import get_db_session
from app.main import app
from app.models.analysis import AnalysisRun, AnalyzerFinding
from app.models.quality import QualityScore
from app.models.submission import CodeSubmission
from app.models.workspace import Workspace


@pytest.fixture
async def pg_env() -> AsyncGenerator[dict, None]:
    """Provides a real PostgreSQL AsyncSession factory (NullPool) and a disposable Workspace.
    Overrides FastAPI get_db_session so requests execute real SQL against PostgreSQL.
    Cleans up ONLY the disposable workspace on teardown without touching other rows.
    """
    pg_engine = create_async_engine(
        settings.DATABASE_URL,
        echo=False,
        poolclass=NullPool,
    )
    session_factory = async_sessionmaker(
        bind=pg_engine,
        class_=AsyncSession,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )

    async def _real_pg_db() -> AsyncGenerator[AsyncSession, None]:
        async with session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise
            finally:
                await session.close()

    # Override autouse InMemoryAsyncSession with real PostgreSQL session
    prev_override = app.dependency_overrides.get(get_db_session)
    app.dependency_overrides[get_db_session] = _real_pg_db

    # Create disposable workspace
    disposable_ws_id = uuid.uuid4()
    async with session_factory() as setup_sess:
        ws = Workspace(
            id=disposable_ws_id,
            name=f"Disposable Test Workspace {disposable_ws_id.hex[:8]}",
            session_token=f"test-pg-session-{disposable_ws_id.hex}",
        )
        setup_sess.add(ws)
        await setup_sess.commit()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://127.0.0.1:8000") as ac:
        yield {
            "client": ac,
            "workspace_id": disposable_ws_id,
            "session_factory": session_factory,
        }

    # Cleanup ONLY the disposable workspace (cascades to its submissions/runs/findings/scores)
    try:
        async with session_factory() as cleanup_sess:
            await cleanup_sess.execute(delete(Workspace).where(Workspace.id == disposable_ws_id))
            await cleanup_sess.commit()
    finally:
        if prev_override is not None:
            app.dependency_overrides[get_db_session] = prev_override
        else:
            app.dependency_overrides.pop(get_db_session, None)
        await pg_engine.dispose()


@pytest.mark.asyncio
async def test_postgres_analysis_findings_quality_persistence_and_retrieval(pg_env):
    client: AsyncClient = pg_env["client"]
    ws_id: uuid.UUID = pg_env["workspace_id"]
    session_factory = pg_env["session_factory"]

    sample_code = '''"""Disposable Postgres integration test module."""
import unused_pkg


def risky_eval(expr: str):
    """Evaluate untrusted expression."""
    try:
        return eval(expr)
    except:
        pass
'''

    # 1. Create submission inside the disposable workspace
    sub_res = await client.post(
        "/api/v1/submissions",
        json={
            "workspace_id": str(ws_id),
            "source_code": sample_code,
            "language_version": "Python 3.10",
        },
        headers={"host": "127.0.0.1:8000"},
    )
    assert sub_res.status_code == 201, sub_res.text
    assert sub_res.json()["workspace_id"] == str(ws_id)
    submission_id = uuid.UUID(sub_res.json()["id"])

    # 2. Run deterministic quality analysis via POST /api/v1/quality
    q_res = await client.post(
        "/api/v1/quality",
        json={"submission_id": str(submission_id)},
        headers={"host": "127.0.0.1:8000"},
    )
    assert q_res.status_code == 200, q_res.text
    q_data = q_res.json()
    analysis_id = uuid.UUID(q_data["analysis_id"])
    score_id = uuid.UUID(q_data["score_id"])

    assert q_data["status"] == "CALCULATED"
    assert q_data["score_available"] is True
    assert q_data["formula_version"] == "1.0.0"

    # 3. Verify direct committed rows in PostgreSQL (fresh session)
    async with session_factory() as verify_sess:
        run_row = (
            await verify_sess.execute(select(AnalysisRun).where(AnalysisRun.id == analysis_id))
        ).scalars().first()
        assert run_row is not None
        assert run_row.submission_id == submission_id
        assert run_row.status == "COMPLETED"
        assert run_row.duration_ms > Decimal("0.00")

        finding_rows = (
            await verify_sess.execute(
                select(AnalyzerFinding).where(AnalyzerFinding.analysis_run_id == analysis_id)
            )
        ).scalars().all()
        assert len(finding_rows) >= 3
        analyzers_present = {f.analyzer_name for f in finding_rows}
        codes_present = {f.finding_code for f in finding_rows}
        assert "AST" in analyzers_present
        assert "PYLINT" in analyzers_present
        assert "BANDIT" in analyzers_present
        assert "AST-BARE-EXCEPT" in codes_present
        assert "AST-PASS-EXCEPT" in codes_present
        assert "W0611" in codes_present
        assert "B307" in codes_present

        qs_row = (
            await verify_sess.execute(select(QualityScore).where(QualityScore.id == score_id))
        ).scalars().first()
        assert qs_row is not None
        assert qs_row.analysis_run_id == analysis_id
        assert qs_row.status == "CALCULATED"
        assert qs_row.composite_score == Decimal(str(q_data["composite_score"]))
        assert qs_row.pylint_raw_rating is not None
        assert qs_row.mi_raw_score is not None
        assert qs_row.sec_total_deductions >= 25
        assert qs_row.missing_analyzers == []
        assert qs_row.weight_breakdown == {"pylint": 0.4, "mi": 0.3, "cc": 0.15, "sec": 0.15}

    # 4. Verify Retrieval Endpoints against PostgreSQL
    get_run_res = await client.get(
        f"/api/v1/analysis/{analysis_id}",
        headers={"host": "127.0.0.1:8000"},
    )
    assert get_run_res.status_code == 200
    assert len(get_run_res.json()["findings"]) == len(finding_rows)

    get_findings_res = await client.get(
        f"/api/v1/analysis/{analysis_id}/findings",
        headers={"host": "127.0.0.1:8000"},
    )
    assert get_findings_res.status_code == 200
    assert len(get_findings_res.json()) == len(finding_rows)

    get_sub_runs_res = await client.get(
        f"/api/v1/submissions/{submission_id}/analysis",
        headers={"host": "127.0.0.1:8000"},
    )
    assert get_sub_runs_res.status_code == 200
    assert len(get_sub_runs_res.json()) == 1

    get_sub_q_res = await client.get(
        f"/api/v1/submissions/{submission_id}/quality",
        headers={"host": "127.0.0.1:8000"},
    )
    assert get_sub_q_res.status_code == 200
    assert get_sub_q_res.json()["id"] == str(score_id)

    # 5. Verify POST /api/v1/review persists and retrieves cleanly
    rev_res = await client.post(
        "/api/v1/review",
        json={"submission_id": str(submission_id)},
        headers={"host": "127.0.0.1:8000"},
    )
    assert rev_res.status_code == 200
    rev_data = rev_res.json()
    assert rev_data["aiRecommendations"] == []
    assert len(rev_data["issues"]) >= 3


@pytest.mark.asyncio
async def test_postgres_degraded_partial_persistence(pg_env):
    client: AsyncClient = pg_env["client"]
    ws_id: uuid.UUID = pg_env["workspace_id"]
    session_factory = pg_env["session_factory"]

    code = '''"""Clean helper for degraded test."""


def square(num: int) -> int:
    """Return square of an integer."""
    return num * num
'''
    sub_res = await client.post(
        "/api/v1/submissions",
        json={"workspace_id": str(ws_id), "source_code": code, "language_version": "Python 3.10"},
        headers={"host": "127.0.0.1:8000"},
    )
    assert sub_res.status_code == 201
    submission_id = uuid.UUID(sub_res.json()["id"])

    with patch(
        "app.services.analyzers.orchestrator.bandit_analyzer.analyze",
        new=AsyncMock(side_effect=TimeoutError("Simulated Bandit timeout")),
    ):
        q_res = await client.post(
            "/api/v1/quality",
            json={"submission_id": str(submission_id)},
            headers={"host": "127.0.0.1:8000"},
        )

    assert q_res.status_code == 200, q_res.text
    q_data = q_res.json()
    assert q_data["status"] == "DEGRADED_PARTIAL"
    assert q_data["missing_analyzers"] == ["BANDIT"]
    assert "BANDIT" in q_data["warning_banner"]

    analysis_id = uuid.UUID(q_data["analysis_id"])
    score_id = uuid.UUID(q_data["score_id"])

    async with session_factory() as verify_sess:
        run_row = (
            await verify_sess.execute(select(AnalysisRun).where(AnalysisRun.id == analysis_id))
        ).scalars().first()
        assert run_row is not None
        assert run_row.status == "PARTIAL"

        qs_row = (
            await verify_sess.execute(select(QualityScore).where(QualityScore.id == score_id))
        ).scalars().first()
        assert qs_row is not None
        assert qs_row.status == "DEGRADED_PARTIAL"
        assert qs_row.missing_analyzers == ["BANDIT"]
        assert abs(sum(qs_row.weight_breakdown.values()) - 1.0) < 0.001
        assert "sec" not in qs_row.weight_breakdown

    # Retrieval reflects degraded status from PostgreSQL
    get_sub_q_res = await client.get(
        f"/api/v1/submissions/{submission_id}/quality",
        headers={"host": "127.0.0.1:8000"},
    )
    assert get_sub_q_res.status_code == 200
    assert get_sub_q_res.json()["status"] == "DEGRADED_PARTIAL"
    assert get_sub_q_res.json()["missing_analyzers"] == ["BANDIT"]


@pytest.mark.asyncio
async def test_postgres_transaction_rollback_atomicity(pg_env):
    client: AsyncClient = pg_env["client"]
    ws_id: uuid.UUID = pg_env["workspace_id"]
    session_factory = pg_env["session_factory"]

    sub_res = await client.post(
        "/api/v1/submissions",
        json={
            "workspace_id": str(ws_id),
            "source_code": "def fn(x):\n    return x + 1\n",
            "language_version": "Python 3.10",
        },
        headers={"host": "127.0.0.1:8000"},
    )
    assert sub_res.status_code == 201
    submission_id = uuid.UUID(sub_res.json()["id"])

    # Simulate failure AFTER AnalysisRun & AnalyzerFindings were flushed, during QualityScore insert
    with patch(
        "app.repositories.quality_repo.QualityRepository.create",
        new=AsyncMock(side_effect=RuntimeError("Simulated mid-transaction DB failure")),
    ):
        with pytest.raises(RuntimeError, match="Simulated mid-transaction DB failure"):
            await client.post(
                "/api/v1/quality",
                json={"submission_id": str(submission_id)},
                headers={"host": "127.0.0.1:8000"},
            )

    # Verify rollback: zero partial AnalysisRun, AnalyzerFinding, or QualityScore committed
    async with session_factory() as verify_sess:
        runs = (
            await verify_sess.execute(
                select(AnalysisRun).where(AnalysisRun.submission_id == submission_id)
            )
        ).scalars().all()
        assert runs == [], f"Expected atomic rollback, found leaked runs: {runs}"


@pytest.mark.asyncio
async def test_postgres_syntax_error_deferral_and_constraint_rollback(pg_env):
    client: AsyncClient = pg_env["client"]
    ws_id: uuid.UUID = pg_env["workspace_id"]
    session_factory = pg_env["session_factory"]

    sub_res = await client.post(
        "/api/v1/submissions",
        json={
            "workspace_id": str(ws_id),
            "source_code": "def broken(:\n    pass\n",
            "language_version": "Python 3.10",
        },
        headers={"host": "127.0.0.1:8000"},
    )
    assert sub_res.status_code == 201
    submission_id = uuid.UUID(sub_res.json()["id"])

    # 1. Verify syntax error deferral persists to PostgreSQL cleanly
    q_res = await client.post(
        "/api/v1/quality",
        json={"submission_id": str(submission_id)},
        headers={"host": "127.0.0.1:8000"},
    )
    assert q_res.status_code == 200
    q_data = q_res.json()
    assert q_data["status"] == "UNAVAILABLE_SYNTAX_ERROR"
    assert q_data["score_available"] is False
    assert q_data["composite_score"] is None

    analysis_id = uuid.UUID(q_data["analysis_id"])
    async with session_factory() as verify_sess:
        run_row = (
            await verify_sess.execute(select(AnalysisRun).where(AnalysisRun.id == analysis_id))
        ).scalars().first()
        assert run_row is not None
        assert run_row.status == "FAILED"

        qs_row = (
            await verify_sess.execute(select(QualityScore).where(QualityScore.analysis_run_id == analysis_id))
        ).scalars().first()
        assert qs_row is not None
        assert qs_row.status == "UNAVAILABLE_SYNTAX_ERROR"

        findings = (
            await verify_sess.execute(select(AnalyzerFinding).where(AnalyzerFinding.analysis_run_id == analysis_id))
        ).scalars().all()
        assert any(f.finding_code == "SYNTAX_ERROR" for f in findings)

    # 2. Verify PostgreSQL CheckConstraint (chk_qs_composite_range) rejects out-of-range score and rolls back
    bad_run_id = uuid.uuid4()
    async with session_factory() as bad_sess:
        try:
            bad_sess.add(
                AnalysisRun(
                    id=bad_run_id,
                    submission_id=submission_id,
                    status="COMPLETED",
                    duration_ms=Decimal("10.00"),
                )
            )
            await bad_sess.flush()
            bad_sess.add(
                QualityScore(
                    id=uuid.uuid4(),
                    analysis_run_id=bad_run_id,
                    composite_score=Decimal("150.00"),  # Violates 0 <= composite_score <= 100
                    pylint_component=Decimal("100.00"),
                    mi_component=Decimal("100.00"),
                    cc_component=Decimal("100.00"),
                    sec_component=Decimal("100.00"),
                    status="CALCULATED",
                    weight_breakdown={"pylint": 0.4, "mi": 0.3, "cc": 0.15, "sec": 0.15},
                )
            )
            await bad_sess.commit()
            pytest.fail("Expected IntegrityError from PostgreSQL chk_qs_composite_range")
        except IntegrityError:
            await bad_sess.rollback()

    # Confirm bad_run_id was rolled back cleanly
    async with session_factory() as check_sess:
        leaked = (
            await check_sess.execute(select(AnalysisRun).where(AnalysisRun.id == bad_run_id))
        ).scalars().first()
        assert leaked is None
