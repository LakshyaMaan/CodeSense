import ast
from typing import Tuple, List, Dict, Any, Optional
from app.services.analyzers.models import FindingItem


def extract_safe_snippet(source_lines: List[str], line_start: int, line_end: int) -> Optional[str]:
    if not source_lines or line_start < 1:
        return None
    start_idx = max(0, line_start - 1)
    end_idx = min(len(source_lines), max(line_start, line_end))
    # Cap snippet at 3 lines / 300 chars for UI safety
    sliced = source_lines[start_idx : min(end_idx, start_idx + 3)]
    text = "\n".join(sliced).strip()
    return text[:300] if text else None


class ASTAnalyzer:
    """Deterministic Python Abstract Syntax Tree Analyzer.
    Extracts structure, validates syntax, and detects structural code patterns.
    Never executes or imports user code.
    """

    def analyze(self, source_code: str) -> Tuple[bool, Optional[str], Optional[int], Optional[int], List[FindingItem], Dict[str, Any]]:
        findings: List[FindingItem] = []
        source_lines = source_code.splitlines()
        ast_details: Dict[str, Any] = {
            "functions": [],
            "classes": [],
            "imports": [],
            "assignments": [],
        }

        # 1. Parse AST
        try:
            tree = ast.parse(source_code)
        except SyntaxError as e:
            msg = f"Syntax error: {e.msg}"
            line = e.lineno or 1
            col = e.offset or 0
            findings.append(
                FindingItem(
                    analyzer_name="AST",
                    finding_code="SYNTAX_ERROR",
                    severity="CRITICAL",
                    category="SYNTAX",
                    message=msg,
                    line_start=line,
                    line_end=line,
                    col_start=col,
                    col_end=col + 1,
                    snippet=extract_safe_snippet(source_lines, line, line),
                    raw_metadata={
                        "filename": e.filename,
                        "text": e.text,
                        "remediation": "Correct the syntax according to Python grammatical rules.",
                    },
                )
            )
            return False, e.msg, line, col, findings, ast_details

        # 2. Extract Structure & Traverse
        class StructureVisitor(ast.NodeVisitor):
            def __init__(self):
                self.functions: List[Dict[str, Any]] = []
                self.classes: List[Dict[str, Any]] = []
                self.imports: List[Dict[str, Any]] = []
                self.assignments: List[Dict[str, Any]] = []
                self.findings: List[FindingItem] = []
                self.loop_depth = 0

            def visit_FunctionDef(self, node: ast.FunctionDef):
                self._handle_function(node, is_async=False)

            def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef):
                self._handle_function(node, is_async=True)

            def _handle_function(self, node, is_async: bool):
                params = [arg.arg for arg in node.args.args]
                docstring = ast.get_docstring(node)
                end_lineno = getattr(node, "end_lineno", node.lineno) or node.lineno

                self.functions.append({
                    "name": node.name,
                    "params": params,
                    "line_start": node.lineno,
                    "line_end": end_lineno,
                    "col_start": node.col_offset,
                    "end_col_offset": getattr(node, "end_col_offset", None),
                    "is_async": is_async,
                    "has_docstring": docstring is not None,
                })

                # Pattern: Empty function without docstring
                if len(node.body) == 1 and isinstance(node.body[0], ast.Pass) and not docstring:
                    self.findings.append(
                        FindingItem(
                            analyzer_name="AST",
                            finding_code="AST-EMPTY-FUNC",
                            severity="INFO",
                            category="STYLE",
                            message=f"Function '{node.name}' has empty pass body without a docstring.",
                            line_start=node.lineno,
                            line_end=end_lineno,
                            col_start=node.col_offset,
                            col_end=getattr(node, "end_col_offset", None),
                            snippet=extract_safe_snippet(source_lines, node.lineno, node.lineno),
                            raw_metadata={
                                "function": node.name,
                                "remediation": "Implement the function logic or add a docstring explaining why it is a stub.",
                            },
                        )
                    )

                # Check recursive self-calls
                for child in ast.walk(node):
                    if isinstance(child, ast.Call):
                        if isinstance(child.func, ast.Name) and child.func.id == node.name:
                            c_end = getattr(child, "end_lineno", child.lineno) or child.lineno
                            self.findings.append(
                                FindingItem(
                                    analyzer_name="AST",
                                    finding_code="AST-RECURSION",
                                    severity="INFO",
                                    category="COMPLEXITY",
                                    message=f"Recursive self-call detected in function '{node.name}'. Ensure a bounded base condition.",
                                    line_start=child.lineno,
                                    line_end=c_end,
                                    col_start=child.col_offset,
                                    col_end=getattr(child, "end_col_offset", None),
                                    snippet=extract_safe_snippet(source_lines, child.lineno, c_end),
                                    raw_metadata={
                                        "function": node.name,
                                        "remediation": "Verify base case termination to avoid RecursionError.",
                                    },
                                )
                            )
                            break

                self.generic_visit(node)

            def visit_ClassDef(self, node: ast.ClassDef):
                docstring = ast.get_docstring(node)
                end_lineno = getattr(node, "end_lineno", node.lineno) or node.lineno
                bases = []
                for base in node.bases:
                    if isinstance(base, ast.Name):
                        bases.append(base.id)
                    elif isinstance(base, ast.Attribute):
                        bases.append(f"{getattr(base.value, 'id', '')}.{base.attr}")

                self.classes.append({
                    "name": node.name,
                    "bases": bases,
                    "line_start": node.lineno,
                    "line_end": end_lineno,
                    "col_start": node.col_offset,
                    "end_col_offset": getattr(node, "end_col_offset", None),
                    "has_docstring": docstring is not None,
                })
                self.generic_visit(node)

            def visit_Import(self, node: ast.Import):
                for alias in node.names:
                    self.imports.append({
                        "module": alias.name,
                        "alias": alias.asname,
                        "line": node.lineno,
                    })
                self.generic_visit(node)

            def visit_ImportFrom(self, node: ast.ImportFrom):
                for alias in node.names:
                    self.imports.append({
                        "module": f"{node.module}.{alias.name}" if node.module else alias.name,
                        "alias": alias.asname,
                        "line": node.lineno,
                    })
                self.generic_visit(node)

            def visit_Assign(self, node: ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        self.assignments.append({"name": target.id, "line": node.lineno})
                self.generic_visit(node)

            def visit_AnnAssign(self, node: ast.AnnAssign):
                if isinstance(node.target, ast.Name):
                    self.assignments.append({"name": node.target.id, "line": node.lineno})
                self.generic_visit(node)

            def visit_ExceptHandler(self, node: ast.ExceptHandler):
                end_lineno = getattr(node, "end_lineno", node.lineno) or node.lineno
                if node.type is None:
                    self.findings.append(
                        FindingItem(
                            analyzer_name="AST",
                            finding_code="AST-BARE-EXCEPT",
                            severity="MEDIUM",
                            category="MAINTAINABILITY",
                            message="Bare except clause catches all exceptions, including KeyboardInterrupt and SystemExit.",
                            line_start=node.lineno,
                            line_end=end_lineno,
                            col_start=node.col_offset,
                            col_end=getattr(node, "end_col_offset", None),
                            snippet=extract_safe_snippet(source_lines, node.lineno, node.lineno),
                            raw_metadata={"remediation": "Catch specific exception types such as Exception or ValueError."},
                        )
                    )
                if len(node.body) == 1 and isinstance(node.body[0], ast.Pass):
                    self.findings.append(
                        FindingItem(
                            analyzer_name="AST",
                            finding_code="AST-PASS-EXCEPT",
                            severity="HIGH",
                            category="MAINTAINABILITY",
                            message="Exception is silently ignored with 'pass'. This obscures runtime bugs.",
                            line_start=node.lineno,
                            line_end=end_lineno,
                            col_start=node.col_offset,
                            col_end=getattr(node, "end_col_offset", None),
                            snippet=extract_safe_snippet(source_lines, node.lineno, end_lineno),
                            raw_metadata={"remediation": "Log the exception or handle it explicitly rather than ignoring."},
                        )
                    )
                self.generic_visit(node)

            def visit_For(self, node: ast.For):
                self._check_loop(node)

            def visit_While(self, node: ast.While):
                self._check_loop(node)

            def _check_loop(self, node):
                self.loop_depth += 1
                if self.loop_depth >= 3:
                    end_lineno = getattr(node, "end_lineno", node.lineno) or node.lineno
                    self.findings.append(
                        FindingItem(
                            analyzer_name="AST",
                            finding_code="AST-NESTED-LOOP",
                            severity="LOW",
                            category="COMPLEXITY",
                            message=f"Deeply nested loop structure (depth {self.loop_depth}) may lead to polynomial time complexity.",
                            line_start=node.lineno,
                            line_end=end_lineno,
                            col_start=node.col_offset,
                            col_end=getattr(node, "end_col_offset", None),
                            snippet=extract_safe_snippet(source_lines, node.lineno, node.lineno),
                            raw_metadata={
                                "depth": self.loop_depth,
                                "remediation": "Extract inner loops into helper functions or use dictionary lookups.",
                            },
                        )
                    )
                self.generic_visit(node)
                self.loop_depth -= 1

        visitor = StructureVisitor()
        visitor.visit(tree)

        ast_details["functions"] = visitor.functions
        ast_details["classes"] = visitor.classes
        ast_details["imports"] = visitor.imports
        ast_details["assignments"] = visitor.assignments
        findings.extend(visitor.findings)

        return True, None, None, None, findings, ast_details


ast_analyzer = ASTAnalyzer()
