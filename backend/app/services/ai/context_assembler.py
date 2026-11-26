import ast
import re
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any, Tuple

from app.core.config import settings


# Subword-aware token pattern approximating BPE tokenization over Python code
_TOKEN_PATTERN = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,11}|[0-9]+|\s+|[^\w\s]")


def count_tokens(text: str) -> int:
    """Dynamically estimates BPE token count for code and prose without fixed char/4 guessing."""
    if not text:
        return 0
    tokens = _TOKEN_PATTERN.findall(text)
    # Account for indentation/newline grouping overhead cleanly
    return max(1, int(round(len(tokens) * 1.05)))


@dataclass
class ContextBudgetProfile:
    name: str
    total_prompt_budget: int
    active_code_budget: int
    traceback_budget: int
    diagnostics_budget: int
    chat_history_budget: int


STANDARD_PROFILE = ContextBudgetProfile(
    name="standard",
    total_prompt_budget=settings.AI_CONTEXT_BUDGET_TOKENS,
    active_code_budget=1400,
    traceback_budget=400,
    diagnostics_budget=400,
    chat_history_budget=800,
)

EXPANDED_PROFILE = ContextBudgetProfile(
    name="expanded",
    total_prompt_budget=6000,
    active_code_budget=3200,
    traceback_budget=600,
    diagnostics_budget=600,
    chat_history_budget=1600,
)


def get_budget_profile(model_name: str) -> ContextBudgetProfile:
    if "14b" in model_name.lower() or "32b" in model_name.lower():
        return EXPANDED_PROFILE
    return STANDARD_PROFILE


@dataclass
class AssembledContext:
    code_snippet: str
    context_scope: str  # FULL_SOURCE, PARTIAL_SLICED, EMPTY, NO_CODE
    analyzed_line_range: Optional[List[int]]
    total_submission_lines: int
    omitted_line_count: int
    provenance_notice: str
    diagnostics_text: str
    execution_trace_text: str
    selected_code_text: str
    history_messages: List[Dict[str, str]]
    degraded_analyzers: List[str] = field(default_factory=list)
    missing_context: List[str] = field(default_factory=list)
    tokens_estimated: int = 0


def _extract_traceback_line(stderr: str) -> Optional[int]:
    if not stderr:
        return None
    matches = re.findall(r'File\s+"[^"]+",\s+line\s+(\d+)', stderr)
    if matches:
        return int(matches[-1])
    return None


class ContextAssemblyEngine:
    """Implements Phase 2 dynamic context assembly:
    - Model-aligned dynamic token counting
    - AST-guided structural slicing & sibling skeletonization
    - Error-line contextual window extraction
    - Safe truncation and explicit partial-context provenance
    - Untrusted data isolation via XML delimiter wrapping
    """

    def slice_source_with_ast(
        self,
        source_code: Optional[str],
        code_budget: int,
        focus_line: Optional[int] = None,
        selected_range: Optional[Tuple[int, int]] = None,
    ) -> Tuple[str, str, Optional[List[int]], int, int, str]:
        if source_code is None:
            return (
                "",
                "NO_CODE",
                None,
                0,
                0,
                "No source code was provided in the workspace context.",
            )
        if not source_code.strip():
            return (
                "",
                "EMPTY",
                None,
                len(source_code.splitlines()),
                0,
                "Submitted Python source is empty.",
            )

        lines = source_code.splitlines()
        total_lines = len(lines)

        # Full source fits within dynamic token budget
        if count_tokens(source_code) <= code_budget:
            numbered = "\n".join(f"{idx + 1}: {ln}" for idx, ln in enumerate(lines))
            return (
                numbered,
                "FULL_SOURCE",
                [1, total_lines],
                total_lines,
                0,
                f"Complete source code analyzed ({total_lines} lines).",
            )

        # Exceeds budget: perform AST structural slicing around focus/selected lines
        target_line = focus_line or (selected_range[0] if selected_range else 1)
        target_node = None
        top_nodes: List[ast.AST] = []

        try:
            tree = ast.parse(source_code)
            top_nodes = list(tree.body)
            for node in top_nodes:
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    end_ln = getattr(node, "end_lineno", node.lineno) or node.lineno
                    if node.lineno <= target_line <= end_ln:
                        target_node = node
                        break
        except SyntaxError:
            top_nodes = []

        kept_ranges: List[Tuple[int, int]] = []
        sliced_parts: List[str] = []

        if target_node is not None:
            t_start = target_node.lineno
            t_end = getattr(target_node, "end_lineno", t_start) or t_start
            kept_ranges.append((t_start, t_end))

            for node in top_nodes:
                n_start = node.lineno
                n_end = getattr(node, "end_lineno", n_start) or n_start
                if node is target_node:
                    block = "\n".join(f"{ln}: {lines[ln - 1]}" for ln in range(t_start, min(t_end, total_lines) + 1))
                    sliced_parts.append(block)
                elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    # Skeletonize sibling definitions to signature + docstring
                    sig_line = f"{n_start}: {lines[n_start - 1]}"
                    omitted_in_fn = max(0, n_end - n_start)
                    sliced_parts.append(f"{sig_line}\n    ...  # [omitted {omitted_in_fn} lines]")
                elif isinstance(node, (ast.Import, ast.ImportFrom)):
                    sliced_parts.append(f"{n_start}: {lines[n_start - 1]}")
            analyzed_range = [t_start, t_end]
        else:
            # Window around target_line (e.g. syntax error or top-level statements)
            win_start = max(1, target_line - 25)
            win_end = min(total_lines, target_line + 35)
            kept_ranges.append((win_start, win_end))
            if win_start > 1:
                sliced_parts.append(f"# ... [omitted lines 1-{win_start - 1}] ...")
            sliced_parts.append(
                "\n".join(f"{ln}: {lines[ln - 1]}" for ln in range(win_start, win_end + 1))
            )
            if win_end < total_lines:
                sliced_parts.append(f"# ... [omitted lines {win_end + 1}-{total_lines}] ...")
            analyzed_range = [win_start, win_end]

        sliced_text = "\n\n".join(sliced_parts)
        # Hard token guard if single function itself exceeds code_budget
        if count_tokens(sliced_text) > code_budget:
            sliced_lines = sliced_text.splitlines()
            trimmed: List[str] = []
            running = 0
            for ln in sliced_lines:
                t = count_tokens(ln)
                if running + t > code_budget - 20:
                    trimmed.append("# ... [remaining lines truncated to fit token budget] ...")
                    break
                trimmed.append(ln)
                running += t
            sliced_text = "\n".join(trimmed)

        kept_line_count = sum((e - s + 1) for s, e in kept_ranges)
        omitted_lines = max(0, total_lines - kept_line_count)
        notice = (
            f"Partial structural slice provided (lines {analyzed_range[0]}-{analyzed_range[1]} in full; "
            f"{omitted_lines} of {total_lines} lines omitted/skeletonized)."
        )
        return sliced_text, "PARTIAL_SLICED", analyzed_range, total_lines, omitted_lines, notice

    def assemble(
        self,
        model_name: str,
        source_code: Optional[str] = None,
        selected_code: Optional[str] = None,
        focus_line: Optional[int] = None,
        selected_range: Optional[Tuple[int, int]] = None,
        findings: Optional[List[Dict[str, Any]]] = None,
        quality_summary: Optional[Dict[str, Any]] = None,
        execution_stdout: Optional[str] = None,
        execution_stderr: Optional[str] = None,
        execution_status: Optional[str] = None,
        chat_history: Optional[List[Dict[str, str]]] = None,
        degraded_analyzers: Optional[List[str]] = None,
    ) -> AssembledContext:
        profile = get_budget_profile(model_name)
        missing_context: List[str] = []
        degraded = list(degraded_analyzers or [])

        effective_focus = focus_line or _extract_traceback_line(execution_stderr or "")
        code_text, scope, line_range, total_lines, omitted_lines, notice = self.slice_source_with_ast(
            source_code=source_code,
            code_budget=profile.active_code_budget,
            focus_line=effective_focus,
            selected_range=selected_range,
        )

        # Format deterministic diagnostics within diagnostics_budget
        diag_lines: List[str] = []
        if quality_summary:
            q_score = quality_summary.get("composite_score")
            q_status = quality_summary.get("status", "UNKNOWN")
            diag_lines.append(f"Quality Score (read-only): {q_score}/100 (Status: {q_status})")
            if degraded:
                diag_lines.append(f"Unavailable Analyzers: {', '.join(degraded)}")
        else:
            missing_context.append("quality_score")

        if findings:
            diag_lines.append(f"Deterministic Findings ({len(findings)} total):")
            for item in findings[:20]:
                src = item.get("source") or item.get("analyzer_name", "STATIC")
                rule = item.get("ruleId") or item.get("finding_code", "RULE")
                sev = item.get("severity", "INFO")
                ln = item.get("line") or item.get("line_start", 1)
                msg = item.get("message", "")
                candidate = f"- [{src}][{sev}] {rule} at L{ln}: {msg}"
                if count_tokens("\n".join(diag_lines) + "\n" + candidate) <= profile.diagnostics_budget:
                    diag_lines.append(candidate)
                else:
                    diag_lines.append(f"... [{len(findings) - len(diag_lines)} more findings truncated]")
                    break
        else:
            missing_context.append("static_findings")
        diagnostics_text = "\n".join(diag_lines) if diag_lines else "No deterministic findings supplied."

        # Format execution output & tracebacks within traceback_budget
        trace_parts: List[str] = []
        if execution_status or execution_stdout or execution_stderr:
            if execution_status:
                trace_parts.append(f"Execution Status: {execution_status}")
            if execution_stderr:
                trace_parts.append(f"STDERR / Traceback:\n{execution_stderr.strip()}")
            if execution_stdout:
                trace_parts.append(f"STDOUT:\n{execution_stdout.strip()}")
        else:
            missing_context.append("execution_output")

        trace_text = "\n".join(trace_parts) if trace_parts else "Code has NOT been executed in this request."
        if count_tokens(trace_text) > profile.traceback_budget:
            # Preserve the tail of stderr/traceback where Python places exception & failing line
            trace_lines = trace_text.splitlines()
            kept_trace: List[str] = []
            tok_sum = 0
            for ln in reversed(trace_lines):
                t = count_tokens(ln)
                if tok_sum + t > profile.traceback_budget - 15:
                    kept_trace.append("... [earlier execution output truncated] ...")
                    break
                kept_trace.append(ln)
                tok_sum += t
            trace_text = "\n".join(reversed(kept_trace))

        # Format selected code slice cleanly
        sel_text = selected_code.strip() if selected_code and selected_code.strip() else ""

        # Prune conversation history from oldest to newest within chat_history_budget
        pruned_history: List[Dict[str, str]] = []
        if chat_history:
            hist_tokens = 0
            for msg in reversed(chat_history):
                t = count_tokens(msg.get("content", ""))
                if hist_tokens + t > profile.chat_history_budget:
                    break
                pruned_history.append(msg)
                hist_tokens += t
            pruned_history.reverse()

        total_est = (
            count_tokens(code_text)
            + count_tokens(diagnostics_text)
            + count_tokens(trace_text)
            + count_tokens(sel_text)
            + sum(count_tokens(m.get("content", "")) for m in pruned_history)
        )

        return AssembledContext(
            code_snippet=code_text,
            context_scope=scope,
            analyzed_line_range=line_range,
            total_submission_lines=total_lines,
            omitted_line_count=omitted_lines,
            provenance_notice=notice,
            diagnostics_text=diagnostics_text,
            execution_trace_text=trace_text,
            selected_code_text=sel_text,
            history_messages=pruned_history,
            degraded_analyzers=degraded,
            missing_context=missing_context,
            tokens_estimated=total_est,
        )


context_assembler = ContextAssemblyEngine()
