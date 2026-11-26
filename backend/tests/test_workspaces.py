import pytest
from httpx import AsyncClient

@pytest.mark.asyncio
async def test_get_default_workspace(client: AsyncClient):
    response = await client.get("/api/v1/workspaces/default", headers={"host": "127.0.0.1:8000"})
    assert response.status_code == 200
    data = response.json()
    assert "id" in data
    assert data["session_token"] == "local-single-user-session-2026"
    assert data["name"] == "Default Local Workspace"

@pytest.mark.asyncio
async def test_create_custom_workspace(client: AsyncClient):
    response = await client.post(
        "/api/v1/workspaces",
        json={"name": "Analytics Project Workspace"},
        headers={"host": "127.0.0.1:8000"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Analytics Project Workspace"
    assert "session_token" in data
