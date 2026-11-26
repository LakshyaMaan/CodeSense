import ast
from typing import List, Set

from app.services.testing.schemas import TestValidationFinding, TestValidationReport

# Conservative module policy for untrusted generated tests
FORBIDDEN_MODULES: Set[str] = {
    "os",
    "subprocess",
    "socket",
    "http",
    "urllib",
    "requests",
    "httpx",
    "aiohttp",
    "shutil",
    "pathlib",
    "ctypes",
    "multiprocessing",
    "pty",
    "fcntl",
    "resource",
    "importlib",
    "pickle",
    "marshal",
    "webbrowser",
    "ftplib",
    "smtplib",
    "telnetlib",
    "ssl",
    "docker",
}

ALLOWED_MODULES: Set[str] = {
    "pytest",
    "submission",
    "math",
    "cmath",
    "decimal",
    "fractions",
    "statistics",
    "random",
    "typing",
    "collections",
    "itertools",
    "functools",
    "operator",
    "dataclasses",
    "enum",
    "datetime",
    "time",
    "re",
    "json",
    "copy",
    "string",
    "heapq",
    "bisect",
    "array",
    "unittest",
    "contextlib",
    "io",
    "sys",
}

FORBIDDEN_CALL_NAMES: Set[str] = {
    "eval",
    "exec",
    "compile",
    "__import__",
    "open",
    "breakpoint",
    "globals",
    "locals",
    "vars",
}

FORBIDDEN_SYS_ATTRS: Set[str] = {
    "modules",
    "_getframe",
    "settrace",
    "setprofile",
}


class TestSuiteValidator:
    """AST-level validator enforcing syntax, security, assertion substance, and tautology filtering."""

    def validate(self, suite_code: str) -> TestValidationReport:
        findings: List[TestValidationFinding] = []

        if not suite_code or not suite_code.strip():
            findings.append(
                TestValidationFinding(
                    rule_id="AST-SYN-000",
                    line=1,
                    severity="ERROR",
                    message="Generated test suite is empty.",
                    recommended_action="Regenerate test suite.",
                )
            )
            return TestValidationReport(status="REJECTED", is_valid=False, findings=findings)

        try:
            tree = ast.parse(suite_code)
        except SyntaxError as exc:
            findings.append(
                TestValidationFinding(
                    rule_id="AST-SYN-001",
                    line=exc.lineno or 1,
                    severity="ERROR",
                    message=f"Syntax error in generated tests: {exc.msg}",
                    recommended_action="Repair Python syntax or regenerate test suite.",
                )
            )
            return TestValidationReport(
                status="REJECTED", is_valid=False, ast_parsed=False, findings=findings
            )

        security_violations = 0
        tautologies_detected = 0
        empty_tests_detected = 0
        test_names: List[str] = []

        # 1. Security scan across entire AST
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top_mod = alias.name.split(".")[0]
                    if top_mod in FORBIDDEN_MODULES or top_mod not in ALLOWED_MODULES:
                        security_violations += 1
                        findings.append(
                            TestValidationFinding(
                                rule_id="TEST-SEC-001",
                                line=getattr(node, "lineno", 1),
                                severity="ERROR",
                                message=f"Disallowed import module '{alias.name}' in generated test code.",
                                recommended_action="Remove forbidden or unapproved external/system imports.",
                            )
                        )
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                top_mod = mod.split(".")[0] if mod else ""
                if top_mod in FORBIDDEN_MODULES or (top_mod and top_mod not in ALLOWED_MODULES):
                    security_violations += 1
                    findings.append(
                        TestValidationFinding(
                            rule_id="TEST-SEC-001",
                            line=getattr(node, "lineno", 1),
                            severity="ERROR",
                            message=f"Disallowed import from module '{mod}' in generated test code.",
                            recommended_action="Import only target functions from 'submission' and safe standard library helpers.",
                        )
                    )
            elif isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name) and node.func.id in FORBIDDEN_CALL_NAMES:
                    rule_id = "TEST-SEC-003" if node.func.id == "open" else "TEST-SEC-002"
                    security_violations += 1
                    findings.append(
                        TestValidationFinding(
                            rule_id=rule_id,
                            line=getattr(node, "lineno", 1),
                            severity="ERROR",
                            message=f"Disallowed builtin call '{node.func.id}()' detected in generated test code.",
                            recommended_action="Remove filesystem, dynamic code execution, or host inspection calls.",
                        )
                    )
                elif isinstance(node.func, ast.Attribute):
                    if isinstance(node.func.value, ast.Name):
                        root_id = node.func.value.id
                        attr = node.func.attr
                        if root_id in {"os", "subprocess", "socket", "shutil"}:
                            security_violations += 1
                            findings.append(
                                TestValidationFinding(
                                    rule_id="TEST-SEC-004",
                                    line=getattr(node, "lineno", 1),
                                    severity="ERROR",
                                    message=f"Disallowed host/system operation '{root_id}.{attr}()' detected.",
                                    recommended_action="Remove OS/shell/network operations from tests.",
                                )
                            )
                        elif root_id == "Path" and attr in {"write_text", "write_bytes", "unlink", "rmdir", "mkdir"}:
                            security_violations += 1
                            findings.append(
                                TestValidationFinding(
                                    rule_id="TEST-SEC-003",
                                    line=getattr(node, "lineno", 1),
                                    severity="ERROR",
                                    message=f"Disallowed filesystem mutation 'Path.{attr}()' detected.",
                                    recommended_action="Tests must not write or delete files.",
                                )
                            )
            elif isinstance(node, ast.Attribute):
                if isinstance(node.value, ast.Name):
                    if node.value.id == "os" and node.attr in {"environ", "getenv"}:
                        security_violations += 1
                        findings.append(
                            TestValidationFinding(
                                rule_id="TEST-SEC-004",
                                line=getattr(node, "lineno", 1),
                                severity="ERROR",
                                message=f"Disallowed environment access 'os.{node.attr}' detected.",
                                recommended_action="Do not access host environment variables in tests.",
                            )
                        )
                    elif node.value.id == "sys" and node.attr in FORBIDDEN_SYS_ATTRS:
                        security_violations += 1
                        findings.append(
                            TestValidationFinding(
                                rule_id="TEST-SEC-004",
                                line=getattr(node, "lineno", 1),
                                severity="ERROR",
                                message=f"Disallowed sys attribute access 'sys.{node.attr}' detected.",
                                recommended_action="Avoid inspecting runtime internals in unit tests.",
                            )
                        )

        # 2. Validate test functions, structure, emptiness, and tautological assertions
        test_funcs: List[ast.FunctionDef | ast.AsyncFunctionDef] = []
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
                test_funcs.append(node)
            elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
                for item in node.body:
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name.startswith("test_"):
                        test_funcs.append(item)

        if not test_funcs:
            findings.append(
                TestValidationFinding(
                    rule_id="TEST-STR-001",
                    line=1,
                    severity="ERROR",
                    message="No Pytest functions starting with 'test_' found.",
                    recommended_action="Ensure tests are defined as functions named 'test_<partition>_<case>'.",
                )
            )

        for fn in test_funcs:
            test_names.append(fn.name)
            fn_asserts: List[ast.Assert] = []
            has_pytest_raises = False
            meaningful_stmts = 0

            for stmt in fn.body:
                # Ignore docstrings, pass, Ellipsis (`...`)
                if isinstance(stmt, ast.Pass):
                    continue
                if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant):
                    if isinstance(stmt.value.value, str) or stmt.value.value is Ellipsis:
                        continue
                meaningful_stmts += 1

            for sub in ast.walk(fn):
                if isinstance(sub, ast.Assert):
                    fn_asserts.append(sub)
                elif isinstance(sub, ast.Call) and self._is_pytest_raises_call(sub):
                    has_pytest_raises = True

            if meaningful_stmts == 0 or (len(fn_asserts) == 0 and not has_pytest_raises):
                empty_tests_detected += 1
                findings.append(
                    TestValidationFinding(
                        rule_id="TEST-STR-002",
                        line=fn.lineno,
                        severity="ERROR",
                        message=f"Test '{fn.name}' is empty or contains no assertions / pytest.raises checks.",
                        recommended_action="Add meaningful behavioral assertions verifying target output or exception.",
                    )
                )

            for a_node in fn_asserts:
                taut_msg = self._check_tautology(a_node.test)
                if taut_msg:
                    tautologies_detected += 1
                    findings.append(
                        TestValidationFinding(
                            rule_id="TEST-TAU-001",
                            line=a_node.lineno,
                            severity="ERROR",
                            message=f"Tautological assertion in '{fn.name}': {taut_msg}",
                            recommended_action="Replace trivial assertion with concrete assertion against target function result.",
                        )
                    )

        has_error = any(f.severity == "ERROR" for f in findings)
        return TestValidationReport(
            status="REJECTED" if has_error else "VALID",
            is_valid=not has_error,
            ast_parsed=True,
            tautologies_detected=tautologies_detected,
            security_violations=security_violations,
            empty_tests_detected=empty_tests_detected,
            validated_test_names=test_names,
            findings=findings,
        )

    def _is_pytest_raises_call(self, node: ast.Call) -> bool:
        if isinstance(node.func, ast.Attribute):
            if isinstance(node.func.value, ast.Name) and node.func.value.id == "pytest":
                return node.func.attr in {"raises", "warns"}
            if node.func.attr == "raises":
                return True
        elif isinstance(node.func, ast.Name) and node.func.id == "raises":
            return True
        return False

    def _check_tautology(self, expr: ast.expr) -> str | None:
        # 1. Literal truthy constant: assert True, assert 1, assert "ok"
        if isinstance(expr, ast.Constant) and bool(expr.value):
            return f"assert {ast.unparse(expr)} is always true"

        # 2. Negated literal false: assert not False, assert not None, assert not 0
        if isinstance(expr, ast.UnaryOp) and isinstance(expr.op, ast.Not):
            if isinstance(expr.operand, ast.Constant) and not bool(expr.operand.value):
                return f"assert not {ast.unparse(expr.operand)} is always true"
            # assert not (x != x) or assert not (x is not x)
            if isinstance(expr.operand, ast.Compare) and len(expr.operand.ops) == 1 and len(expr.operand.comparators) == 1:
                op = expr.operand.ops[0]
                if isinstance(op, (ast.NotEq, ast.IsNot)):
                    if self._same_ast(expr.operand.left, expr.operand.comparators[0]):
                        return f"assert {ast.unparse(expr)} compares identical expressions"

        # 3. Structural self-comparison: x == x, x is x, 1 == 1, False is False, f(a) == f(a)
        if isinstance(expr, ast.Compare) and len(expr.ops) == 1 and len(expr.comparators) == 1:
            left = expr.left
            right = expr.comparators[0]
            op = expr.ops[0]

            if isinstance(op, (ast.Eq, ast.Is, ast.LtE, ast.GtE)) and self._same_ast(left, right):
                return f"assert {ast.unparse(expr)} compares an expression to itself"

            # Pure constant comparison: assert 2 > 1, assert 1 != 2
            if isinstance(left, ast.Constant) and isinstance(right, ast.Constant):
                return f"assert {ast.unparse(expr)} compares constants only"

            # Always-true len(x) >= 0 or 0 <= len(x)
            if (
                isinstance(op, ast.GtE)
                and isinstance(left, ast.Call)
                and isinstance(left.func, ast.Name)
                and left.func.id == "len"
                and isinstance(right, ast.Constant)
                and right.value == 0
            ):
                return "assert len(...) >= 0 is always true for any sized object"

        return None

    def _same_ast(self, a: ast.AST, b: ast.AST) -> bool:
        return ast.dump(a, include_attributes=False) == ast.dump(b, include_attributes=False)


test_suite_validator = TestSuiteValidator()
