import pytest
from httpx import AsyncClient

@pytest.mark.asyncio
async def test_top_level_health(client: AsyncClient):
    response = await client.get("/health", headers={"host": "127.0.0.1:8000"})
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "HEALTHY"
    assert data["version"] == "1.0.0"

@pytest.mark.asyncio
async def test_api_v1_health(client: AsyncClient):
    response = await client.get("/api/v1/health", headers={"host": "127.0.0.1:8000"})
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "HEALTHY"

@pytest.mark.asyncio
async def test_database_readiness(client: AsyncClient):
    response = await client.get("/api/v1/health/db", headers={"host": "127.0.0.1:8000"})
    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert data["database"] == "postgresql"
