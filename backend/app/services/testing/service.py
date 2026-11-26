import ast
import hashlib
import logging
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Dict, List, Optional, Tuple

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import EntityNotFoundException, ValidationException
from app.models.submission import CodeSubmission
from app.models.test_suite import GeneratedTestSuite, TestResult
from app.repositories.execution_repo import ExecutionRepository
from app.repositories.submission_repo import SubmissionRepository
from app.repositories.testing_repo import TestResultRepository, TestSuiteRepository
from app.repositories.workspace_repo import WorkspaceRepository
from app.schemas.execution import ExecutionRunCreate
from app.services.ai.context_assembler import context_assembler
from app.services.ai.ollama_client import (
    OllamaGenerationError,
    OllamaUnavailableError,
    ollama_client,
    strip_python_fences,
)
from app.services.ai.prompts import PromptTemplateKey, prompt_registry
from app.services.ai.schemas import AIProvenance
from app.services.docker_runner import execution_service
from app.services.testing.grounding import ExtractedGroundingContext, extract_grounding_context
from app.services.testing.parser import parse_pytest_docker_output
from app.services.testing.schemas import (
    AmbiguousBehaviorItem,
    ClarifyAmbiguityRequest,
    ConfirmExpectationsRequest,
    GeneratedTestCaseSpec,
    InapplicablePartitionNotice,
    LLMClarificationOutput,
    TestExecutionRequest,
    TestExecutionResponse,
    TestGenerateLLMOutput,
    TestGenerationRequest,
    TestSuiteResponse,
    TestValidationReport,
    to_api_partition,
    to_db_partition,
)
from app.services.testing.validator import test_suite_validator

logger = logging.getLogger("codesense.testing_service")

VALID_GROUNDING_BASES = {"DOCSTRING", "TYPE_HINTS", "EXAMPLES", "USER_CONSTRAINTS", "INFERRED"}


def _infer_partition_label(name: str) -> str:
    upper = name.upper()
    if "BOUNDARY" in upper or "EDGE" in upper:
        return "BOUNDARY"
    if "INVALID" in upper or "ERR" in upper or "TYPE" in upper:
        return "INVALID"
    if "EMPTY" in upper or "NULL" in upper or "NONE" in upper:
        return "EMPTY_NULL"
    if "LARGE" in upper or "SCALE" in upper or "NESTED" in upper:
        return "LARGE_INPUT"
    return "NORMAL"


def _extract_ast_test_lines(suite_code: str) -> Dict[str, int]:
    lines: Dict[str, int] = {}
    try:
        tree = ast.parse(suite_code)
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
                lines[node.name] = node.lineno
    except SyntaxError:
        pass
    return lines


def _compute_partition_distribution(cases: List[GeneratedTestCaseSpec]) -> Dict[str, int]:
    dist = {"NORMAL": 0, "BOUNDARY": 0, "INVALID": 0, "EMPTY_NULL": 0, "LARGE_INPUT": 0}
    for c in cases:
        p = to_api_partition(c.partition)
        dist[p] = dist.get(p, 0) + 1
    return dist


def _compute_suite_grounding_source(cases: List[GeneratedTestCaseSpec]) -> str:
    if not cases:
        return "INFERRED_UNVERIFIED"
    if any(c.is_inferred and not c.is_user_confirmed for c in cases):
        return "INFERRED_UNVERIFIED"
    bases = {c.grounding_basis for c in cases}
    if "USER_CONSTRAINTS" in bases or any(c.is_user_confirmed for c in cases):
        return "USER_CONSTRAINTS"
    if "EXAMPLES" in bases:
        return "EXAMPLES"
    if "DOCSTRING" in bases:
        return "DOCSTRING"
    if "TYPE_HINTS" in bases:
        return "TYPE_HINTS"
    return "INFERRED_UNVERIFIED"


def _normalize_grounding_and_cases(
    llm_out: TestGenerateLLMOutput,
    grounding: ExtractedGroundingContext,
    suite_code: str,
) -> Tuple[List[GeneratedTestCaseSpec], List[AmbiguousBehaviorItem], List[InapplicablePartitionNotice]]:
    line_map = _extract_ast_test_lines(suite_code)
    amb_items: List[AmbiguousBehaviorItem] = []
    ambiguous_test_names: set[str] = set()

    for raw_amb in llm_out.ambiguities:
        for tn in raw_amb.affected_test_names:
            ambiguous_test_names.add(tn)
        amb_items.append(
            AmbiguousBehaviorItem(
                target_function=raw_amb.target_function,
                ambiguity_description=raw_amb.ambiguity_description,
                clarification_question=raw_amb.clarification_question,
                inferred_expectation=raw_amb.inferred_expectation,
                affected_test_names=list(raw_amb.affected_test_names),
                resolved=False,
            )
        )

    cases: List[GeneratedTestCaseSpec] = []
    seen_names: set[str] = set()

    for raw_case in llm_out.cases:
        name = raw_case.name.strip()
        if not name or name in seen_names:
            continue
        seen_names.add(name)

        partition = to_api_partition(raw_case.partition or _infer_partition_label(name))
        basis = (raw_case.grounding_basis or "INFERRED").strip().upper()
        if basis not in VALID_GROUNDING_BASES:
            basis = "INFERRED"

        # Anti-hallucination verification against actual AST-extracted grounding sources
        if basis == "DOCSTRING" and not grounding.has_any_docstring:
            basis = "INFERRED"
        elif basis == "TYPE_HINTS" and not grounding.has_any_type_hints:
            basis = "INFERRED"
        elif basis == "EXAMPLES" and not grounding.has_any_examples_or_asserts:
            basis = "INFERRED"
        elif basis == "USER_CONSTRAINTS" and not grounding.has_user_constraints:
            basis = "INFERRED"

        is_inferred = bool(raw_case.is_inferred) or basis == "INFERRED" or (name in ambiguous_test_names)
        if not grounding.has_any_docstring and not grounding.has_any_examples_or_asserts and not grounding.has_user_constraints:
            # Type hints alone document invalid type checks, not arbitrary return values unless confirmed
            if basis not in ("TYPE_HINTS",) or partition != "INVALID":
                is_inferred = True
                if basis != "TYPE_HINTS":
                    basis = "INFERRED"

        prov = "INFERRED / UNVERIFIED" if is_inferred else "DOCUMENTED"
        ref = raw_case.grounding_reference.strip() if raw_case.grounding_reference else ""
        if not ref:
            ref = "Inferred from implementation structure (requires user review)" if is_inferred else f"Grounded in {basis}"

        cases.append(
            GeneratedTestCaseSpec(
                name=name,
                partition=partition,
                target_function=raw_case.target_function or "module",
                input_description=raw_case.input_description or name,
                expected_behavior=raw_case.expected_behavior or "See Pytest assertion",
                description=raw_case.description or "",
                grounding_basis=basis,  # type: ignore[arg-type]
                grounding_reference=ref,
                provenance=prov,  # type: ignore[arg-type]
                is_inferred=is_inferred,
                is_user_confirmed=False,
                line_number=line_map.get(name),
            )
        )

    # Reconcile any test_* functions present in AST that LLM omitted from `cases`
    for fn_name, lineno in line_map.items():
        if fn_name not in seen_names:
            seen_names.add(fn_name)
            cases.append(
                GeneratedTestCaseSpec(
                    name=fn_name,
                    partition=to_api_partition(_infer_partition_label(fn_name)),
                    target_function="module",
                    input_description=f"Test case {fn_name}",
                    expected_behavior="Asserted in Pytest body",
                    grounding_basis="INFERRED",
                    grounding_reference="Detected in generated Pytest AST without explicit spec metadata",
                    provenance="INFERRED / UNVERIFIED",
                    is_inferred=True,
                    is_user_confirmed=False,
                    line_number=lineno,
                )
            )

    inapplicable: List[InapplicablePartitionNotice] = []
    for item in llm_out.inapplicable_partitions:
        inapplicable.append(
            InapplicablePartitionNotice(
                partition=to_api_partition(item.partition),
                reason=item.reason,
            )
        )

    return cases, amb_items, inapplicable


class CodeSenseTestingService:
    """Phase 9 service for grounded Pytest synthesis, AST validation, sandboxed execution & confirmation."""

    async def _resolve_or_create_submission(
        self,
        session: AsyncSession,
        submission_id: Optional[uuid.UUID],
        source_code: Optional[str],
    ) -> Tuple[CodeSubmission, str]:
        sub_repo = SubmissionRepository(session)
        if submission_id is not None:
            sub = await sub_repo.get_by_id(submission_id)
            if not sub:
                raise EntityNotFoundException("CodeSubmission", submission_id)
            return sub, source_code if (source_code is not None and source_code.strip()) else sub.source_code

        if not source_code or not source_code.strip():
            raise ValidationException("Either 'submission_id' or non-empty 'source_code' must be provided.")

        code_bytes = source_code.encode("utf-8")
        if len(code_bytes) > 65536:
            raise ValidationException("Source code exceeds 64KB maximum limit.")
        lines = source_code.splitlines()
        if len(lines) > 1000:
            raise ValidationException("Source code exceeds 1,000-line maximum limit.")

        ws_repo = WorkspaceRepository(session)
        ws = await ws_repo.get_or_create_default()
        new_sub = CodeSubmission(
            id=uuid.uuid4(),
            workspace_id=ws.id,
            source_code=source_code,
            code_hash=hashlib.sha256(code_bytes).hexdigest(),
            line_count=max(1, len(lines)),
            byte_size=len(code_bytes),
            language_version="Python 3.10",
        )
        created = await sub_repo.create(new_sub)
        return created, source_code

    def _suite_to_response(
        self,
        suite: GeneratedTestSuite,
        validation: Optional[TestValidationReport] = None,
        provenance: Optional[AIProvenance] = None,
        ai_available: bool = True,
        error_detail: Optional[str] = None,
    ) -> TestSuiteResponse:
        meta = suite.suite_metadata or {}
        cases = [GeneratedTestCaseSpec(**c) for c in meta.get("cases", [])]
        inapplicable = [InapplicablePartitionNotice(**ip) for ip in meta.get("inapplicable_partitions", [])]
        ambiguities = [AmbiguousBehaviorItem(**a) for a in meta.get("ambiguities", [])]
        if validation is None:
            val_raw = meta.get("validation")
            validation = TestValidationReport(**val_raw) if val_raw else test_suite_validator.validate(suite.suite_code)
        if provenance is None:
            prov_raw = meta.get("provenance")
            provenance = (
                AIProvenance(**prov_raw)
                if prov_raw
                else AIProvenance(
                    is_ai_generated=True,
                    model=ollama_client.default_model,
                    context_scope="FULL_SOURCE",
                    total_submission_lines=len(suite.suite_code.splitlines()),
                    omitted_line_count=0,
                    provenance_notice="Generated test suite provenance.",
                )
            )
        requires_review = any(c.is_inferred and not c.is_user_confirmed for c in cases) or any(
            not a.resolved for a in ambiguities
        )
        return TestSuiteResponse(
            suite_id=suite.id,
            submission_id=suite.submission_id,
            suite_code=suite.suite_code,
            test_count=suite.test_count,
            partition_distribution=suite.partition_distribution,
            grounding_source=suite.grounding_source,
            grounding_summary=meta.get("grounding_summary", ""),
            user_constraints=meta.get("user_constraints"),
            is_user_confirmed=suite.is_user_confirmed,
            requires_user_review=requires_review,
            validation=validation,
            cases=cases,
            inapplicable_partitions=inapplicable,
            ambiguities=ambiguities,
            provenance=provenance,
            ai_available=ai_available,
            error_detail=error_detail,
            created_at=suite.created_at,
        )

    async def generate_test_suite(
        self,
        req: TestGenerationRequest,
        session: AsyncSession,
    ) -> TestSuiteResponse:
        sub, source_code = await self._resolve_or_create_submission(
            session, req.submission_id, req.source_code
        )
        grounding = extract_grounding_context(source_code, req.user_constraints)

        ctx = context_assembler.assemble(
            model_name=ollama_client.default_model,
            source_code=source_code,
            focus_line=req.focus_line,
        )
        provenance = AIProvenance(
            is_ai_generated=True,
            model=ollama_client.default_model,
            context_scope=ctx.context_scope,  # type: ignore[arg-type]
            analyzed_line_range=ctx.analyzed_line_range,
            total_submission_lines=ctx.total_submission_lines,
            omitted_line_count=ctx.omitted_line_count,
            provenance_notice=ctx.provenance_notice,
            degraded_analyzers=ctx.degraded_analyzers,
            missing_context=ctx.missing_context,
            tokens_estimated=ctx.tokens_estimated,
        )

        system_prompt = prompt_registry.get_system_prompt(PromptTemplateKey.TEST_GEN_PREPARATION, ctx)
        user_prompt = prompt_registry.build_context_user_prompt(
            ctx,
            task_instruction=(
                f"{grounding.formatted_summary}\n\n"
                "Generate a comprehensive 5-partition Pytest suite (`NORMAL`, `BOUNDARY`, `INVALID`, `EMPTY_NULL`, `LARGE_INPUT`) "
                "for the code in <source_code>. Import target symbols ONLY via `from submission import ...`. "
                "Ground every assertion explicitly, never invent unverified contracts silently, and report any ambiguities."
            ),
            expected_behavior=req.user_constraints,
        )
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        try:
            llm_out, meta = await ollama_client.generate_structured_json(
                messages=messages,
                schema_cls=TestGenerateLLMOutput,
                max_tokens=max(2048, min(3072, settings.OLLAMA_MAX_TOKENS * 3)),
            )
            provenance.model = meta.get("model", ollama_client.default_model)
            suite_code = strip_python_fences(llm_out.test_code)
            validation = test_suite_validator.validate(suite_code)

            # Bounded single syntax repair retry ONLY on SyntaxError (never rewrite security/tautology rejections silently)
            if not validation.ast_parsed:
                first_f = validation.findings[0] if validation.findings else None
                syn_msg = first_f.message if first_f else "SyntaxError"
                syn_line = first_f.line if first_f else 1
                code_lines = suite_code.splitlines()
                ctx_snippet = "\n".join(
                    f"{i + 1}: {code_lines[i]}"
                    for i in range(max(0, syn_line - 3), min(len(code_lines), syn_line + 2))
                )
                messages.append({"role": "assistant", "content": llm_out.model_dump_json()})
                messages.append({
                    "role": "user",
                    "content": (
                        f"The generated `test_code` failed Python ast.parse at line {syn_line}: {syn_msg}.\n"
                        f"Context around line {syn_line}:\n{ctx_snippet}\n"
                        "Repair only the syntax error (keeping tests compact and valid Python 3.10) and return valid JSON."
                    ),
                })
                llm_out, meta = await ollama_client.generate_structured_json(
                    messages=messages,
                    schema_cls=TestGenerateLLMOutput,
                    max_tokens=max(2048, min(3072, settings.OLLAMA_MAX_TOKENS * 3)),
                )
                provenance.model = meta.get("model", ollama_client.default_model)
                suite_code = strip_python_fences(llm_out.test_code)
                validation = test_suite_validator.validate(suite_code)

        except (OllamaUnavailableError, OllamaGenerationError) as exc:
            logger.warning("Test generation unavailable/failed: %s", exc)
            return TestSuiteResponse(
                suite_id=uuid.uuid4(),
                submission_id=sub.id,
                suite_code="",
                test_count=0,
                partition_distribution={"NORMAL": 0, "BOUNDARY": 0, "INVALID": 0, "EMPTY_NULL": 0, "LARGE_INPUT": 0},
                grounding_source="INFERRED_UNVERIFIED",
                grounding_summary="Test generation failed because Ollama is unavailable or returned an invalid output.",
                user_constraints=req.user_constraints,
                is_user_confirmed=False,
                requires_user_review=False,
                validation=TestValidationReport(status="REJECTED", is_valid=False, findings=[]),
                cases=[],
                inapplicable_partitions=[],
                ambiguities=[],
                provenance=provenance,
                ai_available=False,
                error_detail=str(exc),
                created_at=datetime.now(timezone.utc),
            )

        cases, ambiguities, inapplicable = _normalize_grounding_and_cases(llm_out, grounding, suite_code)
        dist = _compute_partition_distribution(cases)
        grounding_source = _compute_suite_grounding_source(cases)
        all_confirmed = bool(cases) and all(not c.is_inferred or c.is_user_confirmed for c in cases) and not ambiguities

        suite_repo = TestSuiteRepository(session)
        suite_row = GeneratedTestSuite(
            id=uuid.uuid4(),
            submission_id=sub.id,
            suite_code=suite_code,
            test_count=max(1, len(cases)),
            partition_distribution=dist,
            grounding_source=grounding_source,
            is_user_confirmed=all_confirmed,
            validation_status=validation.status,
            suite_metadata={
                "cases": [c.model_dump() for c in cases],
                "inapplicable_partitions": [ip.model_dump() for ip in inapplicable],
                "ambiguities": [a.model_dump() for a in ambiguities],
                "validation": validation.model_dump(),
                "grounding_summary": llm_out.grounding_summary or grounding.formatted_summary,
                "user_constraints": req.user_constraints,
                "provenance": provenance.model_dump(),
            },
        )
        saved = await suite_repo.create(suite_row)
        return self._suite_to_response(saved, validation=validation, provenance=provenance)

    async def get_suite(self, suite_id: uuid.UUID, session: AsyncSession) -> TestSuiteResponse:
        repo = TestSuiteRepository(session)
        suite = await repo.get_by_id(suite_id)
        if not suite:
            raise EntityNotFoundException("GeneratedTestSuite", suite_id)
        return self._suite_to_response(suite)

    async def list_suites_for_submission(
        self, submission_id: uuid.UUID, session: AsyncSession
    ) -> List[TestSuiteResponse]:
        repo = TestSuiteRepository(session)
        suites = await repo.list_by_submission(submission_id)
        return [self._suite_to_response(s) for s in suites]

    async def validate_suite(
        self,
        suite_id: uuid.UUID,
        inline_code: Optional[str],
        session: AsyncSession,
    ) -> TestValidationReport:
        repo = TestSuiteRepository(session)
        suite = await repo.get_by_id(suite_id)
        if not suite:
            raise EntityNotFoundException("GeneratedTestSuite", suite_id)

        target_code = inline_code if inline_code is not None else suite.suite_code
        report = test_suite_validator.validate(target_code)
        if inline_code is None:
            suite.validation_status = report.status
            meta = dict(suite.suite_metadata or {})
            meta["validation"] = report.model_dump()
            suite.suite_metadata = meta
            await session.flush()
        return report

    async def clarify_ambiguities(
        self,
        suite_id: uuid.UUID,
        req: ClarifyAmbiguityRequest,
        session: AsyncSession,
    ) -> TestSuiteResponse:
        repo = TestSuiteRepository(session)
        sub_repo = SubmissionRepository(session)
        suite = await repo.get_by_id(suite_id)
        if not suite:
            raise EntityNotFoundException("GeneratedTestSuite", suite_id)

        sub = await sub_repo.get_by_id(suite.submission_id)
        source_code = req.source_code or (sub.source_code if sub else "")
        grounding = extract_grounding_context(source_code, req.user_context)
        ctx = context_assembler.assemble(model_name=ollama_client.default_model, source_code=source_code)

        system_prompt = (
            f"{prompt_registry.UNTRUSTED_SECURITY_PREAMBLE}\n"
            "You inspect Python source code and a generated Pytest suite to identify any ambiguous or undocumented expected behaviors. "
            "Respond strictly in JSON matching `{ambiguities: [{target_function, ambiguity_description, clarification_question, inferred_expectation, affected_test_names}]}`."
        )
        user_prompt = prompt_registry.build_context_user_prompt(
            ctx,
            task_instruction=(
                f"{grounding.formatted_summary}\n\n"
                f"Generated test suite:\n```python\n{suite.suite_code}\n```\n"
                "Identify undocumented edge cases or inferred test assertions requiring developer confirmation."
            ),
            expected_behavior=req.user_context,
        )

        meta = dict(suite.suite_metadata or {})
        existing_ambs = [AmbiguousBehaviorItem(**a) for a in meta.get("ambiguities", [])]
        cases = [GeneratedTestCaseSpec(**c) for c in meta.get("cases", [])]

        try:
            llm_out, _ = await ollama_client.generate_structured_json(
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                schema_cls=LLMClarificationOutput,
            )
            new_ambs = [
                AmbiguousBehaviorItem(
                    target_function=a.target_function,
                    ambiguity_description=a.ambiguity_description,
                    clarification_question=a.clarification_question,
                    inferred_expectation=a.inferred_expectation,
                    affected_test_names=list(a.affected_test_names),
                    resolved=False,
                )
                for a in llm_out.ambiguities
            ]
            if new_ambs:
                existing_ambs = new_ambs
                affected = {tn for a in new_ambs for tn in a.affected_test_names}
                for c in cases:
                    if c.name in affected and not c.is_user_confirmed:
                        c.is_inferred = True
                        c.provenance = "INFERRED / UNVERIFIED"
        except (OllamaUnavailableError, OllamaGenerationError):
            if not existing_ambs:
                for c in cases:
                    if c.is_inferred:
                        existing_ambs.append(
                            AmbiguousBehaviorItem(
                                target_function=c.target_function,
                                ambiguity_description=f"Contract for '{c.name}' is not explicitly documented.",
                                clarification_question=f"Confirm expected behavior for `{c.name}` ({c.input_description}): is `{c.expected_behavior}` intended?",
                                inferred_expectation=c.expected_behavior,
                                affected_test_names=[c.name],
                                resolved=False,
                            )
                        )

        meta["ambiguities"] = [a.model_dump() for a in existing_ambs]
        meta["cases"] = [c.model_dump() for c in cases]
        suite.suite_metadata = meta
        suite.grounding_source = _compute_suite_grounding_source(cases)
        await session.flush()
        return self._suite_to_response(suite)

    async def confirm_expectations(
        self,
        suite_id: uuid.UUID,
        req: ConfirmExpectationsRequest,
        session: AsyncSession,
    ) -> TestSuiteResponse:
        repo = TestSuiteRepository(session)
        suite = await repo.get_by_id(suite_id)
        if not suite:
            raise EntityNotFoundException("GeneratedTestSuite", suite_id)

        meta = dict(suite.suite_metadata or {})
        cases = [GeneratedTestCaseSpec(**c) for c in meta.get("cases", [])]
        ambiguities = [AmbiguousBehaviorItem(**a) for a in meta.get("ambiguities", [])]

        confirmed_names = set(req.confirmed_test_names)
        for amb in ambiguities:
            ans = req.clarification_answers.get(amb.id)
            if ans is not None and ans.strip():
                amb.resolved = True
                amb.confirmed_expectation = ans.strip()
                confirmed_names.update(amb.affected_test_names)
            elif req.confirm_all_inferred:
                amb.resolved = True
                amb.confirmed_expectation = amb.inferred_expectation

        for c in cases:
            if req.confirm_all_inferred or c.name in confirmed_names:
                if c.is_inferred or not c.is_user_confirmed:
                    c.is_inferred = False
                    c.is_user_confirmed = True
                    c.provenance = "USER_CONFIRMED"
                    c.grounding_reference = f"Explicitly confirmed by user ({c.grounding_reference})"

        if req.updated_user_constraints:
            meta["user_constraints"] = req.updated_user_constraints.strip()

        meta["cases"] = [c.model_dump() for c in cases]
        meta["ambiguities"] = [a.model_dump() for a in ambiguities]
        suite.suite_metadata = meta
        suite.grounding_source = _compute_suite_grounding_source(cases)
        suite.is_user_confirmed = all((not c.is_inferred) or c.is_user_confirmed for c in cases) and all(
            a.resolved for a in ambiguities
        )
        await session.flush()
        return self._suite_to_response(suite)

    async def execute_test_suite(
        self,
        req: TestExecutionRequest,
        session: AsyncSession,
    ) -> TestExecutionResponse:
        suite_repo = TestSuiteRepository(session)
        sub_repo = SubmissionRepository(session)
        exec_repo = ExecutionRepository(session)
        result_repo = TestResultRepository(session)

        suite = await suite_repo.get_by_id(req.suite_id)
        if not suite:
            raise EntityNotFoundException("GeneratedTestSuite", req.suite_id)

        # Gate execution strictly behind AST validator
        validation = test_suite_validator.validate(suite.suite_code)
        if not validation.is_valid:
            details = "; ".join(f"[{f.rule_id} L{f.line}] {f.message}" for f in validation.findings[:3])
            raise ValidationException(
                f"Test suite failed AST validation and cannot execute in sandbox: {details}"
            )

        target_submission_id = req.submission_id or suite.submission_id
        if req.source_code is not None:
            target_code = req.source_code
        else:
            sub = await sub_repo.get_by_id(target_submission_id)
            if not sub:
                raise EntityNotFoundException("CodeSubmission", target_submission_id)
            target_code = sub.source_code

        docker_res = await execution_service.execute_pytest_bundle(
            submission_code=target_code,
            test_code=suite.suite_code,
            timeout_seconds=req.timeout_seconds,
            memory_limit=req.memory_limit,
        )

        meta = suite.suite_metadata or {}
        case_specs = [GeneratedTestCaseSpec(**c) for c in meta.get("cases", [])]
        parsed = parse_pytest_docker_output(
            docker_res=docker_res,
            suite_id=suite.id,
            submission_id=target_submission_id,
            suite_code=suite.suite_code,
            case_specs=case_specs,
            pytest_exit_code=docker_res.exit_code,
        )

        # Persist ExecutionRun + individual TestResult rows cleanly
        exec_status_for_db = docker_res.status
        if exec_status_for_db not in ("SUCCESS", "RUNTIME_ERROR", "TIMEOUT", "OOM", "UNKNOWN_TERMINATION", "CONTAINER_FAILURE"):
            exec_status_for_db = "RUNTIME_ERROR"

        saved_exec = await exec_repo.create_execution(
            ExecutionRunCreate(
                submission_id=target_submission_id,
                status=exec_status_for_db,
                exit_code=docker_res.exit_code,
                stdout=parsed.stdout,
                stderr=parsed.stderr,
                duration_ms=docker_res.duration_ms,
                is_truncated=docker_res.is_truncated,
                oom_killed=docker_res.oom_killed,
                timed_out=docker_res.timed_out,
                container_id=docker_res.container_id,
            )
        )
        parsed.execution_id = saved_exec.id

        db_results: List[TestResult] = []
        for item in parsed.results:
            db_results.append(
                TestResult(
                    id=uuid.uuid4(),
                    test_suite_id=suite.id,
                    execution_run_id=saved_exec.id,
                    test_name=item.test_name[:255],
                    partition_name=to_db_partition(item.partition),
                    status=item.status,
                    assertion_message=item.failure_reason,
                    duration_ms=Decimal(str(round(item.duration_ms, 2))),
                    assertion_provenance=item.assertion_provenance,
                    is_inferred=item.is_inferred,
                    is_user_confirmed=item.is_user_confirmed,
                    expected_value=item.expected_value,
                    actual_value=item.actual_value,
                    source_line=item.source_line,
                    traceback=item.traceback,
                )
            )
        await result_repo.replace_for_suite(suite.id, db_results)
        return parsed

    async def get_suite_results(
        self, suite_id: uuid.UUID, session: AsyncSession
    ) -> List[Dict[str, object]]:
        suite_repo = TestSuiteRepository(session)
        suite = await suite_repo.get_by_id(suite_id)
        if not suite:
            raise EntityNotFoundException("GeneratedTestSuite", suite_id)

        result_repo = TestResultRepository(session)
        rows = await result_repo.list_by_suite(suite_id)
        return [
            {
                "id": str(r.id),
                "test_suite_id": str(r.test_suite_id),
                "execution_run_id": str(r.execution_run_id) if r.execution_run_id else None,
                "test_name": r.test_name,
                "partition": to_api_partition(r.partition_name),
                "status": r.status,
                "failure_reason": r.assertion_message,
                "duration_ms": float(r.duration_ms),
                "assertion_provenance": r.assertion_provenance,
                "is_inferred": r.is_inferred,
                "is_user_confirmed": r.is_user_confirmed,
                "expected_value": r.expected_value,
                "actual_value": r.actual_value,
                "source_line": r.source_line,
                "traceback": r.traceback,
                "created_at": r.created_at,
            }
            for r in rows
        ]


testing_service = CodeSenseTestingService()
