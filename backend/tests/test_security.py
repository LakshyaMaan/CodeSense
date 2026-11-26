import pytest
from httpx import AsyncClient

@pytest.mark.asyncio
async def test_host_header_dns_rebinding_rejection(client: AsyncClient):
    # Foreign host header must be rejected with RFC 9457 Problem Details (400)
    response = await client.get("/api/v1/health", headers={"host": "malicious-attacker.com:8000"})
    assert response.status_code == 400
    assert response.headers["content-type"] == "application/problem+json"
    data = response.json()
    assert data["title"] == "Invalid Host Header"
    assert "rejected by CodeSense" in data["detail"]

@pytest.mark.asyncio
async def test_valid_host_accepted(client: AsyncClient):
    response = await client.get("/api/v1/health", headers={"host": "localhost:8000"})
    assert response.status_code == 200

@pytest.mark.asyncio
async def test_forbidden_origin_rejection(client: AsyncClient):
    response = await client.get(
        "/api/v1/health",
        headers={"host": "127.0.0.1:8000", "origin": "http://evil-tracker.com"},
    )
    assert response.status_code == 403
    assert response.headers["content-type"] == "application/problem+json"
    data = response.json()
    assert data["title"] == "Forbidden Origin"

@pytest.mark.asyncio
async def test_allowed_cors_origin_accepted(client: AsyncClient):
    response = await client.get(
        "/api/v1/health",
        headers={"host": "127.0.0.1:8000", "origin": "http://127.0.0.1:5173"},
    )
    assert response.status_code == 200

@pytest.mark.asyncio
async def test_correlation_id_propagation(client: AsyncClient):
    custom_id = "test-corr-trace-991"
    response = await client.get(
        "/health",
        headers={"host": "127.0.0.1:8000", "X-Correlation-ID": custom_id},
    )
    assert response.status_code == 200
    assert response.headers.get("x-correlation-id") == custom_id
