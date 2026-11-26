import ast
import base64
import re
import uuid
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

from app.services.docker_runner import DockerExecutionResult
from app.services.testing.schemas import (
    CanonicalPartition,
    GeneratedTestCaseSpec,
    TestCaseExecutionResult,
    TestExecutionResponse,
    to_api_partition,
)

JUNIT_START_MARKER = "__CODESENSE_JUNIT_B64_START__"
JUNIT_END_MARKER = "__CODESENSE_JUNIT_B64_END__"


def _extract_test_line_map(suite_code: str) -> Dict[str, int]:
    line_map: Dict[str, int] = {}
    try:
        tree = ast.parse(suite_code)
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
                line_map[node.name] = node.lineno
    except Exception:
        pass
    return line_map


def _extract_assertion_values(failure_text: str) -> Tuple[Optional[str], Optional[str]]:
    """Extract Expected vs Actual values from standard Pytest failure output when present."""
    if not failure_text:
        return None, None
    # Prefer evaluated Pytest `E       assert <actual> == <expected>` line over source `> assert ...`
    eval_eq = re.search(r"^\s*E\s+assert\s+(.+?)\s*==\s*(.+?)\s*$", failure_text, re.MULTILINE)
    if eval_eq:
        return eval_eq.group(2).strip(), eval_eq.group(1).strip()

    eq_match = re.search(r"^\s*>?\s*assert\s+(.+?)\s*==\s*(.+?)\s*$", failure_text, re.MULTILINE)
    if eq_match:
        return eq_match.group(2).strip(), eq_match.group(1).strip()

    assert_line = re.search(r"AssertionError:\s*(.+)", failure_text)
    if assert_line:
        return None, assert_line.group(1).strip()

    # Check pytest `+  ...` vs `-  ...` where lines
    minus = re.search(r"^E\s+-\s+(.+)$", failure_text, re.MULTILINE)
    plus = re.search(r"^E\s+\+\s+(.+)$", failure_text, re.MULTILINE)
    if minus or plus:
        return (
            minus.group(1).strip() if minus else None,
            plus.group(1).strip() if plus else None,
        )
    return None, None


def strip_junit_marker(stdout: str) -> Tuple[str, Optional[str]]:
    """Separate clean user stdout from embedded base64 JUnit XML."""
    start_idx = stdout.find(JUNIT_START_MARKER)
    if start_idx == -1:
        return stdout, None
    end_idx = stdout.find(JUNIT_END_MARKER, start_idx)
    if end_idx == -1:
        return stdout[:start_idx].rstrip(), None

    b64_payload = stdout[start_idx + len(JUNIT_START_MARKER) : end_idx].strip()
    clean_stdout = (stdout[:start_idx] + stdout[end_idx + len(JUNIT_END_MARKER) :]).strip()
    try:
        xml_str = base64.b64decode(b64_payload.encode("ascii")).decode("utf-8", errors="replace")
        return clean_stdout, xml_str
    except Exception:
        return clean_stdout, None


def _classify_non_assertion_error(raw_text: str) -> str:
    lowered = raw_text.lower()
    if "syntaxerror" in lowered or "indentationerror" in lowered:
        return "SYNTAX_ERROR"
    if "importerror" in lowered or "modulenotfounderror" in lowered:
        return "IMPORT_ERROR"
    if "error collecting" in lowered or "collection" in lowered or "no tests ran" in lowered:
        return "COLLECTION_ERROR"
    return "COLLECTION_ERROR"


def _infer_partition_from_name(test_name: str) -> CanonicalPartition:
    upper = test_name.upper()
    if "BOUNDARY" in upper or "EDGE" in upper:
        return "BOUNDARY"
    if "INVALID" in upper or "ERROR" in upper or "RAISES" in upper:
        return "INVALID"
    if "EMPTY" in upper or "NULL" in upper or "NONE" in upper:
        return "EMPTY_NULL"
    if "LARGE" in upper or "SCALE" in upper or "NESTED" in upper:
        return "LARGE_INPUT"
    return "NORMAL"


def parse_pytest_docker_output(
    docker_res: DockerExecutionResult,
    suite_id: uuid.UUID,
    submission_id: uuid.UUID,
    suite_code: str,
    case_specs: List[GeneratedTestCaseSpec],
    pytest_exit_code: Optional[int] = None,
) -> TestExecutionResponse:
    """Parse structured JUnit XML + Pytest exit diagnostics into TestExecutionResponse."""
    clean_stdout, xml_str = strip_junit_marker(docker_res.stdout or "")
    combined_logs = f"{clean_stdout}\n{docker_res.stderr or ''}".strip()
    line_map = _extract_test_line_map(suite_code)
    spec_by_name: Dict[str, GeneratedTestCaseSpec] = {c.name: c for c in case_specs}

    sandbox_details = {
        "image": "codesense-runner:latest",
        "user_uid": 1000,
        "network": "none",
        "read_only_root": True,
        "soft_timeout_s": 5.0,
        "hard_timeout_s": 5.5,
        "memory_limit": "256m",
        "pids_limit": 32,
        "container_id": docker_res.container_id,
    }

    now = datetime.now(timezone.utc)

    # Infrastructure or container-level hard termination states
    if docker_res.oom_killed or docker_res.status == "OOM":
        results = _build_terminated_results(case_specs, "ERROR", "OOMKilled: exceeded 256MB memory limit", line_map)
        return TestExecutionResponse(
            execution_id=docker_res.execution_id,
            suite_id=suite_id,
            submission_id=submission_id,
            status="OOM",
            total_tests=len(results),
            error_tests=len(results),
            duration_ms=float(docker_res.duration_ms),
            stdout=clean_stdout,
            stderr=docker_res.stderr,
            is_truncated=docker_res.is_truncated,
            timed_out=False,
            oom_killed=True,
            infrastructure_or_collection_error="Container terminated by kernel OOM killer (256MB limit).",
            results=results,
            sandbox_details=sandbox_details,
            created_at=now,
        )

    if docker_res.timed_out or docker_res.status == "TIMEOUT":
        results = _build_terminated_results(case_specs, "TIMEOUT", "Execution exceeded 5.0s sandbox timeout", line_map)
        return TestExecutionResponse(
            execution_id=docker_res.execution_id,
            suite_id=suite_id,
            submission_id=submission_id,
            status="TIMEOUT",
            total_tests=len(results),
            timeout_tests=len(results),
            duration_ms=float(docker_res.duration_ms),
            stdout=clean_stdout,
            stderr=docker_res.stderr,
            is_truncated=docker_res.is_truncated,
            timed_out=True,
            oom_killed=False,
            infrastructure_or_collection_error="Pytest execution timed out inside sandbox.",
            results=results,
            sandbox_details=sandbox_details,
            created_at=now,
        )

    if docker_res.status == "UNKNOWN_TERMINATION":
        results = _build_terminated_results(case_specs, "ERROR", "External SIGKILL terminated test container", line_map)
        return TestExecutionResponse(
            execution_id=docker_res.execution_id,
            suite_id=suite_id,
            submission_id=submission_id,
            status="UNKNOWN_TERMINATION",
            total_tests=len(results),
            error_tests=len(results),
            duration_ms=float(docker_res.duration_ms),
            stdout=clean_stdout,
            stderr=docker_res.stderr,
            is_truncated=docker_res.is_truncated,
            timed_out=False,
            oom_killed=False,
            infrastructure_or_collection_error="Container terminated with exit code 137 without OOM or timeout.",
            results=results,
            sandbox_details=sandbox_details,
            created_at=now,
        )

    if docker_res.exit_code == -1 or "Container execution error:" in (docker_res.stderr or ""):
        return TestExecutionResponse(
            execution_id=docker_res.execution_id,
            suite_id=suite_id,
            submission_id=submission_id,
            status="INFRASTRUCTURE_ERROR",
            duration_ms=float(docker_res.duration_ms),
            stdout=clean_stdout,
            stderr=docker_res.stderr,
            is_truncated=docker_res.is_truncated,
            infrastructure_or_collection_error=docker_res.stderr or "Docker sandbox invocation error.",
            sandbox_details=sandbox_details,
            created_at=now,
        )

    # Parse JUnit XML if available
    if xml_str:
        try:
            root = ET.fromstring(xml_str)
            testcases = root.findall(".//testcase")
            parsed_results: List[TestCaseExecutionResult] = []
            passed = failed = errors = skipped = 0

            for idx, tc in enumerate(testcases):
                raw_name = tc.attrib.get("name", f"test_case_{idx}")
                base_name = raw_name.split("[")[0]
                duration_s = float(tc.attrib.get("time", "0") or 0.0)
                dur_ms = round(duration_s * 1000.0, 2)

                spec = spec_by_name.get(base_name) or spec_by_name.get(raw_name)
                partition = to_api_partition(spec.partition) if spec else _infer_partition_from_name(base_name)
                src_line = (spec.line_number if spec and spec.line_number else None) or line_map.get(base_name)
                prov = spec.provenance if spec else "INFERRED / UNVERIFIED"
                is_inferred = spec.is_inferred if spec else True
                is_conf = spec.is_user_confirmed if spec else False

                failure_el = tc.find("failure")
                error_el = tc.find("error")
                skipped_el = tc.find("skipped")

                if failure_el is not None:
                    failed += 1
                    msg = failure_el.attrib.get("message", "Assertion failed")
                    tb = (failure_el.text or "").strip()
                    exp_v, act_v = _extract_assertion_values(f"{msg}\n{tb}")
                    parsed_results.append(
                        TestCaseExecutionResult(
                            id=f"res-{idx}-{raw_name}",
                            test_name=raw_name,
                            partition=partition,
                            status="FAILED",
                            duration_ms=dur_ms,
                            source_line=src_line,
                            failure_reason=msg,
                            expected_value=exp_v or (spec.expected_behavior if spec else None),
                            actual_value=act_v,
                            traceback=tb or msg,
                            assertion_provenance=prov,
                            is_inferred=is_inferred,
                            is_user_confirmed=is_conf,
                        )
                    )
                elif error_el is not None:
                    errors += 1
                    msg = error_el.attrib.get("message", "Collection/Execution error")
                    tb = (error_el.text or "").strip()
                    parsed_results.append(
                        TestCaseExecutionResult(
                            id=f"res-{idx}-{raw_name}",
                            test_name=raw_name,
                            partition=partition,
                            status="ERROR",
                            duration_ms=dur_ms,
                            source_line=src_line,
                            failure_reason=msg,
                            traceback=tb or msg,
                            assertion_provenance=prov,
                            is_inferred=is_inferred,
                            is_user_confirmed=is_conf,
                        )
                    )
                elif skipped_el is not None:
                    skipped += 1
                    msg = skipped_el.attrib.get("message", "Skipped")
                    parsed_results.append(
                        TestCaseExecutionResult(
                            id=f"res-{idx}-{raw_name}",
                            test_name=raw_name,
                            partition=partition,
                            status="SKIPPED",
                            duration_ms=dur_ms,
                            source_line=src_line,
                            failure_reason=msg,
                            assertion_provenance=prov,
                            is_inferred=is_inferred,
                            is_user_confirmed=is_conf,
                        )
                    )
                else:
                    passed += 1
                    parsed_results.append(
                        TestCaseExecutionResult(
                            id=f"res-{idx}-{raw_name}",
                            test_name=raw_name,
                            partition=partition,
                            status="PASSED",
                            duration_ms=dur_ms,
                            source_line=src_line,
                            expected_value=spec.expected_behavior if spec else None,
                            actual_value=spec.expected_behavior if spec else "Assertion passed",
                            assertion_provenance=prov,
                            is_inferred=is_inferred,
                            is_user_confirmed=is_conf,
                        )
                    )

            total = len(parsed_results)
            if total == 0:
                err_kind = _classify_non_assertion_error(combined_logs)
                return TestExecutionResponse(
                    execution_id=docker_res.execution_id,
                    suite_id=suite_id,
                    submission_id=submission_id,
                    status=err_kind,  # type: ignore[arg-type]
                    total_tests=0,
                    error_tests=1,
                    duration_ms=float(docker_res.duration_ms),
                    stdout=clean_stdout,
                    stderr=docker_res.stderr,
                    is_truncated=docker_res.is_truncated,
                    infrastructure_or_collection_error=combined_logs or "No test cases collected by Pytest.",
                    results=[],
                    sandbox_details=sandbox_details,
                    created_at=now,
                )

            # Determine suite-level status cleanly
            suite_status = "COMPLETED"
            infra_err = None
            if errors > 0 and failed == 0 and passed == 0:
                suite_status = _classify_non_assertion_error(combined_logs)
                infra_err = parsed_results[0].failure_reason

            return TestExecutionResponse(
                execution_id=docker_res.execution_id,
                suite_id=suite_id,
                submission_id=submission_id,
                status=suite_status,  # type: ignore[arg-type]
                total_tests=total,
                passed_tests=passed,
                failed_tests=failed,
                error_tests=errors,
                skipped_tests=skipped,
                timeout_tests=0,
                duration_ms=float(docker_res.duration_ms),
                stdout=clean_stdout,
                stderr=docker_res.stderr,
                is_truncated=docker_res.is_truncated,
                timed_out=False,
                oom_killed=False,
                infrastructure_or_collection_error=infra_err,
                results=parsed_results,
                sandbox_details=sandbox_details,
                created_at=now,
            )
        except ET.ParseError:
            pass

    # Fallback when JUnit XML was missing or truncated due to >64KB output or collection crash
    err_kind = _classify_non_assertion_error(combined_logs)
    fallback_results = _build_terminated_results(
        case_specs,
        "ERROR",
        "Pytest failed prior to completing structured XML report (possible collection, import, syntax error, or 64KB output truncation).",
        line_map,
    )
    return TestExecutionResponse(
        execution_id=docker_res.execution_id,
        suite_id=suite_id,
        submission_id=submission_id,
        status=err_kind,  # type: ignore[arg-type]
        total_tests=len(fallback_results),
        error_tests=max(1, len(fallback_results)),
        duration_ms=float(docker_res.duration_ms),
        stdout=clean_stdout,
        stderr=docker_res.stderr,
        is_truncated=docker_res.is_truncated,
        infrastructure_or_collection_error=combined_logs[:1000] if combined_logs else "Pytest collection/execution error.",
        results=fallback_results,
        sandbox_details=sandbox_details,
        created_at=now,
    )


def _build_terminated_results(
    case_specs: List[GeneratedTestCaseSpec],
    status: str,
    reason: str,
    line_map: Dict[str, int],
) -> List[TestCaseExecutionResult]:
    out: List[TestCaseExecutionResult] = []
    for idx, spec in enumerate(case_specs):
        out.append(
            TestCaseExecutionResult(
                id=f"term-{idx}-{spec.name}",
                test_name=spec.name,
                partition=to_api_partition(spec.partition),
                status=status,  # type: ignore[arg-type]
                duration_ms=0.0,
                source_line=spec.line_number or line_map.get(spec.name),
                failure_reason=reason,
                assertion_provenance=spec.provenance,
                is_inferred=spec.is_inferred,
                is_user_confirmed=spec.is_user_confirmed,
            )
        )
    return out
