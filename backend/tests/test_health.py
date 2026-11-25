import pytest
from httpx import AsyncClient, ASGITransport
from app.main import app


@pytest.mark.asyncio
async def test_health_endpoint():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://127.0.0.1:8000") as client:
        response = await client.get("/health", headers={"host": "127.0.0.1:8000"})
        assert response.status_code == 200
        payload = response.json()
        assert payload["status"] == "HEALTHY"
        assert payload["version"] == "1.0.0"


@pytest.mark.asyncio
async def test_invalid_host_header_rejected():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://malicious-domain.com:8000") as client:
        response = await client.get("/health", headers={"host": "malicious-domain.com:8000"})
        assert response.status_code == 400
        payload = response.json()
        assert payload["title"] == "Invalid Host Header"
