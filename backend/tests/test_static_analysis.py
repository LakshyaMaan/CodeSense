import json
import subprocess
import sys
import tempfile
import os
from decimal import Decimal
from unittest.mock import patch, AsyncMock
import pytest
from httpx import AsyncClient

from app.services.analyzers.ast_analyzer import ast_analyzer
from app.services.analyzers.pylint_analyzer import pylint_analyzer
from app.services.analyzers.radon_analyzer import radon_analyzer
from app.services.analyzers.bandit_analyzer import bandit_analyzer
from app.services.analyzers.orchestrator import orchestration_service
from app.services.analyzers.models import (
    PylintMetrics,
    RadonMetrics,
    BanditMetrics,
    FunctionComplexity,
    BanditIssue,
)
from app.services.scoring_engine import scoring_engine


# ==========================================
# 1. AST ANALYZER TESTS
# ==========================================

def test_ast_valid_extraction():
    code = """
import math
from typing import List

class Calculator:
    \"\"\"Simple calculator class.\"\"\"
    def add(self, a: int, b: int) -> int:
        res = a + b
        return res
"""
    valid, err, line, col, findings, details = ast_analyzer.analyze(code)
    assert valid is True
    assert err is None
    assert len(details["classes"]) == 1
    assert details["classes"][0]["name"] == "Calculator"
    assert len(details["functions"]) == 1
    assert details["functions"][0]["name"] == "add"
    assert details["functions"][0]["params"] == ["self", "a", "b"]
    assert len(details["imports"]) == 2
    assert any(a["name"] == "res" for a in details["assignments"])


def test_ast_syntax_error():
    code = "def broken_func(x\n    return x\n"
    valid, err, line, col, findings, details = ast_analyzer.analyze(code)
    assert valid is False
    assert err is not None
    assert line is not None and line >= 1
    assert len(findings) == 1
    assert findings[0].analyzer_name == "AST"
    assert findings[0].finding_code == "SYNTAX_ERROR"
    assert findings[0].category == "SYNTAX"
    assert findings[0].severity == "CRITICAL"


def test_ast_structural_patterns():
    code = """
def stub():
    pass

def recur(n):
    if n <= 0:
        return 0
    return recur(n - 1)

def bad_try():
    try:
        for i in range(2):
            for j in range(2):
                for k in range(2):
                    pass
    except:
        pass
"""
    valid, _, _, _, findings, _ = ast_analyzer.analyze(code)
    assert valid is True
    codes = {f.finding_code for f in findings}
    assert "AST-EMPTY-FUNC" in codes
    assert "AST-RECURSION" in codes
    assert "AST-NESTED-LOOP" in codes
    assert "AST-BARE-EXCEPT" in codes
    assert "AST-PASS-EXCEPT" in codes


# ==========================================
# 2. PYLINT ANALYZER TESTS
# ==========================================

@pytest.mark.asyncio
async def test_pylint_unused_import_and_naming():
    code = "import os\n\ndef BadFuncName(X):\n    unused_var = 42\n    return X + 1\n"
    metrics, findings = await pylint_analyzer.analyze(code)
    assert isinstance(metrics.global_rating, float)
    assert metrics.global_rating < 10.0
    codes = {f.finding_code for f in findings}
    # Unused import (W0611), invalid-name (C0103), or unused-variable (W0612)
    assert "W0611" in codes
    assert "C0103" in codes
    assert all(f.analyzer_name == "PYLINT" for f in findings)


@pytest.mark.asyncio
async def test_pylint_clean_code_high_rating():
    code = '''"""Clean mathematical helper module."""


def multiply(first_num: int, second_num: int) -> int:
    """Return the product of two integers."""
    return first_num * second_num
'''
    metrics, findings = await pylint_analyzer.analyze(code)
    assert metrics.global_rating >= 9.0
    assert len(findings) == 0


# ==========================================
# 3. RADON ANALYZER TESTS
# ==========================================

def test_radon_complexity_and_cli_agreement():
    code = '''"""Sample complexity module."""

def branchy(a, b, c, d, e, f):
    """Function with multiple branches."""
    total = 0
    if a > 0:
        total += 1
    if b > 0:
        total += 2
    if c > 0:
        total += 3
    if d > 0:
        total += 4
    if e > 0:
        total += 5
    if f > 0:
        total += 6
    return total
'''
    metrics, findings = radon_analyzer.analyze(code)
    assert len(metrics.function_complexities) == 1
    fc = metrics.function_complexities[0]
    assert fc.name == "branchy"
    assert fc.complexity == 7  # 1 base + 6 ifs
    assert fc.rank == "B"
    assert fc.penalty == 5  # 6-10 bracket -> 5 penalty
    assert any(f.finding_code == "RADON-CC-B" for f in findings)
    assert metrics.loc > 0
    assert metrics.sloc > 0
    assert 0.0 <= metrics.maintainability_index <= 100.0
    assert "volume" in metrics.halstead

    # Verify agreement with Radon CLI
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as tmp:
        tmp.write(code)
        tmp_path = tmp.name
    try:
        cli_proc = subprocess.run(
            [sys.executable, "-m", "radon", "cc", "-j", tmp_path],
            capture_output=True,
            text=True,
            check=True,
        )
        cli_data = json.loads(cli_proc.stdout)
        cli_blocks = next(iter(cli_data.values()))
        assert cli_blocks[0]["complexity"] == fc.complexity
        assert cli_blocks[0]["rank"] == fc.rank
    finally:
        os.unlink(tmp_path)


# ==========================================
# 4. BANDIT SECURITY ANALYZER TESTS
# ==========================================

@pytest.mark.asyncio
async def test_bandit_detects_security_patterns():
    code = """
import pickle
import subprocess

def run_unsafe(user_input, raw_bytes):
    val = eval(user_input)
    obj = pickle.loads(raw_bytes)
    subprocess.run("echo " + user_input, shell=True)
    return val, obj
"""
    metrics, findings = await bandit_analyzer.analyze(code)
    assert metrics.total_deductions > 0
    test_ids = {f.finding_code for f in findings}
    # B307: eval, B301: pickle, B602: subprocess shell=True
    assert "B307" in test_ids
    assert "B301" in test_ids
    assert "B602" in test_ids
    assert all(f.analyzer_name == "BANDIT" and f.category == "SECURITY" for f in findings)
    assert any("Confidence:" in f.message for f in findings)


# ==========================================
# 5. DETERMINISTIC SCORING ENGINE TESTS
# ==========================================

def test_scoring_exact_composite_math():
    pylint_m = PylintMetrics(global_rating=9.0)  # S_pylint = 90
    radon_m = RadonMetrics(
        cyclomatic_complexity=2.0,
        max_complexity=2,
        max_rank="A",
        maintainability_index=80.0,  # S_mi = 80
        function_complexities=[FunctionComplexity("f", 2, "A", 1, 5, penalty=0)],  # S_cc = 100
    )
    bandit_m = BanditMetrics(total_deductions=10)  # S_sec = 90

    score = scoring_engine.calculate(
        syntax_valid=True,
        pylint_metrics=pylint_m,
        radon_metrics=radon_m,
        bandit_metrics=bandit_m,
        missing_analyzers=[],
    )
    # Q = 0.40*90 + 0.30*80 + 0.15*100 + 0.15*90 = 36 + 24 + 15 + 13.5 = 88.50
    assert score.status == "CALCULATED"
    assert score.composite_score == Decimal("88.5")
    assert score.pylint_component == Decimal("90.0")
    assert score.mi_component == Decimal("80.0")
    assert score.cc_component == Decimal("100.0")
    assert score.sec_component == Decimal("90.0")


def test_scoring_clamping_bounds():
    pylint_m = PylintMetrics(global_rating=-5.0)  # Clamped to 0
    radon_m = RadonMetrics(
        cyclomatic_complexity=50.0,
        max_complexity=50,
        max_rank="F",
        maintainability_index=120.0,  # Clamped to 100
        function_complexities=[FunctionComplexity("f", 50, "F", 1, 10, penalty=150)],  # Clamped to 0
    )
    bandit_m = BanditMetrics(total_deductions=200)  # Clamped to 0

    score = scoring_engine.calculate(
        syntax_valid=True,
        pylint_metrics=pylint_m,
        radon_metrics=radon_m,
        bandit_metrics=bandit_m,
        missing_analyzers=[],
    )
    assert score.pylint_component == Decimal("0.0")
    assert score.mi_component == Decimal("100.0")
    assert score.cc_component == Decimal("0.0")
    assert score.sec_component == Decimal("0.0")
    # Q = 0.30 * 100 = 30.0
    assert score.composite_score == Decimal("30.0")


def test_scoring_complexity_penalty_schedule():
    assert radon_analyzer.calculate_cc_penalty(1) == 0
    assert radon_analyzer.calculate_cc_penalty(5) == 0
    assert radon_analyzer.calculate_cc_penalty(6) == 5
    assert radon_analyzer.calculate_cc_penalty(10) == 5
    assert radon_analyzer.calculate_cc_penalty(11) == 10
    assert radon_analyzer.calculate_cc_penalty(20) == 10
    assert radon_analyzer.calculate_cc_penalty(21) == 20
    assert radon_analyzer.calculate_cc_penalty(30) == 20
    assert radon_analyzer.calculate_cc_penalty(31) == 30
    assert radon_analyzer.calculate_cc_penalty(40) == 30
    assert radon_analyzer.calculate_cc_penalty(41) == 40


def test_scoring_security_deduction_matrix():
    assert bandit_analyzer.calculate_deduction("LOW", "HIGH") == 10
    assert bandit_analyzer.calculate_deduction("LOW", "MEDIUM") == 8
    assert bandit_analyzer.calculate_deduction("LOW", "LOW") == 5
    assert bandit_analyzer.calculate_deduction("MEDIUM", "HIGH") == 25
    assert bandit_analyzer.calculate_deduction("MEDIUM", "MEDIUM") == 20
    assert bandit_analyzer.calculate_deduction("MEDIUM", "LOW") == 12  # round(12.5) == 12
    assert bandit_analyzer.calculate_deduction("HIGH", "HIGH") == 50
    assert bandit_analyzer.calculate_deduction("HIGH", "MEDIUM") == 40
    assert bandit_analyzer.calculate_deduction("HIGH", "LOW") == 25


def test_scoring_degraded_weight_renormalization():
    pylint_m = PylintMetrics(global_rating=10.0)  # 100
    radon_m = RadonMetrics(
        cyclomatic_complexity=2.0,
        max_complexity=2,
        max_rank="A",
        maintainability_index=100.0,  # 100
        function_complexities=[FunctionComplexity("f", 2, "A", 1, 5, penalty=0)],  # 100
    )
    score = scoring_engine.calculate(
        syntax_valid=True,
        pylint_metrics=pylint_m,
        radon_metrics=radon_m,
        bandit_metrics=None,
        missing_analyzers=["BANDIT"],
    )
    assert score.status == "DEGRADED_PARTIAL"
    assert score.missing_analyzers == ["BANDIT"]
    assert score.warning_banner is not None
    assert "BANDIT" in score.warning_banner
    # Weights should be renormalized over 0.85 and sum to ~1.0
    total_w = sum(score.weight_breakdown.values())
    assert abs(total_w - 1.0) < 0.001
    assert abs(score.weight_breakdown["pylint"] - (0.40 / 0.85)) < 0.001
    assert abs(score.weight_breakdown["mi"] - (0.30 / 0.85)) < 0.001
    assert abs(score.weight_breakdown["cc"] - (0.15 / 0.85)) < 0.001
    assert "sec" not in score.weight_breakdown
    assert score.composite_score == Decimal("100.0")


def test_scoring_syntax_error_deferral():
    score = scoring_engine.calculate(
        syntax_valid=False,
        pylint_metrics=None,
        radon_metrics=None,
        bandit_metrics=None,
        missing_analyzers=["AST", "PYLINT", "RADON", "BANDIT"],
    )
    assert score.status == "UNAVAILABLE_SYNTAX_ERROR"
    assert score.pylint_raw_rating is None
    assert score.mi_raw_score is None
    assert "Syntax error" in score.warning_banner


# ==========================================
# 6. ORCHESTRATOR & API INTEGRATION TESTS
# ==========================================

@pytest.mark.asyncio
async def test_orchestrator_partial_failure_degradation():
    code = "def hello():\n    return 'world'\n"
    with patch("app.services.analyzers.orchestrator.bandit_analyzer.analyze", new=AsyncMock(side_effect=TimeoutError("Bandit timeout"))):
        res, score = await orchestration_service.analyze(code)
        assert res.status == "DEGRADED_PARTIAL"
        assert "BANDIT" in res.missing_analyzers
        assert score.status == "DEGRADED_PARTIAL"
        assert score.warning_banner is not None
        assert res.pylint_metrics is not None
        assert res.radon_metrics is not None


@pytest.mark.asyncio
async def test_api_quality_and_review_endpoints(client: AsyncClient):
    code = '''"""Security and quality sample."""
import unused_mod

def risky(cmd):
    """Run command unsafely."""
    return eval(cmd)
'''
    # 1. Run Quality Analysis
    q_res = await client.post(
        "/api/v1/quality",
        json={"source_code": code, "language_version": "Python 3.10"},
        headers={"host": "127.0.0.1:8000"},
    )
    assert q_res.status_code == 200
    q_data = q_res.json()
    assert q_data["score_available"] is True
    assert q_data["status"] == "CALCULATED"
    assert q_data["formula_version"] == "1.0.0"
    assert q_data["components"]["security"]["issues_detected"] >= 1
    assert q_data["components"]["pylint"]["raw_rating"] is not None
    assert q_data["components"]["maintainability_index"]["raw_score"] is not None

    sub_id = q_data["submission_id"]
    analysis_id = q_data["analysis_id"]

    # 2. Retrieve persisted findings
    f_res = await client.get(
        f"/api/v1/analysis/{analysis_id}/findings",
        headers={"host": "127.0.0.1:8000"},
    )
    assert f_res.status_code == 200
    findings = f_res.json()
    assert any(f["finding_code"] == "B307" for f in findings)

    # 3. Retrieve latest quality score by submission
    sub_q_res = await client.get(
        f"/api/v1/submissions/{sub_id}/quality",
        headers={"host": "127.0.0.1:8000"},
    )
    assert sub_q_res.status_code == 200
    assert sub_q_res.json()["id"] == q_data["score_id"]

    # 4. Run Review Endpoint
    r_res = await client.post(
        "/api/v1/review",
        json={"source_code": code},
        headers={"host": "127.0.0.1:8000"},
    )
    assert r_res.status_code == 200
    r_data = r_res.json()
    assert r_data["aiRecommendations"] == []
    assert all(iss["isDeterministic"] is True for iss in r_data["issues"])


@pytest.mark.asyncio
async def test_api_quality_syntax_error_deferred(client: AsyncClient):
    res = await client.post(
        "/api/v1/quality",
        json={"source_code": "def bad(:\n    pass\n"},
        headers={"host": "127.0.0.1:8000"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "UNAVAILABLE_SYNTAX_ERROR"
    assert data["score_available"] is False
    assert data["composite_score"] is None
    assert data["findings_count"] >= 1
    assert "Syntax error" in data["warning_banner"]
