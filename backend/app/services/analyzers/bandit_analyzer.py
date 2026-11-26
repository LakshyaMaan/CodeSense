import asyncio
import json
import logging
import os
import sys
import tempfile
from typing import Tuple, List

from app.services.analyzers.models import FindingItem, BanditMetrics, BanditIssue

logger = logging.getLogger("codesense.bandit")


class BanditAnalyzer:
    """Deterministic Bandit Security Scanner.
    Detects dynamic code execution, unsafe deserialization, shell injection, hardcoded secrets, etc.
    Never executes user code.
    """

    SEVERITY_BASE = {
        "LOW": 10,
        "MEDIUM": 25,
        "HIGH": 50,
    }

    CONFIDENCE_MULTIPLIER = {
        "HIGH": 1.0,
        "MEDIUM": 0.8,
        "LOW": 0.5,
    }

    @classmethod
    def calculate_deduction(cls, severity: str, confidence: str) -> int:
        base = cls.SEVERITY_BASE.get(severity.upper(), 10)
        multiplier = cls.CONFIDENCE_MULTIPLIER.get(confidence.upper(), 0.8)
        return int(round(base * multiplier))

    async def analyze(self, source_code: str) -> Tuple[BanditMetrics, List[FindingItem]]:
        findings: List[FindingItem] = []
        issues: List[BanditIssue] = []
        total_deductions = 0
        temp_path: str = ""

        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as f:
            f.write(source_code)
            temp_path = f.name

        try:
            cmd = [
                sys.executable,
                "-m",
                "bandit",
                "-f",
                "json",
                "-q",
                temp_path,
            ]
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=8.0)

            data = {}
            if stdout:
                try:
                    data = json.loads(stdout.decode("utf-8", errors="replace"))
                except json.JSONDecodeError:
                    data = {}

            raw_results = data.get("results", [])

            for item in raw_results:
                sev = item.get("issue_severity", "MEDIUM").upper()
                conf = item.get("issue_confidence", "MEDIUM").upper()
                test_id = item.get("test_id", "B000")
                issue_text = item.get("issue_text", "Security finding detected.")
                line = max(1, item.get("line_number", 1))
                line_range = item.get("line_range", [line])
                end_line = max(line, line_range[-1] if line_range else line)
                col = item.get("col_offset", 0)

                deduction = self.calculate_deduction(sev, conf)
                total_deductions += deduction

                issue_obj = BanditIssue(
                    test_id=test_id,
                    issue_text=issue_text,
                    severity=sev,
                    confidence=conf,
                    line_number=line,
                    code_snippet=item.get("code", "").strip(),
                    cwe=str(item.get("issue_cwe", {}).get("id", "")) if item.get("issue_cwe") else None,
                    deduction=deduction,
                )
                issues.append(issue_obj)

                findings.append(
                    FindingItem(
                        analyzer_name="BANDIT",
                        finding_code=test_id,
                        severity=sev if sev in ("LOW", "MEDIUM", "HIGH") else "MEDIUM",
                        category="SECURITY",
                        message=f"{issue_text} (Confidence: {conf}, Deduction: -{deduction} pts)",
                        line_start=line,
                        line_end=end_line,
                        col_start=col,
                        raw_metadata={
                            "confidence": conf,
                            "cwe": issue_obj.cwe,
                            "deduction": deduction,
                            "code": issue_obj.code_snippet,
                        },
                    )
                )

            metrics = BanditMetrics(
                total_deductions=total_deductions,
                issues=issues,
            )
            return metrics, findings

        except Exception as e:
            logger.error("Bandit analysis failed: %s", e, exc_info=True)
            raise
        finally:
            if temp_path and os.path.exists(temp_path):
                try:
                    os.unlink(temp_path)
                except OSError:
                    pass


bandit_analyzer = BanditAnalyzer()
