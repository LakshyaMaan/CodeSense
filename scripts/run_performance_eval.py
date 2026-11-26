import asyncio
import json
import os
import statistics
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

import httpx

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from httpx import ASGITransport, AsyncClient
from app.main import app
from app.core.config import settings

OUT_JSON_PATH = ROOT_DIR / "docs" / "evaluation" / "performance_results.json"


def _stats(samples: List[float]) -> Dict[str, float]:
    ordered = sorted(samples)
    p95_idx = min(len(ordered) - 1, max(0, int(round(0.95 * (len(ordered) - 1)))))
    return {
        "samples": len(ordered),
        "avg_ms": round(statistics.mean(ordered), 2),
        "median_ms": round(statistics.median(ordered), 2),
        "p95_ms": round(ordered[p95_idx], 2),
        "max_ms": round(max(ordered), 2),
    }


def _docker_container_stats() -> List[Dict[str, str]]:
    res = subprocess.run(
        ["docker", "stats", "--no-stream", "--format", "{{.Name}}|{{.CPUPerc}}|{{.MemUsage}}|{{.MemPerc}}"],
        capture_output=True,
        text=True,
        check=False,
    )
    rows = []
    if res.returncode == 0:
        for line in res.stdout.strip().splitlines():
            parts = line.split("|")
            if len(parts) == 4:
                rows.append({"name": parts[0], "cpu": parts[1], "mem_usage": parts[2], "mem_pct": parts[3]})
    return rows


async def measure_performance() -> Dict[str, Any]:
    sample_code = '''def binary_search(arr: list[int], target: int) -> int:
    """Binary search reference function."""
    low, high = 0, len(arr) - 1
    while low <= high:
        mid = (low + high) // 2
        if arr[mid] == target:
            return mid
        if arr[mid] < target:
            low = mid + 1
        else:
            high = mid - 1
    return -1

print(binary_search([1, 3, 5, 7, 9], 7))
'''
    headers = {"host": "127.0.0.1:8000"}

    # Ensure FastAPI runs against real PostgreSQL for DB latency measurements
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
    from sqlalchemy.pool import NullPool
    from sqlalchemy import delete
    from app.db.session import get_db_session
    from app.models.workspace import Workspace
    import uuid

    engine = create_async_engine(settings.DATABASE_URL, echo=False, poolclass=NullPool)
    sf = async_sessionmaker(bind=engine, class_=AsyncSession, autocommit=False, autoflush=False, expire_on_commit=False)

    async def _pg_session():
        async with sf() as sess:
            try:
                yield sess
                await sess.commit()
            except Exception:
                await sess.rollback()
                raise
            finally:
                await sess.close()

    app.dependency_overrides[get_db_session] = _pg_session
    perf_ws_id = uuid.uuid4()
    async with sf() as setup_s:
        setup_s.add(Workspace(id=perf_ws_id, name="Perf Eval Workspace", session_token=f"perf-{perf_ws_id.hex}"))
        await setup_s.commit()

    health_ms: List[float] = []
    db_ms: List[float] = []
    sub_ms: List[float] = []
    analysis_ms: List[float] = []
    exec_ms: List[float] = []

    transport = ASGITransport(app=app)
    try:
        async with AsyncClient(transport=transport, base_url="http://127.0.0.1:8000", timeout=120.0) as client:
            # 1. Health + DB latency (5 samples)
            for _ in range(5):
                t0 = time.monotonic()
                r = await client.get("/health", headers=headers)
                assert r.status_code == 200
                health_ms.append((time.monotonic() - t0) * 1000)

                t0 = time.monotonic()
                rdb = await client.get("/api/v1/health/db", headers=headers)
                assert rdb.status_code == 200
                db_ms.append((time.monotonic() - t0) * 1000)

            # 2. Submissions + Static Quality + Docker Executions (5 samples)
            sub_ids: List[str] = []
            for _ in range(5):
                t0 = time.monotonic()
                rs = await client.post(
                    "/api/v1/submissions",
                    json={"workspace_id": str(perf_ws_id), "source_code": sample_code, "language_version": "Python 3.10"},
                    headers=headers,
                )
                assert rs.status_code == 201
                sub_ms.append((time.monotonic() - t0) * 1000)
                sid = rs.json()["id"]
                sub_ids.append(sid)

                t0 = time.monotonic()
                rq = await client.post("/api/v1/quality", json={"submission_id": sid}, headers=headers)
                assert rq.status_code == 200
                analysis_ms.append((time.monotonic() - t0) * 1000)

                t0 = time.monotonic()
                re = await client.post("/api/v1/execute", json={"submission_id": sid}, headers=headers)
                assert re.status_code == 200
                exec_ms.append((time.monotonic() - t0) * 1000)

            # 3. Concurrent Docker execution overhead (2 concurrent runs)
            t0 = time.monotonic()
            c1, c2 = await asyncio.gather(
                client.post("/api/v1/execute", json={"submission_id": sub_ids[0]}, headers=headers),
                client.post("/api/v1/execute", json={"submission_id": sub_ids[1]}, headers=headers),
            )
            concurrent_2_ms = round((time.monotonic() - t0) * 1000, 2)
            assert c1.status_code == 200 and c2.status_code == 200

            # 4. Live Ollama Cold/Warm Inference, TTFT & Tokens/sec
            ollama_perf: Dict[str, Any] = {"model": settings.OLLAMA_MODEL}
            try:
                # Direct Ollama chat measurement (cold/warm 1, warm 2)
                async with httpx.AsyncClient(timeout=120.0) as ohttp:
                    warm_latencies = []
                    tok_rates = []
                    for idx in range(2):
                        t_o = time.monotonic()
                        orow = await ohttp.post(
                            f"{settings.OLLAMA_HOST}/api/generate",
                            json={
                                "model": settings.OLLAMA_MODEL,
                                "prompt": "Explain Python binary search in one short sentence.",
                                "stream": False,
                                "options": {"num_predict": 60, "temperature": 0.2},
                            },
                        )
                        wall_ms = round((time.monotonic() - t_o) * 1000, 2)
                        odata = orow.json()
                        warm_latencies.append(wall_ms)
                        eval_count = odata.get("eval_count", 0)
                        eval_ns = odata.get("eval_duration", 1) or 1
                        tok_per_s = round(eval_count / (eval_ns / 1e9), 2) if eval_count else 0.0
                        tok_rates.append(tok_per_s)
                    ollama_perf["cold_or_first_ms"] = warm_latencies[0]
                    ollama_perf["warm_second_ms"] = warm_latencies[1]
                    ollama_perf["tokens_per_sec"] = tok_rates

                # SSE Streaming TTFT through CodeSense /api/v1/assistant/chat
                t_sse = time.monotonic()
                ttft_ms = None
                total_chunks = 0
                async with client.stream(
                    "POST",
                    "/api/v1/assistant/chat",
                    json={"submission_id": sub_ids[0], "source_code": sample_code, "message": "Summarize what binary_search returns concisely."},
                    headers=headers,
                ) as sres:
                    async for line in sres.aiter_lines():
                        if line.startswith("event: token"):
                            if ttft_ms is None:
                                ttft_ms = round((time.monotonic() - t_sse) * 1000, 2)
                            total_chunks += 1
                sse_total_ms = round((time.monotonic() - t_sse) * 1000, 2)
                ollama_perf["sse_ttft_ms"] = ttft_ms
                ollama_perf["sse_total_ms"] = sse_total_ms
                ollama_perf["sse_token_events"] = total_chunks
            except Exception as exc:
                ollama_perf["error"] = str(exc)

            container_stats = _docker_container_stats()
    finally:
        async with sf() as clean_s:
            await clean_s.execute(delete(Workspace).where(Workspace.id == perf_ws_id))
            await clean_s.commit()
        app.dependency_overrides.pop(get_db_session, None)
        await engine.dispose()

    report = {
        "environment": {
            "host_ram_approx": "15.7 GB",
            "host_gpu": "NVIDIA GeForce RTX 2050 (4GB VRAM)",
            "ollama_runtime": "Docker Desktop WSL2 (CPU fallback active in container)",
            "model": settings.OLLAMA_MODEL,
        },
        "backend_and_sandbox": {
            "health_endpoint": _stats(health_ms),
            "postgres_db_readiness": _stats(db_ms),
            "submission_create_api": _stats(sub_ms),
            "static_analysis_quality_pipeline": _stats(analysis_ms),
            "docker_sandbox_execution": _stats(exec_ms),
            "docker_2x_concurrent_ms": concurrent_2_ms,
        },
        "ollama_inference": ollama_perf,
        "container_resource_snapshot": container_stats,
    }
    OUT_JSON_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    rep = asyncio.run(measure_performance())
    print(json.dumps(rep, indent=2))
