import ast
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import EntityNotFoundException, ValidationException
from app.models.patch import CodePatch, PatchVerificationRun
from app.repositories.execution_repo import ExecutionRepository
from app.repositories.patch_repo import PatchRepository
from app.repositories.submission_repo import SubmissionRepository
from app.repositories.testing_repo import PatchVerificationRepository, TestSuiteRepository
from app.schemas.execution import ExecutionRunCreate
from app.services.docker_runner import execution_service
from app.services.testing.parser import parse_pytest_docker_output
from app.services.testing.schemas import (
    PATCH_VERIFICATION_DEFINITION,
    PATCH_VERIFICATION_LIMITATIONS,
    GeneratedTestCaseSpec,
    PatchVerificationRequest,
    PatchVerificationResponse,
    PatchVerificationSummaryCounts,
    RegressionObservation,
    TestExecutionResponse,
    TestTransitionRecord,
    to_api_partition,
)
from app.services.testing.validator import test_suite_validator

FAIL_LIKE_STATUSES = {"FAILED", "ERROR", "TIMEOUT"}


class PatchVerificationService:
    """Runs pre-patch and post-patch sandboxed test executions against a fixed test suite."""

    async def verify_patch(
        self,
        req: PatchVerificationRequest,
        session: AsyncSession,
    ) -> PatchVerificationResponse:
        suite_repo = TestSuiteRepository(session)
        patch_repo = PatchRepository(session)
        sub_repo = SubmissionRepository(session)
        exec_repo = ExecutionRepository(session)
        ver_repo = PatchVerificationRepository(session)

        suite = await suite_repo.get_by_id(req.test_suite_id)
        if not suite:
            raise EntityNotFoundException("GeneratedTestSuite", req.test_suite_id)

        validation = test_suite_validator.validate(suite.suite_code)
        if not validation.is_valid:
            details = "; ".join(f"[{f.rule_id}] {f.message}" for f in validation.findings[:3])
            raise ValidationException(
                f"Cannot verify patch: test suite failed AST validation ({details})."
            )

        patch_row: Optional[CodePatch] = None
        if req.patch_id is not None:
            patch_row = await patch_repo.get_by_id(req.patch_id)
            if not patch_row:
                raise EntityNotFoundException("CodePatch", req.patch_id)
        elif req.submission_id is not None:
            patch_row = await patch_repo.get_latest_by_submission(req.submission_id)

        if patch_row is None and not req.patched_code:
            raise ValidationException("Either a valid 'patch_id' or inline 'patched_code' is required.")

        patched_code = req.patched_code if req.patched_code else patch_row.patched_code  # type: ignore[union-attr]
        try:
            ast.parse(patched_code)
        except SyntaxError as exc:
            raise ValidationException(f"Patched code failed ast.parse at line {exc.lineno}: {exc.msg}")

        target_submission_id = (
            req.submission_id
            or (patch_row.submission_id if patch_row is not None else suite.submission_id)
        )
        sub = await sub_repo.get_by_id(target_submission_id)
        if not sub:
            raise EntityNotFoundException("CodeSubmission", target_submission_id)
        original_code = sub.source_code

        # Ensure a CodePatch record exists if inline patched_code was supplied cleanly
        if patch_row is None:
            patch_row = await patch_repo.create(
                CodePatch(
                    id=uuid.uuid4(),
                    submission_id=target_submission_id,
                    root_cause="Inline patch verification target",
                    fix_explanation="Evaluated via automated verification endpoint.",
                    patched_code=patched_code,
                    unified_diff="--- inline patch ---",
                    status="SYNTAX_VALIDATED",
                    ast_validated=True,
                )
            )

        case_specs = [
            GeneratedTestCaseSpec(**c)
            for c in (suite.suite_metadata or {}).get("cases", [])
        ]

        # 1. Execute ORIGINAL code against the fixed suite
        pre_docker = await execution_service.execute_pytest_bundle(
            submission_code=original_code,
            test_code=suite.suite_code,
        )
        pre_parsed: TestExecutionResponse = parse_pytest_docker_output(
            docker_res=pre_docker,
            suite_id=suite.id,
            submission_id=target_submission_id,
            suite_code=suite.suite_code,
            case_specs=case_specs,
            pytest_exit_code=pre_docker.exit_code,
        )
        pre_exec_db = await exec_repo.create_execution(
            ExecutionRunCreate(
                submission_id=target_submission_id,
                status=pre_docker.status if pre_docker.status in ("SUCCESS", "RUNTIME_ERROR", "TIMEOUT", "OOM", "UNKNOWN_TERMINATION", "CONTAINER_FAILURE") else "RUNTIME_ERROR",
                exit_code=pre_docker.exit_code,
                stdout=pre_parsed.stdout,
                stderr=pre_parsed.stderr,
                duration_ms=pre_docker.duration_ms,
                is_truncated=pre_docker.is_truncated,
                oom_killed=pre_docker.oom_killed,
                timed_out=pre_docker.timed_out,
                container_id=pre_docker.container_id,
            )
        )
        pre_executed_at = datetime.now(timezone.utc)

        # 2. Execute PATCHED code against the EXACT SAME fixed suite
        post_docker = await execution_service.execute_pytest_bundle(
            submission_code=patched_code,
            test_code=suite.suite_code,
        )
        post_parsed: TestExecutionResponse = parse_pytest_docker_output(
            docker_res=post_docker,
            suite_id=suite.id,
            submission_id=target_submission_id,
            suite_code=suite.suite_code,
            case_specs=case_specs,
            pytest_exit_code=post_docker.exit_code,
        )
        post_exec_db = await exec_repo.create_execution(
            ExecutionRunCreate(
                submission_id=target_submission_id,
                status=post_docker.status if post_docker.status in ("SUCCESS", "RUNTIME_ERROR", "TIMEOUT", "OOM", "UNKNOWN_TERMINATION", "CONTAINER_FAILURE") else "RUNTIME_ERROR",
                exit_code=post_docker.exit_code,
                stdout=post_parsed.stdout,
                stderr=post_parsed.stderr,
                duration_ms=post_docker.duration_ms,
                is_truncated=post_docker.is_truncated,
                oom_killed=post_docker.oom_killed,
                timed_out=post_docker.timed_out,
                container_id=post_docker.container_id,
            )
        )
        post_executed_at = datetime.now(timezone.utc)

        # 3. Deterministic per-test comparison
        pre_map = {r.test_name: r for r in pre_parsed.results}
        post_map = {r.test_name: r for r in post_parsed.results}
        all_names = list(dict.fromkeys(list(pre_map.keys()) + list(post_map.keys())))

        newly_passing: List[str] = []
        newly_failing: List[str] = []
        persistent_failures: List[str] = []
        regressions: List[RegressionObservation] = []
        transitions: List[TestTransitionRecord] = []

        for name in all_names:
            pre_r = pre_map.get(name)
            post_r = post_map.get(name)
            pre_status = pre_r.status if pre_r else "ERROR"
            post_status = post_r.status if post_r else "ERROR"
            ref = post_r or pre_r
            partition = to_api_partition(ref.partition if ref else "NORMAL")
            prov = ref.assertion_provenance if ref else "INFERRED / UNVERIFIED"
            is_inf = ref.is_inferred if ref else False

            if pre_status in FAIL_LIKE_STATUSES and post_status == "PASSED":
                t_type = "FIXED"
                newly_passing.append(name)
            elif pre_status == "PASSED" and post_status in FAIL_LIKE_STATUSES:
                t_type = "REGRESSION"
                newly_failing.append(name)
                regressions.append(
                    RegressionObservation(
                        test_name=name,
                        partition=partition,
                        pre_status=pre_status,
                        post_status=post_status,
                        failure_reason=post_r.failure_reason if post_r else None,
                    )
                )
            elif pre_status in FAIL_LIKE_STATUSES and post_status in FAIL_LIKE_STATUSES:
                t_type = "STILL_FAILING"
                persistent_failures.append(name)
            elif pre_status == "PASSED" and post_status == "PASSED":
                t_type = "STILL_PASSING"
            else:
                t_type = "ERROR_CHANGED"

            transitions.append(
                TestTransitionRecord(
                    test_name=name,
                    partition=partition,
                    pre_status=pre_status,
                    post_status=post_status,
                    transition_type=t_type,  # type: ignore[arg-type]
                    provenance=prov,
                    is_inferred=is_inf,
                )
            )

        has_unconfirmed_inferred = any(c.is_inferred and not c.is_user_confirmed for c in case_specs) or (
            suite.grounding_source == "INFERRED_UNVERIFIED" and not suite.is_user_confirmed
        )

        verified = (
            post_parsed.status == "COMPLETED"
            and len(regressions) == 0
            and post_parsed.failed_tests == 0
            and post_parsed.error_tests == 0
            and post_parsed.timeout_tests == 0
            and post_parsed.passed_tests > 0
        )

        limitations = list(PATCH_VERIFICATION_LIMITATIONS)
        if has_unconfirmed_inferred:
            limitations.append(
                "Some expectations in the verification suite are labeled INFERRED / UNVERIFIED; unconfirmed assumptions limit verification strength."
            )

        if verified and patch_row.status in ("DRAFT", "SYNTAX_VALIDATED"):
            patch_row.status = "VERIFIED"

        pre_counts = PatchVerificationSummaryCounts(
            passed=pre_parsed.passed_tests,
            failed=pre_parsed.failed_tests,
            errors=pre_parsed.error_tests,
            skipped=pre_parsed.skipped_tests,
            timeouts=pre_parsed.timeout_tests,
            total=pre_parsed.total_tests,
        )
        post_counts = PatchVerificationSummaryCounts(
            passed=post_parsed.passed_tests,
            failed=post_parsed.failed_tests,
            errors=post_parsed.error_tests,
            skipped=post_parsed.skipped_tests,
            timeouts=post_parsed.timeout_tests,
            total=post_parsed.total_tests,
        )

        details_payload = {
            "pre_execution_id": str(pre_exec_db.id),
            "post_execution_id": str(post_exec_db.id),
            "pre_executed_at": pre_executed_at.isoformat(),
            "post_executed_at": post_executed_at.isoformat(),
            "pre_patch_results": pre_counts.model_dump(),
            "post_patch_results": post_counts.model_dump(),
            "newly_passing_tests": newly_passing,
            "newly_failing_tests": newly_failing,
            "persistent_failures": persistent_failures,
            "transitions": [t.model_dump() for t in transitions],
            "has_unconfirmed_inferred_expectations": has_unconfirmed_inferred,
            "disclaimer": PATCH_VERIFICATION_DEFINITION,
            "limitations": limitations,
        }

        saved_ver = await ver_repo.create(
            PatchVerificationRun(
                id=uuid.uuid4(),
                patch_id=patch_row.id,
                test_suite_id=suite.id,
                pre_passed_count=pre_parsed.passed_tests,
                pre_failed_count=pre_parsed.failed_tests + pre_parsed.error_tests + pre_parsed.timeout_tests,
                post_passed_count=post_parsed.passed_tests,
                post_failed_count=post_parsed.failed_tests + post_parsed.error_tests + post_parsed.timeout_tests,
                verified=verified,
                regressions_observed=[r.model_dump() for r in regressions],
                disclaimer_acknowledged=True,
                verification_details=details_payload,
            )
        )

        return PatchVerificationResponse(
            verification_id=saved_ver.id,
            patch_id=patch_row.id,
            test_suite_id=suite.id,
            verified=verified,
            pre_patch_results=pre_counts,
            post_patch_results=post_counts,
            pre_execution_id=pre_exec_db.id,
            post_execution_id=post_exec_db.id,
            pre_executed_at=pre_executed_at,
            post_executed_at=post_executed_at,
            newly_passing_tests=newly_passing,
            newly_failing_tests=newly_failing,
            persistent_failures=persistent_failures,
            regressions_observed=regressions,
            transitions=transitions,
            has_unconfirmed_inferred_expectations=has_unconfirmed_inferred,
            disclaimer=PATCH_VERIFICATION_DEFINITION,
            limitations=limitations,
            created_at=saved_ver.created_at,
        )

    async def list_verifications_for_patch(
        self,
        patch_id: uuid.UUID,
        session: AsyncSession,
    ) -> List[PatchVerificationResponse]:
        ver_repo = PatchVerificationRepository(session)
        rows = await ver_repo.list_by_patch(patch_id)
        responses: List[PatchVerificationResponse] = []
        for row in rows:
            d = row.verification_details or {}
            pre_raw = d.get("pre_patch_results", {"passed": row.pre_passed_count, "failed": row.pre_failed_count, "total": row.pre_passed_count + row.pre_failed_count})
            post_raw = d.get("post_patch_results", {"passed": row.post_passed_count, "failed": row.post_failed_count, "total": row.post_passed_count + row.post_failed_count})
            responses.append(
                PatchVerificationResponse(
                    verification_id=row.id,
                    patch_id=row.patch_id,
                    test_suite_id=row.test_suite_id,
                    verified=row.verified,
                    pre_patch_results=PatchVerificationSummaryCounts(**pre_raw),
                    post_patch_results=PatchVerificationSummaryCounts(**post_raw),
                    pre_execution_id=uuid.UUID(d["pre_execution_id"]) if d.get("pre_execution_id") else uuid.uuid4(),
                    post_execution_id=uuid.UUID(d["post_execution_id"]) if d.get("post_execution_id") else uuid.uuid4(),
                    pre_executed_at=datetime.fromisoformat(d["pre_executed_at"]) if d.get("pre_executed_at") else row.created_at,
                    post_executed_at=datetime.fromisoformat(d["post_executed_at"]) if d.get("post_executed_at") else row.created_at,
                    newly_passing_tests=list(d.get("newly_passing_tests", [])),
                    newly_failing_tests=list(d.get("newly_failing_tests", [])),
                    persistent_failures=list(d.get("persistent_failures", [])),
                    regressions_observed=[RegressionObservation(**r) for r in (row.regressions_observed or [])],
                    transitions=[TestTransitionRecord(**t) for t in d.get("transitions", [])],
                    has_unconfirmed_inferred_expectations=bool(d.get("has_unconfirmed_inferred_expectations", False)),
                    disclaimer=d.get("disclaimer", PATCH_VERIFICATION_DEFINITION),
                    limitations=list(d.get("limitations", PATCH_VERIFICATION_LIMITATIONS)),
                    created_at=row.created_at,
                )
            )
        return responses


patch_verification_service = PatchVerificationService()
