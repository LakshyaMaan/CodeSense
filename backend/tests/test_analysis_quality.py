import pytest
import uuid
from decimal import Decimal
from httpx import AsyncClient

@pytest.mark.asyncio
async def test_analysis_run_validation(client: AsyncClient):
    # Invalid UUID format returns 422 Problem Details
    response = await client.get(
        "/api/v1/analysis/invalid-uuid-string",
        headers={"host": "127.0.0.1:8000"},
    )
    assert response.status_code == 422
    assert response.headers["content-type"] == "application/problem+json"
    data = response.json()
    assert data["title"] == "Request Validation Error"
    assert data["status"] == 422

@pytest.mark.asyncio
async def test_create_and_get_analysis_run(client: AsyncClient):
    # 1. Create submission
    sub_res = await client.post(
        "/api/v1/submissions",
        json={"source_code": "def foo():\n    pass\n", "language_version": "Python 3.12"},
        headers={"host": "127.0.0.1:8000"},
    )
    sub_id = sub_res.json()["id"]

    # 2. Post analysis run with findings
    analysis_payload = {
        "submission_id": sub_id,
        "status": "COMPLETED",
        "executive_summary": "Clean code with zero defects.",
        "duration_ms": 125.50,
        "findings": [
            {
                "analyzer_name": "PYLINT",
                "finding_code": "C0114",
                "severity": "INFO",
                "category": "STYLE",
                "message": "Missing module docstring",
                "line_start": 1,
                "line_end": 1,
            }
        ],
    }
    create_res = await client.post(
        "/api/v1/analysis",
        json=analysis_payload,
        headers={"host": "127.0.0.1:8000"},
    )
    assert create_res.status_code == 201
    run_data = create_res.json()
    assert "id" in run_data
    assert len(run_data["findings"]) == 1
    assert run_data["findings"][0]["finding_code"] == "C0114"

    # 3. Persist quality score for this run
    run_id = run_data["id"]
    qs_payload = {
        "analysis_run_id": run_id,
        "composite_score": 92.50,
        "pylint_component": 90.00,
        "mi_component": 95.00,
        "cc_component": 92.00,
        "sec_component": 93.00,
        "status": "CALCULATED",
        "pylint_raw_rating": 9.00,
        "mi_raw_score": 95.00,
        "formula_version": "1.0.0",
    }
    qs_res = await client.post(
        f"/api/v1/submissions/{sub_id}/quality",
        json=qs_payload,
        headers={"host": "127.0.0.1:8000"},
    )
    assert qs_res.status_code == 201
    assert float(qs_res.json()["composite_score"]) == 92.50

@pytest.mark.asyncio
async def test_analysis_run_not_found(client: AsyncClient):
    random_id = str(uuid.uuid4())
    response = await client.get(
        f"/api/v1/analysis/{random_id}",
        headers={"host": "127.0.0.1:8000"},
    )
    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"
    data = response.json()
    assert data["title"] == "Resource Not Found"
