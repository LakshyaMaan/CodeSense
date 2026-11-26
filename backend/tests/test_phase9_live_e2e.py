import uuid
from typing import AsyncGenerator

import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.db.session import get_db_session
from app.main import app
from app.models.patch import CodePatch, PatchVerificationRun
from app.models.test_suite import GeneratedTestSuite, TestResult
from app.models.workspace import Workspace


@pytest.fixture
async def pg_live_env() -> AsyncGenerator[dict, None]:
    pg_engine = create_async_engine(settings.DATABASE_URL, echo=False, poolclass=NullPool)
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

    prev_override = app.dependency_overrides.get(get_db_session)
    app.dependency_overrides[get_db_session] = _real_pg_db

    disposable_ws_id = uuid.uuid4()
    async with session_factory() as setup_sess:
        setup_sess.add(
            Workspace(
                id=disposable_ws_id,
                name=f"Live Phase 9 WS {disposable_ws_id.hex[:8]}",
                session_token=f"phase9-live-{disposable_ws_id.hex}",
            )
        )
        await setup_sess.commit()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://127.0.0.1:8000") as ac:
        yield {"client": ac, "workspace_id": disposable_ws_id, "session_factory": session_factory}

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
async def test_phase9_live_qwen_docker_postgres_end_to_end(pg_live_env):
    """Genuine live verification:
    1. Live Qwen2.5-Coder 5-partition test generation & AST validation
    2. Live PostgreSQL persistence of GeneratedTestSuite & TestResult rows
    3. Live Docker sandbox Pytest execution
    4. User confirmation & PostgreSQL persistence
    5. Pre/post patch verification inside Docker + PatchVerificationRun persistence
    """
    client: AsyncClient = pg_live_env["client"]
    ws_id: uuid.UUID = pg_live_env["workspace_id"]
    session_factory = pg_live_env["session_factory"]

    buggy_code = '''def clamp_score(value: int) -> int:
    """Clamp integer score into inclusive range [0, 100].

    Raises TypeError if value is not an int.
    >>> clamp_score(50)
    50
    >>> clamp_score(120)
    100
    """
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError("value must be an integer")
    if value < 0:
        return 0
    if value > 99:  # off-by-one bug: returns 100 wrong or triggers early on 100
        return 99
    return value
'''
    fixed_code = '''def clamp_score(value: int) -> int:
    """Clamp integer score into inclusive range [0, 100].

    Raises TypeError if value is not an int.
    >>> clamp_score(50)
    50
    >>> clamp_score(120)
    100
    """
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError("value must be an integer")
    if value < 0:
        return 0
    if value > 100:
        return 100
    return value
'''

    sub_res = await client.post(
        "/api/v1/submissions",
        json={
            "workspace_id": str(ws_id),
            "source_code": buggy_code,
            "language_version": "Python 3.10",
        },
        headers={"host": "127.0.0.1:8000"},
    )
    assert sub_res.status_code == 201, sub_res.text
    sub_id = uuid.UUID(sub_res.json()["id"])

    # 1. Live Qwen2.5-Coder test generation
    gen_res = await client.post(
        "/api/v1/tests/generate",
        json={
            "submission_id": str(sub_id),
            "user_constraints": "clamp_score(100) must return 100; clamp_score(120) must return 100; clamp_score(None) must raise TypeError.",
        },
        headers={"host": "127.0.0.1:8000"},
    )
    assert gen_res.status_code == 200, gen_res.text
    gen = gen_res.json()
    assert gen["ai_available"] is True, gen
    print(f"\n[LIVE PHASE 9 TEST GEN] Model: {gen['provenance']['model']} | Tests: {gen['test_count']} | Grounding: {gen['grounding_source']}")
    print(f"[LIVE TEST CODE SNIPPET]\n{gen['suite_code']}")
    assert gen["validation"]["is_valid"] is True, gen["validation"]
    suite_id = uuid.UUID(gen["suite_id"])

    # 2. Live Docker Pytest execution against buggy submission
    exec_res = await client.post(
        "/api/v1/tests/execute",
        json={"suite_id": str(suite_id)},
        headers={"host": "127.0.0.1:8000"},
    )
    assert exec_res.status_code == 200, exec_res.text
    ex = exec_res.json()
    assert ex["total_tests"] >= 1
    print(f"[LIVE DOCKER PYTEST] Status: {ex['status']} | Passed: {ex['passed_tests']}/{ex['total_tests']} | Failed: {ex['failed_tests']} | Duration: {ex['duration_ms']}ms")

    # 3. Verify confirmation workflow updates PostgreSQL row
    conf_res = await client.post(
        f"/api/v1/tests/{suite_id}/confirm",
        json={"confirm_all_inferred": True},
        headers={"host": "127.0.0.1:8000"},
    )
    assert conf_res.status_code == 200
    assert conf_res.json()["is_user_confirmed"] is True

    # 4. Patch verification (buggy original vs fixed candidate in real Docker containers)
    ver_res = await client.post(
        "/api/v1/patches/verify",
        json={
            "submission_id": str(sub_id),
            "patched_code": fixed_code,
            "test_suite_id": str(suite_id),
        },
        headers={"host": "127.0.0.1:8000"},
    )
    assert ver_res.status_code == 200, ver_res.text
    vr = ver_res.json()
    patch_id = uuid.UUID(vr["patch_id"])
    print(
        f"[LIVE PATCH VERIFY] Verified={vr['verified']} | "
        f"Pre={vr['pre_patch_results']['passed']}/{vr['pre_patch_results']['total']} -> "
        f"Post={vr['post_patch_results']['passed']}/{vr['post_patch_results']['total']} | "
        f"Fixed={vr['newly_passing_tests']} | Regressions={len(vr['regressions_observed'])}"
    )
    assert vr["disclaimer"].startswith("Automated patch verification evaluates")

    # 5. Verify PostgreSQL persistence directly
    async with session_factory() as check_sess:
        suite_row = (await check_sess.execute(select(GeneratedTestSuite).where(GeneratedTestSuite.id == suite_id))).scalar_one()
        assert suite_row.is_user_confirmed is True
        result_rows = (await check_sess.execute(select(TestResult).where(TestResult.test_suite_id == suite_id))).scalars().all()
        assert len(result_rows) == ex["total_tests"]
        ver_rows = (await check_sess.execute(select(PatchVerificationRun).where(PatchVerificationRun.patch_id == patch_id))).scalars().all()
        assert len(ver_rows) == 1
        assert ver_rows[0].disclaimer_acknowledged is True

    # 6. Verify retrieval APIs
    get_results = await client.get(f"/api/v1/tests/{suite_id}/results", headers={"host": "127.0.0.1:8000"})
    assert get_results.status_code == 200
    assert len(get_results.json()) == ex["total_tests"]

    get_vers = await client.get(f"/api/v1/patches/{patch_id}/verifications", headers={"host": "127.0.0.1:8000"})
    assert get_vers.status_code == 200
    assert len(get_vers.json()) == 1

    # 7. Verify PostgreSQL transactional rollback atomicity on constraint violation
    from sqlalchemy.exc import IntegrityError
    async with session_factory() as rb_sess:
        bad_suite = GeneratedTestSuite(
            id=uuid.uuid4(),
            submission_id=sub_id,
            suite_code="def test_x(): pass",
            test_count=1,
            partition_distribution={"NORMAL": 1},
            grounding_source="INVALID_CHECK_SOURCE",  # Violates chk_test_suites_grounding
            is_user_confirmed=False,
        )
        rb_sess.add(bad_suite)
        with pytest.raises(IntegrityError):
            await rb_sess.flush()
        await rb_sess.rollback()

        still_suites = (await rb_sess.execute(select(GeneratedTestSuite).where(GeneratedTestSuite.submission_id == sub_id))).scalars().all()
        assert len(still_suites) == 1

