import base64
import uuid
from decimal import Decimal
from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient

from app.services.docker_runner import DockerExecutionResult
from app.services.testing.grounding import extract_grounding_context
from app.services.testing.parser import JUNIT_END_MARKER, JUNIT_START_MARKER, parse_pytest_docker_output
from app.services.testing.schemas import (
    LLMAmbiguityItem,
    LLMGeneratedCaseItem,
    LLMInapplicablePartitionItem,
    TestGenerateLLMOutput,
)
from app.services.testing.validator import test_suite_validator


# ---------------------------------------------------------------------------
# 1. Grounding Extractor Tests
# ---------------------------------------------------------------------------

def test_grounding_extracts_docstrings_type_hints_examples_and_constraints():
    code = '''"""Math utilities."""

def safe_divide(a: float, b: float) -> float:
    """Divide a by b cleanly.

    >>> safe_divide(10.0, 2.0)
    5.0
    """
    if b == 0:
        raise ValueError("Cannot divide by zero")
    return a / b

assert safe_divide(4.0, 2.0) == 2.0
'''
    ctx = extract_grounding_context(code, user_constraints="Return float; raise ValueError on b == 0.")
    assert ctx.syntax_valid is True
    assert ctx.has_any_docstring is True
    assert ctx.has_any_type_hints is True
    assert ctx.has_any_examples_or_asserts is True
    assert ctx.has_user_constraints is True
    assert len(ctx.targets) == 1
    assert "safe_divide(a: float, b: float) -> float" in ctx.targets[0].signature
    assert ">>> safe_divide(10.0, 2.0) => 5.0" in ctx.targets[0].doctest_examples
    assert "ValueError('Cannot divide by zero')" in ctx.targets[0].explicit_raises


def test_grounding_detects_undocumented_function():
    code = """def mystery(x, y):
    return x + y if x > 0 else y - x
"""
    ctx = extract_grounding_context(code)
    assert ctx.syntax_valid is True
    assert ctx.has_any_docstring is False
    assert ctx.has_any_type_hints is False
    assert ctx.has_any_examples_or_asserts is False
    assert ctx.has_user_constraints is False
    assert "MISSING (undocumented contract)" in ctx.formatted_summary


# ---------------------------------------------------------------------------
# 2. AST Test Validation & Tautology / Security Filtering Tests
# ---------------------------------------------------------------------------

def test_validator_accepts_clean_five_partition_suite():
    suite = """import pytest
from submission import binary_search

def test_normal_found():
    assert binary_search([1, 3, 5, 7], 5) == 2

def test_boundary_edges():
    assert binary_search([1], 1) == 0

def test_invalid_type():
    with pytest.raises(TypeError):
        binary_search(None, 1)

def test_empty_list():
    assert binary_search([], 5) == -1

def test_large_input():
    assert binary_search(list(range(1000)), 999) == 999
"""
    report = test_suite_validator.validate(suite)
    assert report.status == "VALID"
    assert report.is_valid is True
    assert report.ast_parsed is True
    assert report.tautologies_detected == 0
    assert report.security_violations == 0
    assert report.empty_tests_detected == 0
    assert len(report.validated_test_names) == 5


@pytest.mark.parametrize(
    "bad_assertion",
    [
        "assert True",
        "assert not False",
        "assert 1 == 1",
        "x = 42\n    assert x == x",
        "assert False is False",
        "arr = [1, 2]\n    assert len(arr) >= 0",
        "assert 2 > 1",
    ],
)
def test_validator_rejects_tautologies(bad_assertion):
    suite = f"""from submission import binary_search

def test_tautology():
    {bad_assertion}
"""
    report = test_suite_validator.validate(suite)
    assert report.status == "REJECTED"
    assert report.is_valid is False
    assert report.tautologies_detected >= 1
    assert any(f.rule_id == "TEST-TAU-001" for f in report.findings)


def test_validator_rejects_empty_and_syntax_error_tests():
    bad_syntax = "def test_broken(:\n    assert 1 == 2\n"
    syn_rep = test_suite_validator.validate(bad_syntax)
    assert syn_rep.status == "REJECTED"
    assert syn_rep.ast_parsed is False
    assert syn_rep.findings[0].rule_id == "AST-SYN-001"

    empty_fn = '''from submission import foo

def test_empty():
    """Does nothing."""
    pass
'''
    emp_rep = test_suite_validator.validate(empty_fn)
    assert emp_rep.status == "REJECTED"
    assert emp_rep.empty_tests_detected == 1
    assert any(f.rule_id == "TEST-STR-002" for f in emp_rep.findings)


@pytest.mark.parametrize(
    "malicious_snippet,expected_rule",
    [
        ("import os\n    x = os.environ.get('SECRET')", "TEST-SEC-001"),
        ("import subprocess\n    subprocess.run(['id'])", "TEST-SEC-001"),
        ("import socket\n    socket.socket()", "TEST-SEC-001"),
        ("open('/etc/passwd', 'r')", "TEST-SEC-003"),
        ("eval('1 + 1')", "TEST-SEC-002"),
        ("exec('import sys')", "TEST-SEC-002"),
    ],
)
def test_validator_rejects_suspicious_security_constructs_without_rewriting(malicious_snippet, expected_rule):
    suite = f"""from submission import add

def test_suspicious():
    {malicious_snippet}
    assert add(1, 2) == 3
"""
    report = test_suite_validator.validate(suite)
    assert report.status == "REJECTED"
    assert report.is_valid is False
    assert report.security_violations >= 1
    assert any(f.rule_id == expected_rule for f in report.findings)


# ---------------------------------------------------------------------------
# 3. API Generation, Provenance, Ambiguity & Confirmation Tests (Mocked LLM)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_api_test_generation_provenance_clarification_and_confirmation(client: AsyncClient):
    undocumented_code = """def calc_discount(price, tier):
    if tier == "GOLD":
        return price * 0.8
    return price
"""
    fake_llm_suite = TestGenerateLLMOutput(
        test_code="""import pytest
from submission import calc_discount

def test_normal_gold():
    assert calc_discount(100, "GOLD") == 80.0

def test_boundary_zero_price():
    assert calc_discount(0, "GOLD") == 0.0

def test_invalid_tier_behavior():
    # INFERRED / UNVERIFIED
    assert calc_discount(100, "UNKNOWN") == 100

def test_empty_tier():
    # INFERRED / UNVERIFIED
    assert calc_discount(100, "") == 100

def test_large_input_price():
    assert calc_discount(10**9, "GOLD") == 800000000.0
""",
        cases=[
            LLMGeneratedCaseItem(
                name="test_normal_gold",
                partition="NORMAL",
                target_function="calc_discount",
                input_description="price=100, tier='GOLD'",
                expected_behavior="80.0",
                grounding_basis="DOCSTRING",  # Deliberate false LLM claim on undocumented code
                is_inferred=False,
            ),
            LLMGeneratedCaseItem(
                name="test_boundary_zero_price",
                partition="BOUNDARY",
                target_function="calc_discount",
                input_description="price=0, tier='GOLD'",
                expected_behavior="0.0",
                grounding_basis="INFERRED",
                is_inferred=True,
            ),
            LLMGeneratedCaseItem(
                name="test_invalid_tier_behavior",
                partition="INVALID",
                target_function="calc_discount",
                input_description="price=100, tier='UNKNOWN'",
                expected_behavior="100",
                grounding_basis="INFERRED",
                is_inferred=True,
            ),
            LLMGeneratedCaseItem(
                name="test_empty_tier",
                partition="EMPTY_NULL",
                target_function="calc_discount",
                input_description="price=100, tier=''",
                expected_behavior="100",
                grounding_basis="INFERRED",
                is_inferred=True,
            ),
            LLMGeneratedCaseItem(
                name="test_large_input_price",
                partition="LARGE_INPUT",
                target_function="calc_discount",
                input_description="price=10**9, tier='GOLD'",
                expected_behavior="800000000.0",
                grounding_basis="INFERRED",
                is_inferred=True,
            ),
        ],
        ambiguities=[
            LLMAmbiguityItem(
                target_function="calc_discount",
                ambiguity_description="Unknown tier behavior is undocumented (raise ValueError vs no discount).",
                clarification_question="Should unknown discount tiers return full price or raise ValueError?",
                inferred_expectation="Returns original price without discount.",
                affected_test_names=["test_invalid_tier_behavior", "test_empty_tier"],
            )
        ],
        grounding_summary="No docstrings or type hints present; inferred from branches.",
    )

    with patch(
        "app.services.ai.ollama_client.ollama_client.generate_structured_json",
        new=AsyncMock(return_value=(fake_llm_suite, {"model": "qwen2.5-coder:3b"})),
    ):
        gen_res = await client.post(
            "/api/v1/tests/generate",
            json={"source_code": undocumented_code},
            headers={"host": "127.0.0.1:8000"},
        )
    assert gen_res.status_code == 200, gen_res.text
    data = gen_res.json()
    suite_id = data["suite_id"]

    # Anti-hallucination guard: false DOCSTRING claim must be downgraded to INFERRED / UNVERIFIED
    assert data["grounding_source"] == "INFERRED_UNVERIFIED"
    assert data["requires_user_review"] is True
    assert data["is_user_confirmed"] is False
    assert len(data["cases"]) == 5
    assert all(c["provenance"] == "INFERRED / UNVERIFIED" for c in data["cases"])
    assert data["partition_distribution"] == {
        "NORMAL": 1,
        "BOUNDARY": 1,
        "INVALID": 1,
        "EMPTY_NULL": 1,
        "LARGE_INPUT": 1,
    }
    assert len(data["ambiguities"]) == 1
    amb_id = data["ambiguities"][0]["id"]

    # Confirm inferred expectations explicitly via /confirm
    conf_res = await client.post(
        f"/api/v1/tests/{suite_id}/confirm",
        json={
            "confirm_all_inferred": True,
            "clarification_answers": {amb_id: "Verified: unknown tiers receive no discount."},
        },
        headers={"host": "127.0.0.1:8000"},
    )
    assert conf_res.status_code == 200, conf_res.text
    conf_data = conf_res.json()
    assert conf_data["is_user_confirmed"] is True
    assert conf_data["requires_user_review"] is False
    assert all(c["provenance"] == "USER_CONFIRMED" for c in conf_data["cases"])
    assert conf_data["ambiguities"][0]["resolved"] is True


@pytest.mark.asyncio
async def test_api_blocks_execution_of_rejected_tautological_suite(client: AsyncClient):
    taut_suite = TestGenerateLLMOutput(
        test_code="from submission import add\ndef test_fake():\n    assert True\n",
        cases=[
            LLMGeneratedCaseItem(
                name="test_fake",
                partition="NORMAL",
                target_function="add",
                expected_behavior="True",
                grounding_basis="INFERRED",
                is_inferred=True,
            )
        ],
    )
    with patch(
        "app.services.ai.ollama_client.ollama_client.generate_structured_json",
        new=AsyncMock(return_value=(taut_suite, {"model": "qwen2.5-coder:3b"})),
    ):
        gen_res = await client.post(
            "/api/v1/tests/generate",
            json={"source_code": "def add(a: int, b: int) -> int:\n    return a + b\n"},
            headers={"host": "127.0.0.1:8000"},
        )
    assert gen_res.status_code == 200
    suite_id = gen_res.json()["suite_id"]
    assert gen_res.json()["validation"]["status"] == "REJECTED"

    # Execution MUST be rejected with HTTP 422 Problem Details
    exec_res = await client.post(
        "/api/v1/tests/execute",
        json={"suite_id": suite_id},
        headers={"host": "127.0.0.1:8000"},
    )
    assert exec_res.status_code == 422


# ---------------------------------------------------------------------------
# 4. Parser Edge-Case Tests (Timeout, OOM, Truncation, Collection/Import Errors)
# ---------------------------------------------------------------------------

def test_parser_distinguishes_collection_import_timeout_and_truncation():
    sid = uuid.uuid4()
    sub_id = uuid.uuid4()

    # ImportError / Collection error
    import_err = DockerExecutionResult(
        execution_id=uuid.uuid4(),
        status="RUNTIME_ERROR",
        exit_code=2,
        stdout="ERROR collecting test_suite.py\nImportError: cannot import name 'missing_fn' from 'submission'",
        stderr="",
        duration_ms=Decimal("120.00"),
        is_truncated=False,
        oom_killed=False,
        timed_out=False,
    )
    parsed_imp = parse_pytest_docker_output(import_err, sid, sub_id, "def test_a(): pass", [])
    assert parsed_imp.status == "IMPORT_ERROR"
    assert parsed_imp.error_tests >= 1

    # Timeout
    timeout_res = DockerExecutionResult(
        execution_id=uuid.uuid4(),
        status="TIMEOUT",
        exit_code=137,
        stdout="",
        stderr="Execution timed out",
        duration_ms=Decimal("5500.00"),
        is_truncated=False,
        oom_killed=False,
        timed_out=True,
    )
    parsed_to = parse_pytest_docker_output(timeout_res, sid, sub_id, "def test_a(): pass", [])
    assert parsed_to.status == "TIMEOUT"
    assert parsed_to.timed_out is True

    # JUnit XML stripping & failure diff extraction
    xml_payload = """<?xml version="1.0" encoding="utf-8"?>
<testsuite tests="2" failures="1" errors="0" skipped="0">
  <testcase name="test_normal_ok" time="0.012" />
  <testcase name="test_boundary_miss" time="0.015">
    <failure message="AssertionError: assert 1 == 2">
>       assert binary_search([1, 2], 2) == 1
E       assert -1 == 1
    </failure>
  </testcase>
</testsuite>"""
    b64_xml = base64.b64encode(xml_payload.encode()).decode()
    ok_res = DockerExecutionResult(
        execution_id=uuid.uuid4(),
        status="RUNTIME_ERROR",
        exit_code=1,
        stdout=f"2 collected\n{JUNIT_START_MARKER}{b64_xml}{JUNIT_END_MARKER}\n",
        stderr="",
        duration_ms=Decimal("250.00"),
        is_truncated=True,
        oom_killed=False,
        timed_out=False,
    )
    parsed_xml = parse_pytest_docker_output(ok_res, sid, sub_id, "def test_normal_ok(): pass\ndef test_boundary_miss(): pass\n", [])
    assert parsed_xml.status == "COMPLETED"
    assert parsed_xml.passed_tests == 1
    assert parsed_xml.failed_tests == 1
    assert parsed_xml.is_truncated is True
    assert JUNIT_START_MARKER not in parsed_xml.stdout
    failed_case = [r for r in parsed_xml.results if r.test_name == "test_boundary_miss"][0]
    assert failed_case.actual_value == "-1"
    assert failed_case.expected_value == "1"


# ---------------------------------------------------------------------------
# 5. Live Docker Sandboxed Pytest Execution & Patch Verification Tests
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_docker_sandboxed_pytest_and_patch_verification_transitions(client: AsyncClient):
    buggy_code = '''def binary_search(arr: list[int], target: int) -> int:
    """Return index of target in sorted arr, or -1 if missing."""
    low, high = 0, len(arr)
    while low <= high:
        mid = (low + high) // 2
        if arr[mid] == target:
            return mid
        elif arr[mid] < target:
            low = mid + 1
        else:
            high = mid - 1
    return -1
'''
    fixed_code = '''def binary_search(arr: list[int], target: int) -> int:
    """Return index of target in sorted arr, or -1 if missing."""
    low, high = 0, len(arr) - 1
    while low <= high:
        mid = (low + high) // 2
        if arr[mid] == target:
            return mid
        elif arr[mid] < target:
            low = mid + 1
        else:
            high = mid - 1
    return -1
'''
    regress_code = '''def binary_search(arr: list[int], target: int) -> int:
    """Broken patch introducing regression on found element."""
    return -1
'''

    llm_suite = TestGenerateLLMOutput(
        test_code="""from submission import binary_search

def test_normal_found():
    assert binary_search([2, 5, 8, 12], 8) == 2

def test_boundary_missing_large_target():
    assert binary_search([2, 5, 8], 99) == -1

def test_empty_array():
    assert binary_search([], 5) == -1
""",
        cases=[
            LLMGeneratedCaseItem(
                name="test_normal_found",
                partition="NORMAL",
                target_function="binary_search",
                expected_behavior="2",
                grounding_basis="DOCSTRING",
                is_inferred=False,
            ),
            LLMGeneratedCaseItem(
                name="test_boundary_missing_large_target",
                partition="BOUNDARY",
                target_function="binary_search",
                expected_behavior="-1",
                grounding_basis="DOCSTRING",
                is_inferred=False,
            ),
            LLMGeneratedCaseItem(
                name="test_empty_array",
                partition="EMPTY_NULL",
                target_function="binary_search",
                expected_behavior="-1",
                grounding_basis="DOCSTRING",
                is_inferred=False,
            ),
        ],
    )

    with patch(
        "app.services.ai.ollama_client.ollama_client.generate_structured_json",
        new=AsyncMock(return_value=(llm_suite, {"model": "qwen2.5-coder:3b"})),
    ):
        gen_res = await client.post(
            "/api/v1/tests/generate",
            json={"source_code": buggy_code},
            headers={"host": "127.0.0.1:8000"},
        )
    assert gen_res.status_code == 200
    suite_id = gen_res.json()["suite_id"]

    # 1. Execute suite against buggy implementation inside REAL Docker container
    exec_res = await client.post(
        "/api/v1/tests/execute",
        json={"suite_id": suite_id},
        headers={"host": "127.0.0.1:8000"},
    )
    assert exec_res.status_code == 200, exec_res.text
    ex = exec_res.json()
    assert ex["status"] == "COMPLETED"
    assert ex["total_tests"] == 3
    assert ex["passed_tests"] == 1
    assert ex["failed_tests"] == 2

    # 2. Verify valid fix patch: previously failing boundary & empty tests become passing
    ver_fix = await client.post(
        "/api/v1/patches/verify",
        json={"test_suite_id": suite_id, "patched_code": fixed_code},
        headers={"host": "127.0.0.1:8000"},
    )
    assert ver_fix.status_code == 200, ver_fix.text
    vf = ver_fix.json()
    assert vf["verified"] is True
    assert vf["pre_patch_results"]["passed"] == 1
    assert vf["pre_patch_results"]["failed"] == 2
    assert vf["post_patch_results"]["passed"] == 3
    assert vf["post_patch_results"]["failed"] == 0
    assert sorted(vf["newly_passing_tests"]) == ["test_boundary_missing_large_target", "test_empty_array"]
    assert vf["regressions_observed"] == []
    assert "evaluate" in vf["disclaimer"].lower() or "evaluates" in vf["disclaimer"].lower()
    assert any("mathematical correctness" in lim.lower() for lim in vf["limitations"])

    # 3. Verify regressive patch: previously passing test_normal_found fails -> regression observed!
    ver_reg = await client.post(
        "/api/v1/patches/verify",
        json={"test_suite_id": suite_id, "patched_code": regress_code},
        headers={"host": "127.0.0.1:8000"},
    )
    assert ver_reg.status_code == 200, ver_reg.text
    vr = ver_reg.json()
    assert vr["verified"] is False
    assert "test_normal_found" in vr["newly_failing_tests"]
    assert len(vr["regressions_observed"]) == 1
    assert vr["regressions_observed"][0]["test_name"] == "test_normal_found"

    # 4. Verify retrieval endpoints & persistent failure scenario
    persistent_patch = """def binary_search(arr: list[int], target: int) -> int:
    return 2 if 8 in arr else -99
"""
    ver_pers = await client.post(
        "/api/v1/patches/verify",
        json={"test_suite_id": suite_id, "patched_code": persistent_patch},
        headers={"host": "127.0.0.1:8000"},
    )
    assert ver_pers.status_code == 200
    vp = ver_pers.json()
    assert vp["verified"] is False
    assert "test_boundary_missing_large_target" in vp["persistent_failures"]
    patch_id = vp["patch_id"]

    list_vers = await client.get(f"/api/v1/patches/{patch_id}/verifications", headers={"host": "127.0.0.1:8000"})
    assert list_vers.status_code == 200
    assert len(list_vers.json()) == 1

    get_suite = await client.get(f"/api/v1/tests/{suite_id}", headers={"host": "127.0.0.1:8000"})
    assert get_suite.status_code == 200

    val_res = await client.post(f"/api/v1/tests/{suite_id}/validate", json={}, headers={"host": "127.0.0.1:8000"})
    assert val_res.status_code == 200
    assert val_res.json()["is_valid"] is True

    res_list = await client.get(f"/api/v1/tests/{suite_id}/results", headers={"host": "127.0.0.1:8000"})
    assert res_list.status_code == 200
    assert len(res_list.json()) == 3


@pytest.mark.asyncio
async def test_docker_pytest_timeout_and_offline_generation_graceful(client: AsyncClient):
    from app.services.ai.ollama_client import OllamaUnavailableError

    # 1. Offline Ollama graceful handling
    with patch(
        "app.services.ai.ollama_client.ollama_client.generate_structured_json",
        new=AsyncMock(side_effect=OllamaUnavailableError("Ollama down")),
    ):
        off_res = await client.post(
            "/api/v1/tests/generate",
            json={"source_code": "def f(x: int) -> int:\n    return x\n"},
            headers={"host": "127.0.0.1:8000"},
        )
    assert off_res.status_code == 200
    assert off_res.json()["ai_available"] is False

    # 2. Class/method grounding & clarify endpoint + live Docker timeout inside pytest
    cls_code = '''class Accumulator:
    """Running total tracker."""
    def add(self, x: int = 1, *, scale: int = 1) -> int:
        """Add x * scale."""
        while True:
            pass
'''
    ctx = extract_grounding_context(cls_code)
    assert any(t.kind == "class" and t.name == "Accumulator" for t in ctx.targets)
    assert any(t.kind == "method" and t.name == "Accumulator.add" for t in ctx.targets)

    loop_suite = TestGenerateLLMOutput(
        test_code="from submission import Accumulator\n\ndef test_loop_timeout():\n    assert Accumulator().add(1) == 1\n",
        cases=[
            LLMGeneratedCaseItem(
                name="test_loop_timeout",
                partition="NORMAL",
                target_function="Accumulator.add",
                expected_behavior="1",
                grounding_basis="INFERRED",
                is_inferred=True,
            )
        ],
    )
    with patch(
        "app.services.ai.ollama_client.ollama_client.generate_structured_json",
        new=AsyncMock(return_value=(loop_suite, {"model": "qwen2.5-coder:3b"})),
    ):
        gen_res = await client.post(
            "/api/v1/tests/generate",
            json={"source_code": cls_code},
            headers={"host": "127.0.0.1:8000"},
        )
    suite_id = gen_res.json()["suite_id"]

    with patch(
        "app.services.ai.ollama_client.ollama_client.generate_structured_json",
        new=AsyncMock(side_effect=OllamaUnavailableError("offline during clarify")),
    ):
        clar_res = await client.post(
            f"/api/v1/tests/{suite_id}/clarify",
            json={},
            headers={"host": "127.0.0.1:8000"},
        )
    assert clar_res.status_code == 200
    assert len(clar_res.json()["ambiguities"]) >= 1

    to_exec = await client.post(
        "/api/v1/tests/execute",
        json={"suite_id": suite_id, "timeout_seconds": 1.0},
        headers={"host": "127.0.0.1:8000"},
    )
    assert to_exec.status_code == 200
    assert to_exec.json()["status"] == "TIMEOUT"
    assert to_exec.json()["timed_out"] is True
    assert to_exec.json()["timeout_tests"] == 1

