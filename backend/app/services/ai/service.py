import ast
import asyncio
import difflib
import json
import logging
import uuid
from typing import Any, AsyncGenerator, Callable, Coroutine, Dict, List, Optional, Tuple

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.chat import AIConversation, ChatMessage
from app.models.patch import CodePatch
from app.repositories.analysis_repo import AnalysisRepository
from app.repositories.chat_repo import ChatRepository
from app.repositories.execution_repo import ExecutionRepository
from app.repositories.patch_repo import PatchRepository
from app.repositories.quality_repo import QualityRepository
from app.repositories.submission_repo import SubmissionRepository
from app.repositories.workspace_repo import WorkspaceRepository
from app.services.ai.context_assembler import AssembledContext, context_assembler, count_tokens
from app.services.ai.ollama_client import (
    OllamaGenerationError,
    OllamaUnavailableError,
    ollama_client,
    strip_python_fences,
)
from app.services.ai.prompts import PromptTemplateKey, prompt_registry
from app.services.ai.schemas import (
    AIDebugPatchLLMOutput,
    AIDebugPatchResponse,
    AIExplanationLLMOutput,
    AIExplanationResponse,
    AIOptimizationLLMOutput,
    AIOptimizationResponse,
    AIProvenance,
    AIRequest,
    AIReviewLLMOutput,
    AIReviewResponse,
    AssistantChatRequest,
)
from app.services.analyzers.orchestrator import orchestration_service
from app.services.sse import SSEEvent

logger = logging.getLogger("codesense.ai_service")


def _build_provenance(ctx: AssembledContext, model_name: str) -> AIProvenance:
    return AIProvenance(
        is_ai_generated=True,
        model=model_name,
        context_scope=ctx.context_scope,  # type: ignore[arg-type]
        analyzed_line_range=ctx.analyzed_line_range,
        total_submission_lines=ctx.total_submission_lines,
        omitted_line_count=ctx.omitted_line_count,
        provenance_notice=ctx.provenance_notice,
        degraded_analyzers=ctx.degraded_analyzers,
        missing_context=ctx.missing_context,
        tokens_estimated=ctx.tokens_estimated,
    )


def _compute_unified_diff(original: str, patched: str) -> str:
    orig_lines = original.splitlines(keepends=True)
    patch_lines = patched.splitlines(keepends=True)
    diff = difflib.unified_diff(
        orig_lines,
        patch_lines,
        fromfile="a/submission.py",
        tofile="b/patched_submission.py",
    )
    return "".join(diff)


class CodeSenseAIService:
    """Orchestrates Phase 8 Generative AI features grounded in Phase 6/7 deterministic state."""

    async def _resolve_source_and_static_context(
        self,
        req: AIRequest,
        session: AsyncSession,
    ) -> Tuple[str, Optional[uuid.UUID], List[Dict[str, Any]], Optional[Dict[str, Any]], List[str]]:
        source_code = req.source_code or ""
        submission_id = req.submission_id

        if submission_id is not None and not source_code:
            sub_repo = SubmissionRepository(session)
            sub = await sub_repo.get_by_id(submission_id)
            if sub:
                source_code = sub.source_code

        findings_dicts: List[Dict[str, Any]] = []
        quality_summary: Optional[Dict[str, Any]] = None
        degraded: List[str] = []

        if req.include_static_analysis and source_code.strip():
            analysis_res, calc_score = await orchestration_service.analyze(source_code)
            degraded = list(calc_score.missing_analyzers)
            for f in analysis_res.findings:
                findings_dicts.append({
                    "source": f.analyzer_name,
                    "ruleId": f.finding_code,
                    "severity": f.severity,
                    "category": f.category,
                    "line": f.line_start,
                    "message": f.message,
                })
            quality_summary = {
                "composite_score": float(calc_score.composite_score),
                "status": calc_score.status,
                "pylint_raw_rating": float(calc_score.pylint_raw_rating) if calc_score.pylint_raw_rating is not None else None,
                "mi_raw_score": float(calc_score.mi_raw_score) if calc_score.mi_raw_score is not None else None,
                "cc_total_penalties": calc_score.cc_total_penalties,
                "sec_total_deductions": calc_score.sec_total_deductions,
                "max_cc": analysis_res.radon_metrics.max_complexity if analysis_res.radon_metrics else 0,
                "max_rank": analysis_res.radon_metrics.max_rank if analysis_res.radon_metrics else "A",
            }

        return source_code, submission_id, findings_dicts, quality_summary, degraded

    async def generate_review(
        self,
        req: AIRequest,
        session: AsyncSession,
    ) -> AIReviewResponse:
        source_code, submission_id, findings, q_summary, degraded = await self._resolve_source_and_static_context(req, session)
        sel_range = (req.selected_start_line, req.selected_end_line) if req.selected_start_line and req.selected_end_line else None

        ctx = context_assembler.assemble(
            model_name=ollama_client.default_model,
            source_code=source_code,
            focus_line=req.focus_line,
            selected_range=sel_range,
            findings=findings,
            quality_summary=q_summary,
            degraded_analyzers=degraded,
        )
        provenance = _build_provenance(ctx, ollama_client.default_model)
        readonly_score = q_summary.get("composite_score") if q_summary else None

        system_prompt = prompt_registry.get_system_prompt(PromptTemplateKey.REVIEW_SUMMARY, ctx)
        user_prompt = prompt_registry.build_context_user_prompt(
            ctx,
            task_instruction=(
                "Provide a concise 2-paragraph executive code review summary grounded in the deterministic findings, "
                "key observations, explanations of top-priority static findings, refactoring recommendations, and readability notes. "
                "Do NOT modify the deterministic Quality Score."
            ),
        )

        try:
            llm_out, meta = await ollama_client.generate_structured_json(
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                schema_cls=AIReviewLLMOutput,
            )
            provenance.model = meta.get("model", ollama_client.default_model)
            return AIReviewResponse(
                available=True,
                submission_id=submission_id,
                executive_summary=llm_out.executive_summary,
                key_observations=llm_out.key_observations,
                high_priority_explanations=llm_out.high_priority_explanations,
                recommendations=llm_out.recommendations,
                readability_notes=llm_out.readability_notes,
                deterministic_score_readonly=readonly_score,
                provenance=provenance,
            )
        except (OllamaUnavailableError, OllamaGenerationError) as exc:
            logger.warning("AI review unavailable/failed: %s", exc)
            return AIReviewResponse(
                available=False,
                submission_id=submission_id,
                executive_summary="Local AI review assistant is currently offline. Deterministic static findings remain fully active.",
                deterministic_score_readonly=readonly_score,
                provenance=provenance,
                error_detail=str(exc),
            )

    async def diagnose_and_patch(
        self,
        req: AIRequest,
        session: AsyncSession,
    ) -> AIDebugPatchResponse:
        source_code, submission_id, findings, q_summary, degraded = await self._resolve_source_and_static_context(req, session)
        exec_ctx = req.execution_context
        stderr = exec_ctx.stderr if exec_ctx else ""
        stdout = exec_ctx.stdout if exec_ctx else ""
        exec_status = exec_ctx.status if exec_ctx else None

        # Check persisted execution runs if submission_id given without inline execution_context
        if submission_id is not None and not exec_ctx:
            exec_repo = ExecutionRepository(session)
            runs = await exec_repo.get_by_submission(submission_id)
            if runs:
                latest = runs[0]
                stderr = latest.stderr
                stdout = latest.stdout
                exec_status = latest.status

        sel_range = (req.selected_start_line, req.selected_end_line) if req.selected_start_line and req.selected_end_line else None
        ctx = context_assembler.assemble(
            model_name=ollama_client.default_model,
            source_code=source_code,
            focus_line=req.focus_line,
            selected_range=sel_range,
            findings=findings,
            quality_summary=q_summary,
            execution_stdout=stdout,
            execution_stderr=stderr,
            execution_status=exec_status,
            degraded_analyzers=degraded,
        )
        provenance = _build_provenance(ctx, ollama_client.default_model)
        has_error = bool((stderr and stderr.strip()) or (exec_status and exec_status != "SUCCESS"))

        system_prompt = prompt_registry.get_system_prompt(PromptTemplateKey.PATCH_GENERATION, ctx)
        user_prompt = prompt_registry.build_context_user_prompt(
            ctx,
            task_instruction=(
                "Diagnose the root cause of the runtime error or potential bug shown in <execution_trace> and <source_code>, "
                "and synthesize a minimal, syntactically valid Python replacement in `patched_code` preserving original logic."
            ),
            expected_behavior=req.expected_behavior,
        )

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        try:
            llm_out, meta = await ollama_client.generate_structured_json(
                messages=messages,
                schema_cls=AIDebugPatchLLMOutput,
                max_tokens=min(2048, settings.OLLAMA_MAX_TOKENS * 2),
            )
            provenance.model = meta.get("model", ollama_client.default_model)

            # AST pre-validation gate with 1 bounded repair retry on SyntaxError
            candidate_code = strip_python_fences(llm_out.patched_code)
            ast_ok = False
            ast_err: Optional[str] = None

            for ast_attempt in range(2):
                try:
                    ast.parse(candidate_code)
                    ast_ok = True
                    ast_err = None
                    break
                except SyntaxError as syn_exc:
                    ast_err = f"SyntaxError at line {syn_exc.lineno}: {syn_exc.msg}"
                    if ast_attempt == 0:
                        logger.warning("Generated patch failed ast.parse (%s); retrying once.", ast_err)
                        messages.append({"role": "assistant", "content": llm_out.model_dump_json()})
                        messages.append({
                            "role": "user",
                            "content": (
                                f"The `patched_code` you returned failed Python `ast.parse` with {ast_err}. "
                                "Fix the syntax error and return complete valid JSON with syntactically valid `patched_code`."
                            ),
                        })
                        llm_out, meta = await ollama_client.generate_structured_json(
                            messages=messages,
                            schema_cls=AIDebugPatchLLMOutput,
                            max_tokens=min(2048, settings.OLLAMA_MAX_TOKENS * 2),
                        )
                        candidate_code = strip_python_fences(llm_out.patched_code)

            if not ast_ok:
                return AIDebugPatchResponse(
                    available=True,
                    submission_id=submission_id,
                    has_error_context=has_error,
                    what_happened=llm_out.what_happened,
                    root_cause=llm_out.root_cause,
                    failing_location=llm_out.failing_location,
                    python_concept=llm_out.python_concept,
                    fix_explanation=llm_out.fix_explanation,
                    changes_summary=llm_out.changes_summary,
                    original_code=source_code,
                    patched_code=None,
                    unified_diff=None,
                    validation_status="AST_VALIDATION_FAILED",
                    ast_validated=False,
                    ast_error_detail=ast_err,
                    provenance=provenance,
                )

            unified_diff = _compute_unified_diff(source_code, candidate_code)
            patch_id: Optional[uuid.UUID] = None
            if submission_id is not None:
                patch_repo = PatchRepository(session)
                patch_row = CodePatch(
                    id=uuid.uuid4(),
                    submission_id=submission_id,
                    root_cause=llm_out.root_cause,
                    fix_explanation=llm_out.fix_explanation,
                    patched_code=candidate_code,
                    unified_diff=unified_diff or "--- no changes ---",
                    status="SYNTAX_VALIDATED",
                    ast_validated=True,
                )
                saved_patch = await patch_repo.create(patch_row)
                patch_id = saved_patch.id

            return AIDebugPatchResponse(
                available=True,
                patch_id=patch_id,
                submission_id=submission_id,
                has_error_context=has_error,
                what_happened=llm_out.what_happened,
                root_cause=llm_out.root_cause,
                failing_location=llm_out.failing_location,
                python_concept=llm_out.python_concept,
                fix_explanation=llm_out.fix_explanation,
                changes_summary=llm_out.changes_summary,
                original_code=source_code,
                patched_code=candidate_code,
                unified_diff=unified_diff,
                validation_status="AST_VALIDATED",
                ast_validated=True,
                provenance=provenance,
            )

        except (OllamaUnavailableError, OllamaGenerationError) as exc:
            logger.warning("AI debug/patch unavailable: %s", exc)
            return AIDebugPatchResponse(
                available=False,
                submission_id=submission_id,
                has_error_context=has_error,
                what_happened="Local AI debugging service is currently unavailable.",
                root_cause="Ollama inference could not be completed.",
                failing_location="N/A",
                python_concept="N/A",
                fix_explanation="Start local Ollama with Qwen2.5-Coder to synthesize root-cause diagnostics and AST-validated patches.",
                original_code=source_code,
                validation_status="GENERATION_FAILED",
                ast_validated=False,
                provenance=provenance,
                error_detail=str(exc),
            )

    async def explain_code(
        self,
        req: AIRequest,
        session: AsyncSession,
    ) -> AIExplanationResponse:
        source_code, _, findings, q_summary, degraded = await self._resolve_source_and_static_context(req, session)
        sel_range = (req.selected_start_line, req.selected_end_line) if req.selected_start_line and req.selected_end_line else None

        ctx = context_assembler.assemble(
            model_name=ollama_client.default_model,
            source_code=source_code,
            focus_line=req.focus_line,
            selected_range=sel_range,
            findings=findings,
            quality_summary=q_summary,
            degraded_analyzers=degraded,
        )
        provenance = _build_provenance(ctx, ollama_client.default_model)

        template_map = {
            "beginner": PromptTemplateKey.EXPLAIN_BEGINNER,
            "intermediate": PromptTemplateKey.EXPLAIN_INTERMEDIATE,
            "advanced": PromptTemplateKey.EXPLAIN_ADVANCED,
        }
        template_key = template_map[req.explanation_level]
        system_prompt = prompt_registry.get_system_prompt(template_key, ctx)
        user_prompt = prompt_registry.build_context_user_prompt(
            ctx,
            task_instruction=f"Explain the supplied Python code at the '{req.explanation_level}' level.",
        )

        measured = q_summary or {}
        try:
            llm_out, meta = await ollama_client.generate_structured_json(
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                schema_cls=AIExplanationLLMOutput,
            )
            provenance.model = meta.get("model", ollama_client.default_model)
            return AIExplanationResponse(
                available=True,
                level=req.explanation_level,
                summary=llm_out.summary,
                overview=llm_out.overview,
                complexity={
                    "time": llm_out.time_complexity,
                    "space": llm_out.space_complexity,
                    "timeRationale": llm_out.time_rationale,
                    "spaceRationale": llm_out.space_rationale,
                },
                key_points=llm_out.key_points,
                bullet_highlights=llm_out.bullet_highlights,
                line_annotations=llm_out.line_annotations,
                measured_metrics=measured,
                provenance=provenance,
            )
        except (OllamaUnavailableError, OllamaGenerationError) as exc:
            logger.warning("AI explanation unavailable: %s", exc)
            return AIExplanationResponse(
                available=False,
                level=req.explanation_level,
                summary="Local AI explanation service is currently unavailable.",
                overview="Deterministic metrics remain available, while natural-language synthesis requires Ollama.",
                complexity={
                    "time": "Unavailable",
                    "space": "Unavailable",
                    "timeRationale": str(exc),
                    "spaceRationale": "Start Ollama to enable Big-O reasoning.",
                },
                measured_metrics=measured,
                provenance=provenance,
                error_detail=str(exc),
            )

    async def optimize_code(
        self,
        req: AIRequest,
        session: AsyncSession,
    ) -> AIOptimizationResponse:
        source_code, _, findings, q_summary, degraded = await self._resolve_source_and_static_context(req, session)
        ctx = context_assembler.assemble(
            model_name=ollama_client.default_model,
            source_code=source_code,
            focus_line=req.focus_line,
            findings=findings,
            quality_summary=q_summary,
            degraded_analyzers=degraded,
        )
        provenance = _build_provenance(ctx, ollama_client.default_model)
        measured = q_summary or {}

        system_prompt = prompt_registry.get_system_prompt(PromptTemplateKey.QUALITY_OPTIMIZATION, ctx)
        user_prompt = prompt_registry.build_context_user_prompt(
            ctx,
            task_instruction="Recommend modular refactorings and security/maintainability improvements grounded in the deterministic Radon, Pylint, and Bandit diagnostics.",
        )

        try:
            llm_out, meta = await ollama_client.generate_structured_json(
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                schema_cls=AIOptimizationLLMOutput,
            )
            provenance.model = meta.get("model", ollama_client.default_model)
            return AIOptimizationResponse(
                available=True,
                summary=llm_out.summary,
                recommendations=llm_out.recommendations,
                measured_metrics=measured,
                caution_note=llm_out.caution_note,
                provenance=provenance,
            )
        except (OllamaUnavailableError, OllamaGenerationError) as exc:
            return AIOptimizationResponse(
                available=False,
                summary="Local AI optimization service is currently unavailable.",
                measured_metrics=measured,
                caution_note="Measured static metrics remain accurate; start Ollama for AI refactoring advice.",
                provenance=provenance,
                error_detail=str(exc),
            )

    async def stream_assistant_chat(
        self,
        req: AssistantChatRequest,
        session: AsyncSession,
        is_disconnected_fn: Optional[Callable[[], Coroutine[Any, Any, bool]]] = None,
    ) -> AsyncGenerator[str, None]:
        ws_repo = WorkspaceRepository(session)
        chat_repo = ChatRepository(session)

        # 1. Resolve workspace & conversation
        if req.workspace_id:
            ws = await ws_repo.get_by_id(req.workspace_id)
            if not ws:
                ws = await ws_repo.get_or_create_default()
        else:
            ws = await ws_repo.get_or_create_default()

        conv: Optional[AIConversation] = None
        prior_history: List[Dict[str, str]] = []
        if req.conversation_id:
            conv = await chat_repo.get_with_messages(req.conversation_id)
            if conv:
                prior_history = [
                    {"role": m.role.lower(), "content": m.content}
                    for m in (conv.messages or [])
                    if m.role in ("USER", "ASSISTANT")
                ]
        if not conv:
            conv = AIConversation(
                id=uuid.uuid4(),
                workspace_id=ws.id,
                title=req.message[:80] if req.message else "CodeSense Assistant Session",
            )
            conv = await chat_repo.create(conv)

        # 2. Gather workspace context (code, static findings, execution tracebacks, patches)
        source_code = req.source_code
        if req.submission_id and not source_code:
            sub_repo = SubmissionRepository(session)
            sub = await sub_repo.get_by_id(req.submission_id)
            if sub:
                source_code = sub.source_code

        findings = list(req.review_issues or [])
        q_summary = dict(req.quality_summary) if req.quality_summary else None
        degraded: List[str] = []

        if req.submission_id and not findings:
            analysis_repo = AnalysisRepository(session)
            runs = await analysis_repo.list_by_submission(req.submission_id)
            if runs:
                latest_run = runs[0]
                for f in latest_run.findings:
                    findings.append({
                        "source": f.analyzer_name,
                        "ruleId": f.finding_code,
                        "severity": f.severity,
                        "line": f.line_start,
                        "message": f.message,
                    })
                if latest_run.quality_score:
                    qs = latest_run.quality_score
                    degraded = list(qs.missing_analyzers or [])
                    q_summary = {
                        "composite_score": float(qs.composite_score),
                        "status": qs.status,
                    }

        exec_stdout = req.execution_context.stdout if req.execution_context else None
        exec_stderr = req.execution_context.stderr if req.execution_context else None
        exec_status = req.execution_context.status if req.execution_context else None

        if req.submission_id and not req.execution_context:
            exec_repo = ExecutionRepository(session)
            execs = await exec_repo.get_by_submission(req.submission_id)
            if execs:
                latest_exec = execs[0]
                exec_stdout = latest_exec.stdout
                exec_stderr = latest_exec.stderr
                exec_status = latest_exec.status

        sel_range = (req.selected_start_line, req.selected_end_line) if req.selected_start_line and req.selected_end_line else None
        ctx = context_assembler.assemble(
            model_name=ollama_client.default_model,
            source_code=source_code,
            selected_code=req.selected_code,
            focus_line=req.focus_line,
            selected_range=sel_range,
            findings=findings,
            quality_summary=q_summary,
            execution_stdout=exec_stdout,
            execution_stderr=exec_stderr,
            execution_status=exec_status,
            chat_history=prior_history,
            degraded_analyzers=degraded,
        )

        # Persist user message immediately with context provenance snapshot
        user_msg = ChatMessage(
            id=uuid.uuid4(),
            conversation_id=conv.id,
            submission_id=req.submission_id,
            role="USER",
            content=req.message,
            context_snapshot={
                "context_scope": ctx.context_scope,
                "analyzed_line_range": ctx.analyzed_line_range,
                "omitted_line_count": ctx.omitted_line_count,
                "missing_context": ctx.missing_context,
            },
            token_count=count_tokens(req.message),
        )
        await chat_repo.add_message(user_msg)
        await session.flush()

        # Emit SSE meta & status events per API_CONTRACTS.md Section 5.2
        yield SSEEvent("meta", {
            "conversation_id": str(conv.id),
            "model": ollama_client.default_model,
            "tokens_prompt": ctx.tokens_estimated,
            "context_scope": ctx.context_scope,
            "analyzed_line_range": ctx.analyzed_line_range,
            "total_submission_lines": ctx.total_submission_lines,
            "omitted_line_count": ctx.omitted_line_count,
            "provenance_notice": ctx.provenance_notice,
        }).encode()

        yield SSEEvent("status", {
            "stage": "CONTEXT_ASSEMBLED",
            "message": f"Context ready ({ctx.context_scope}, ~{ctx.tokens_estimated} tokens).",
        }).encode()

        system_prompt = prompt_registry.get_system_prompt(PromptTemplateKey.CONTEXT_ASSISTANT, ctx)
        context_block = prompt_registry.build_context_user_prompt(
            ctx,
            task_instruction=f"Answer the developer's question grounded strictly in the workspace context below:\nQuestion: {req.message}",
        )

        ollama_messages: List[Dict[str, str]] = [{"role": "system", "content": system_prompt}]
        ollama_messages.extend(ctx.history_messages)
        ollama_messages.append({"role": "user", "content": context_block})

        cancel_event = asyncio.Event()
        collected_chunks: List[str] = []
        generated_tokens = 0
        finish_reason = "stop"
        used_model = ollama_client.default_model

        try:
            async for item in ollama_client.stream_chat(ollama_messages, cancel_event=cancel_event):
                if is_disconnected_fn and await is_disconnected_fn():
                    cancel_event.set()
                    finish_reason = "client_disconnected"
                    break

                if not item.get("done"):
                    delta = item.get("chunk", "")
                    if delta:
                        collected_chunks.append(delta)
                        yield SSEEvent("token", {"chunk": delta}).encode()
                else:
                    used_model = item.get("model", used_model)
                    generated_tokens = item.get("eval_count") or count_tokens("".join(collected_chunks))
                    finish_reason = item.get("done_reason", "stop")

            full_reply = "".join(collected_chunks).strip()
            if not full_reply and finish_reason == "client_disconnected":
                full_reply = "[Generation cancelled due to client disconnect.]"
            elif not full_reply:
                raise OllamaGenerationError("Ollama finished streaming without emitting tokens.")

            assistant_msg = ChatMessage(
                id=uuid.uuid4(),
                conversation_id=conv.id,
                submission_id=req.submission_id,
                role="ASSISTANT",
                content=full_reply,
                context_snapshot={
                    "model": used_model,
                    "context_scope": ctx.context_scope,
                    "analyzed_line_range": ctx.analyzed_line_range,
                    "omitted_line_count": ctx.omitted_line_count,
                    "finish_reason": finish_reason,
                },
                token_count=generated_tokens,
            )
            saved_assistant = await chat_repo.add_message(assistant_msg)
            await session.commit()

            yield SSEEvent("done", {
                "message_id": str(saved_assistant.id),
                "conversation_id": str(conv.id),
                "model": used_model,
                "tokens_generated": generated_tokens,
                "finish_reason": finish_reason,
            }).encode()

        except asyncio.CancelledError:
            cancel_event.set()
            partial_text = "".join(collected_chunks).strip() or "[Generation cancelled by client.]"
            assistant_msg = ChatMessage(
                id=uuid.uuid4(),
                conversation_id=conv.id,
                submission_id=req.submission_id,
                role="ASSISTANT",
                content=partial_text,
                context_snapshot={"model": used_model, "finish_reason": "cancelled"},
                token_count=count_tokens(partial_text),
            )
            await chat_repo.add_message(assistant_msg)
            await session.commit()
            raise

        except (OllamaUnavailableError, OllamaGenerationError) as exc:
            err_msg = ChatMessage(
                id=uuid.uuid4(),
                conversation_id=conv.id,
                submission_id=req.submission_id,
                role="ASSISTANT",
                content=f"[AI Unavailable] {exc}",
                context_snapshot={"model": used_model, "finish_reason": "error", "error": str(exc)},
                token_count=0,
            )
            await chat_repo.add_message(err_msg)
            await session.commit()
            yield SSEEvent("error", {
                "code": "OLLAMA_UNAVAILABLE" if isinstance(exc, OllamaUnavailableError) else "INFERENCE_FAILED",
                "message": str(exc),
            }).encode()


ai_service = CodeSenseAIService()
