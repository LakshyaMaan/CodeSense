import pytest
import uuid
from httpx import AsyncClient

SAMPLE_PYTHON_CODE = """def calculate_factorial(n: int) -> int:
    if n <= 1:
        return 1
    return n * calculate_factorial(n - 1)
"""

@pytest.mark.asyncio
async def test_create_code_submission(client: AsyncClient):
    response = await client.post(
        "/api/v1/submissions",
        json={"source_code": SAMPLE_PYTHON_CODE, "language_version": "Python 3.12"},
        headers={"host": "127.0.0.1:8000"},
    )
    assert response.status_code == 201
    data = response.json()
    assert "id" in data
    assert data["source_code"] == SAMPLE_PYTHON_CODE
    assert data["line_count"] == 4
    assert len(data["code_hash"]) == 64
    assert data["byte_size"] > 0

@pytest.mark.asyncio
async def test_list_submission_history(client: AsyncClient):
    # Submit first
    await client.post(
        "/api/v1/submissions",
        json={"source_code": "x = 42\n", "language_version": "Python 3.12"},
        headers={"host": "127.0.0.1:8000"},
    )
    response = await client.get("/api/v1/submissions?offset=0&limit=10", headers={"host": "127.0.0.1:8000"})
    assert response.status_code == 200
    items = response.json()
    assert isinstance(items, list)
    assert len(items) >= 1
    assert "snippet" in items[0]

@pytest.mark.asyncio
async def test_oversized_payload_rejected_by_middleware(client: AsyncClient):
    # Greater than 64KB (65536 bytes) -> rejected with HTTP 413
    oversized_code = "x = 1\n" * 15000  # ~90KB
    response = await client.post(
        "/api/v1/submissions",
        json={"source_code": oversized_code, "language_version": "Python 3.12"},
        headers={"host": "127.0.0.1:8000"},
    )
    assert response.status_code == 413
    assert response.headers["content-type"] == "application/problem+json"
    data = response.json()
    assert data["title"] == "Payload Too Large"
    assert data["status"] == 413

@pytest.mark.asyncio
async def test_line_limit_exceeded_rejected(client: AsyncClient):
    # 1005 lines within 64KB -> rejected with HTTP 422
    lines_code = "\n".join([f"var_{i} = {i}" for i in range(1005)])
    response = await client.post(
        "/api/v1/submissions",
        json={"source_code": lines_code, "language_version": "Python 3.12"},
        headers={"host": "127.0.0.1:8000"},
    )
    assert response.status_code in (413, 422)
    data = response.json()
    assert data["status"] in (413, 422)

@pytest.mark.asyncio
async def test_not_found_submission_rfc9457(client: AsyncClient):
    random_uuid = str(uuid.uuid4())
    response = await client.get(
        f"/api/v1/submissions/{random_uuid}",
        headers={"host": "127.0.0.1:8000"},
    )
    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"
    data = response.json()
    assert data["title"] == "Resource Not Found"
    assert data["status"] == 404
