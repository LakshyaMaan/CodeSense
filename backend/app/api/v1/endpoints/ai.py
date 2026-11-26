import uuid
from typing import List
from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import EntityNotFoundException, ValidationException
from app.db.session import get_db_session
from app.repositories.chat_repo import ChatRepository
from app.repositories.patch_repo import PatchRepository
from app.repositories.workspace_repo import WorkspaceRepository
from app.schemas.chat import AIConversationResponse
from app.services.ai.ollama_client import ollama_client
from app.services.ai.schemas import (
    AIDebugPatchResponse,
    AIExplanationResponse,
    AIOptimizationResponse,
    AIRequest,
    AIReviewResponse,
    AssistantChatRequest,
)
from app.services.ai.service import ai_service

router = APIRouter(tags=["Generative AI & Assistant"])


def _validate_inline_request(req: AIRequest) -> None:
    if req.submission_id is None and req.source_code is None:
        raise ValidationException("Either 'submission_id' or 'source_code' must be provided.")
    if req.source_code is not None:
        byte_len = len(req.source_code.encode("utf-8"))
        if byte_len > 65536:
            raise ValidationException("Source code exceeds 64KB maximum limit.")
        if len(req.source_code.splitlines()) > 1000:
            raise ValidationException("Source code exceeds 1,000-line maximum limit.")


@router.post("/ai/review", response_model=AIReviewResponse, summary="Generate AI Review Insights (Read-only Quality Score)")
async def ai_code_review(
    payload: AIRequest,
    session: AsyncSession = Depends(get_db_session),
) -> AIReviewResponse:
    _validate_inline_request(payload)
    return await ai_service.generate_review(payload, session)


@router.post("/ai/debug", response_model=AIDebugPatchResponse, summary="Root-Cause Diagnosis & AST-Validated Patch Synthesis")
async def ai_debug_and_patch(
    payload: AIRequest,
    session: AsyncSession = Depends(get_db_session),
) -> AIDebugPatchResponse:
    _validate_inline_request(payload)
    return await ai_service.diagnose_and_patch(payload, session)


@router.post("/ai/explain", response_model=AIExplanationResponse, summary="Multi-Tier Code Explanation (Beginner / Intermediate / Advanced)")
async def ai_explain_code(
    payload: AIRequest,
    session: AsyncSession = Depends(get_db_session),
) -> AIExplanationResponse:
    _validate_inline_request(payload)
    return await ai_service.explain_code(payload, session)


@router.post("/ai/optimize", response_model=AIOptimizationResponse, summary="AI Quality & Modular Refactoring Recommendations")
async def ai_optimize_code(
    payload: AIRequest,
    session: AsyncSession = Depends(get_db_session),
) -> AIOptimizationResponse:
    _validate_inline_request(payload)
    return await ai_service.optimize_code(payload, session)


@router.post("/assistant/chat", summary="Context-Aware AI Assistant SSE Streaming Chat")
async def assistant_chat_stream(
    payload: AssistantChatRequest,
    request: Request,
    session: AsyncSession = Depends(get_db_session),
):
    return StreamingResponse(
        ai_service.stream_assistant_chat(
            req=payload,
            session=session,
            is_disconnected_fn=request.is_disconnected,
        ),
        media_type="text/event-stream; charset=utf-8",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/assistant/conversations", response_model=List[AIConversationResponse], summary="List Workspace AI Conversations")
async def list_assistant_conversations(
    session: AsyncSession = Depends(get_db_session),
):
    ws_repo = WorkspaceRepository(session)
    ws = await ws_repo.get_or_create_default()
    chat_repo = ChatRepository(session)
    convs = await chat_repo.list_by_workspace(ws.id)
    results = []
    for c in convs:
        full = await chat_repo.get_with_messages(c.id)
        if full:
            results.append(full)
    return results


@router.get("/assistant/conversations/{conversation_id}", response_model=AIConversationResponse, summary="Get AI Conversation History")
async def get_assistant_conversation(
    conversation_id: uuid.UUID,
    session: AsyncSession = Depends(get_db_session),
):
    chat_repo = ChatRepository(session)
    conv = await chat_repo.get_with_messages(conversation_id)
    if not conv:
        raise EntityNotFoundException("AIConversation", conversation_id)
    return conv


@router.get("/patches/{submission_id}", summary="List AST-Validated Code Patches for Submission")
async def list_submission_patches(
    submission_id: uuid.UUID,
    session: AsyncSession = Depends(get_db_session),
):
    repo = PatchRepository(session)
    patches = await repo.list_by_submission(submission_id)
    return [
        {
            "id": str(p.id),
            "submission_id": str(p.submission_id),
            "root_cause": p.root_cause,
            "fix_explanation": p.fix_explanation,
            "patched_code": p.patched_code,
            "unified_diff": p.unified_diff,
            "status": p.status,
            "ast_validated": p.ast_validated,
            "created_at": p.created_at,
        }
        for p in patches
    ]


@router.get("/ai/status", summary="Check Local Ollama Inference Readiness")
async def ai_model_status():
    return await ollama_client.check_health()
