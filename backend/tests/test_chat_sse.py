import pytest
import uuid
from httpx import AsyncClient

@pytest.mark.asyncio
async def test_sse_streaming_endpoint(client: AsyncClient):
    response = await client.get(
        "/api/v1/chat/stream?query=explain",
        headers={"host": "127.0.0.1:8000"},
    )
    assert response.status_code == 200
    assert "text/event-stream" in response.headers["content-type"]
    
    # Read streaming chunks
    content = response.text
    assert "event: metadata" in content
    assert "event: token" in content
    assert "event: complete" in content
    assert "STREAM_INITIALIZED" in content
    assert "STREAM_COMPLETED" in content

@pytest.mark.asyncio
async def test_create_conversation_and_message(client: AsyncClient):
    # 1. Get default workspace
    ws_res = await client.get("/api/v1/workspaces/default", headers={"host": "127.0.0.1:8000"})
    ws_id = ws_res.json()["id"]

    # 2. Create conversation
    conv_res = await client.post(
        "/api/v1/chat/conversations",
        json={"workspace_id": ws_id, "title": "Test Debug Session"},
        headers={"host": "127.0.0.1:8000"},
    )
    assert conv_res.status_code == 201
    conv_id = conv_res.json()["id"]
    assert conv_res.json()["title"] == "Test Debug Session"

    # 3. Post user chat message
    msg_res = await client.post(
        f"/api/v1/chat/conversations/{conv_id}/messages",
        json={"role": "USER", "content": "How do I fix the boundary error?", "token_count": 12},
        headers={"host": "127.0.0.1:8000"},
    )
    assert msg_res.status_code == 201
    assert msg_res.json()["content"] == "How do I fix the boundary error?"

    # 4. Retrieve conversation with messages
    get_res = await client.get(
        f"/api/v1/chat/conversations/{conv_id}",
        headers={"host": "127.0.0.1:8000"},
    )
    assert get_res.status_code == 200
    conv_data = get_res.json()
    assert len(conv_data["messages"]) == 1
