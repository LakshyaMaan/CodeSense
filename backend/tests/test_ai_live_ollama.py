"""Genuine Live Ollama + Qwen2.5-Coder Integration Test.
Executes real inference against the configured local Ollama daemon,
validates CodeSense endpoints (/ai/review, /ai/debug, /ai/explain, /assistant/chat),
and checks database persistence in PostgreSQL.
"""
import asyncio
import json
import uuid
import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.db.session import get_db_session
from app.main import app
from app.models.chat import AIConversation
from app.models.patch import CodePatch
from app.models.workspace import Workspace
from app.services.ai.ollama_client import ollama_client


@pytest.mark.asyncio
async def test_live_ollama_qwen25_coder_end_to_end():
    # 1. Verify real Ollama service and model availability (no mocking!)
    health = await ollama_client.check_health()
    if not health.get("available"):
        pytest.fail(f"Live Ollama unavailable for live inference test: {health}")

    pg_engine = create_async_engine(settings.DATABASE_URL, echo=False, poolclass=NullPool)
    session_factory = async_sessionmaker(bind=pg_engine, class_=AsyncSession, autocommit=False, autoflush=False, expire_on_commit=False)

    async def _real_pg_db():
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
        setup_sess.add(Workspace(id=disposable_ws_id, name=f"Live AI Test {disposable_ws_id.hex[:6]}", session_token=f"live-ai-{disposable_ws_id.hex}"))
        await setup_sess.commit()

    buggy_code = '''"""Binary search utility with off-by-one bug."""


def binary_search(arr: list[int], target: int) -> int:
    """Return index of target or -1."""
    low, high = 0, len(arr)
    while low <= high:
        mid = (low + high) // 2
        if arr[mid] == target:
            return mid
        if arr[mid] < target:
            low = mid + 1
        else:
            high = mid - 1
    return -1
'''

    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1:8000", timeout=120.0) as ac:
            # Create submission inside disposable workspace
            sub_res = await ac.post(
                "/api/v1/submissions",
                json={"workspace_id": str(disposable_ws_id), "source_code": buggy_code, "language_version": "Python 3.10"},
                headers={"host": "127.0.0.1:8000"},
            )
            assert sub_res.status_code == 201
            sub_id = sub_res.json()["id"]

            # 2. Live AI Code Review (grounded in Phase 7 deterministic findings)
            rev_res = await ac.post(
                "/api/v1/ai/review",
                json={"submission_id": sub_id, "include_static_analysis": True},
                headers={"host": "127.0.0.1:8000"},
            )
            assert rev_res.status_code == 200
            rev_data = rev_res.json()
            assert rev_data["available"] is True
            assert rev_data["deterministic_score_readonly"] is not None
            assert len(rev_data["executive_summary"]) > 20
            print("\n[LIVE AI REVIEW]", rev_data["provenance"]["model"], "| Score:", rev_data["deterministic_score_readonly"])
            print("Summary:", rev_data["executive_summary"][:200])

            # 3. Live AI Debug + AST-Validated Patch Synthesis
            dbg_res = await ac.post(
                "/api/v1/ai/debug",
                json={
                    "submission_id": sub_id,
                    "execution_context": {
                        "status": "RUNTIME_ERROR",
                        "exit_code": 1,
                        "stderr": "IndexError: list index out of range at line 9 (if arr[mid] == target)",
                    },
                },
                headers={"host": "127.0.0.1:8000"},
            )
            assert dbg_res.status_code == 200
            dbg_data = dbg_res.json()
            assert dbg_data["available"] is True
            assert dbg_data["validation_status"] == "AST_VALIDATED"
            assert dbg_data["ast_validated"] is True
            assert dbg_data["patch_id"] is not None
            print("[LIVE AI DEBUG PATCH]", dbg_data["validation_status"], "| Patch ID:", dbg_data["patch_id"])

            # 4. Live AI Beginner Explanation
            exp_res = await ac.post(
                "/api/v1/ai/explain",
                json={"submission_id": sub_id, "explanation_level": "beginner"},
                headers={"host": "127.0.0.1:8000"},
            )
            assert exp_res.status_code == 200
            exp_data = exp_res.json()
            assert exp_data["available"] is True
            assert exp_data["level"] == "beginner"
            print("[LIVE AI EXPLAIN]", exp_data["summary"][:160])

            # 5. Live Context-Aware Assistant SSE Streaming + PostgreSQL Chat History
            sse_res = await ac.post(
                "/api/v1/assistant/chat",
                json={
                    "workspace_id": str(disposable_ws_id),
                    "submission_id": sub_id,
                    "source_code": buggy_code,
                    "message": "Why did IndexError occur on line 9 in binary_search?",
                    "execution_context": {"status": "RUNTIME_ERROR", "stderr": "IndexError: list index out of range"},
                },
                headers={"host": "127.0.0.1:8000"},
            )
            assert sse_res.status_code == 200
            assert "event: meta" in sse_res.text
            assert "event: token" in sse_res.text
            assert "event: done" in sse_res.text
            print("[LIVE AI SSE ASSISTANT] Streamed bytes:", len(sse_res.text))

        # Confirm PostgreSQL persisted CodePatch & AIConversation/ChatMessages
        async with session_factory() as verify_sess:
            patches = (await verify_sess.execute(select(CodePatch).where(CodePatch.submission_id == uuid.UUID(sub_id)))).scalars().all()
            assert len(patches) >= 1
            convs = (await verify_sess.execute(select(AIConversation).where(AIConversation.workspace_id == disposable_ws_id))).scalars().all()
            assert len(convs) >= 1
    finally:
        async with session_factory() as cleanup_sess:
            await cleanup_sess.execute(delete(Workspace).where(Workspace.id == disposable_ws_id))
            await cleanup_sess.commit()
        if prev_override is not None:
            app.dependency_overrides[get_db_session] = prev_override
        else:
            app.dependency_overrides.pop(get_db_session, None)
        await pg_engine.dispose()
