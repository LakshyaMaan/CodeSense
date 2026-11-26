from typing import Tuple, List
import radon.complexity as cc
import radon.metrics as mi
import radon.raw as raw

from app.services.analyzers.ast_analyzer import extract_safe_snippet
from app.services.analyzers.models import FindingItem, RadonMetrics, FunctionComplexity


class RadonAnalyzer:
    """Deterministic Complexity and Maintainability Analyzer using Radon.
    Extracts Cyclomatic Complexity, Maintainability Index, Halstead metrics, and raw LOC/SLOC.
    """

    @staticmethod
    def calculate_cc_penalty(complexity: int) -> int:
        if complexity <= 5:
            return 0
        elif complexity <= 10:
            return 5
        elif complexity <= 20:
            return 10
        elif complexity <= 30:
            return 20
        elif complexity <= 40:
            return 30
        else:
            return 40

    def analyze(self, source_code: str) -> Tuple[RadonMetrics, List[FindingItem]]:
        findings: List[FindingItem] = []
        function_complexities: List[FunctionComplexity] = []
        source_lines = source_code.splitlines()

        # 1. Cyclomatic Complexity
        try:
            blocks = cc.cc_visit(source_code)
        except Exception:
            blocks = []

        total_cc = 0
        max_cc = 1 if not blocks else 0
        for block in blocks:
            penalty = self.calculate_cc_penalty(block.complexity)
            rank = cc.cc_rank(block.complexity)
            end_line = getattr(block, "endline", block.lineno) or block.lineno
            fc = FunctionComplexity(
                name=block.name,
                complexity=block.complexity,
                rank=rank,
                line_start=block.lineno,
                line_end=end_line,
                penalty=penalty,
            )
            function_complexities.append(fc)
            total_cc += block.complexity
            if block.complexity > max_cc:
                max_cc = block.complexity

            if block.complexity >= 6:
                severity = "HIGH" if block.complexity > 20 else ("MEDIUM" if block.complexity > 10 else "LOW")
                findings.append(
                    FindingItem(
                        analyzer_name="RADON",
                        finding_code=f"RADON-CC-{rank}",
                        severity=severity,
                        category="COMPLEXITY",
                        message=f"Function '{block.name}' has Cyclomatic Complexity of {block.complexity} (Rank {rank}). Penalty: {penalty} pts.",
                        line_start=block.lineno,
                        line_end=end_line,
                        col_start=getattr(block, "col_offset", 0),
                        snippet=extract_safe_snippet(source_lines, block.lineno, block.lineno),
                        raw_metadata={
                            "function": block.name,
                            "complexity": block.complexity,
                            "rank": rank,
                            "penalty": penalty,
                            "remediation": "Decompose conditional branches into smaller functions to reduce cyclomatic complexity.",
                        },
                    )
                )

        avg_cc = (total_cc / len(blocks)) if blocks else 1.0
        max_rank = cc.cc_rank(max_cc)

        # 2. Maintainability Index
        try:
            raw_mi = mi.mi_visit(source_code, multi=True)
            maintainability = max(0.0, min(100.0, float(raw_mi)))
        except Exception:
            maintainability = 100.0

        if maintainability < 65.0:
            findings.append(
                FindingItem(
                    analyzer_name="RADON",
                    finding_code="RADON-LOW-MI",
                    severity="HIGH" if maintainability < 50.0 else "MEDIUM",
                    category="MAINTAINABILITY",
                    message=f"Module Maintainability Index is low ({maintainability:.2f}/100). Consider modular refactoring.",
                    line_start=1,
                    line_end=1,
                    col_start=0,
                    raw_metadata={"maintainability_index": round(maintainability, 2)},
                )
            )

        # 3. Halstead Metrics
        halstead_dict = {}
        try:
            h_res = mi.h_visit(source_code)
            if h_res and h_res.total:
                halstead_dict = {
                    "vocabulary": h_res.total.vocabulary,
                    "length": h_res.total.length,
                    "volume": round(float(h_res.total.volume), 2),
                    "difficulty": round(float(h_res.total.difficulty), 2),
                    "effort": round(float(h_res.total.effort), 2),
                    "bugs": round(float(h_res.total.bugs), 4),
                }
        except Exception:
            halstead_dict = {}

        # 4. Raw Metrics
        try:
            raw_stats = raw.analyze(source_code)
            loc = raw_stats.loc
            sloc = raw_stats.sloc
            comments = raw_stats.comments
        except Exception:
            loc = len(source_lines)
            sloc = loc
            comments = 0

        comment_ratio = round(comments / loc, 4) if loc > 0 else 0.0

        metrics = RadonMetrics(
            cyclomatic_complexity=round(avg_cc, 2),
            max_complexity=max_cc,
            max_rank=max_rank,
            maintainability_index=round(maintainability, 2),
            function_complexities=function_complexities,
            loc=loc,
            sloc=sloc,
            comments=comments,
            comment_ratio=comment_ratio,
            halstead=halstead_dict,
        )

        return metrics, findings


radon_analyzer = RadonAnalyzer()
