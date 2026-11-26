import uuid
from typing import List
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db_session
from app.repositories.chat_repo import ChatRepository
from app.repositories.workspace_repo import WorkspaceRepository
from app.models.chat import AIConversation, ChatMessage
from app.schemas.chat import (
    AIConversationCreate,
    AIConversationResponse,
    ChatMessageCreate,
    ChatMessageResponse,
)
from app.services.sse import sse_stream_generator
from app.core.exceptions import EntityNotFoundException

router = APIRouter(prefix="/chat", tags=["AI Assistant & Chat"])

@router.post("/conversations", response_model=AIConversationResponse, status_code=201, summary="Create AI Conversation")
async def create_conversation(
    payload: AIConversationCreate,
    session: AsyncSession = Depends(get_db_session),
):
    repo = ChatRepository(session)
    conv = AIConversation(
        workspace_id=payload.workspace_id,
        title=payload.title,
    )
    saved = await repo.create(conv)
    return saved

@router.get("/conversations/{conversation_id}", response_model=AIConversationResponse, summary="Get Conversation Detail")
async def get_conversation(
    conversation_id: uuid.UUID,
    session: AsyncSession = Depends(get_db_session),
):
    repo = ChatRepository(session)
    conv = await repo.get_with_messages(conversation_id)
    if not conv:
        raise EntityNotFoundException("AIConversation", conversation_id)
    return conv

@router.post("/conversations/{conversation_id}/messages", response_model=ChatMessageResponse, status_code=201, summary="Append Chat Message")
async def append_message(
    conversation_id: uuid.UUID,
    payload: ChatMessageCreate,
    session: AsyncSession = Depends(get_db_session),
):
    repo = ChatRepository(session)
    conv = await repo.get_by_id(conversation_id)
    if not conv:
        raise EntityNotFoundException("AIConversation", conversation_id)

    msg = ChatMessage(
        conversation_id=conversation_id,
        submission_id=payload.submission_id,
        role=payload.role,
        content=payload.content,
        context_snapshot=payload.context_snapshot,
        token_count=payload.token_count,
    )
    saved = await repo.add_message(msg)
    return saved

@router.get("/stream", summary="SSE AI Assistant Stream")
async def stream_ai_assistant(query: str = "Explain code"):
    """Demonstrates Server-Sent Events transport for streaming AI token generation."""
    sample_events = [
        ("status", {"phase": "AST_ANALYSIS_GROUNDING", "message": "Analyzing active file..."}),
        ("token", {"token": "I "}),
        ("token", {"token": "have "}),
        ("token", {"token": "analyzed "}),
        ("token", {"token": "your "}),
        ("token", {"token": "Python "}),
        ("token", {"token": "code. "}),
        ("token", {"token": "Boundary "}),
        ("token", {"token": "invariants "}),
        ("token", {"token": "verified."}),
    ]
    return StreamingResponse(
        sse_stream_generator(sample_events, delay_seconds=0.04),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
