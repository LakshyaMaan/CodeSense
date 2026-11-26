import asyncio
import json
import logging
import os
import sys
import tempfile
from pathlib import Path
from typing import Tuple, List

from app.services.analyzers.ast_analyzer import extract_safe_snippet
from app.services.analyzers.models import FindingItem, PylintMetrics

logger = logging.getLogger("codesense.pylint")

PYLINTRC_PATH = Path(__file__).resolve().parents[3] / "pylintrc"


class PylintAnalyzer:
    """Deterministic Pylint Analyzer.
    Executes Pylint in an isolated, non-blocking subprocess using the versioned CodeSense pylintrc.
    Extracts Pylint Global Evaluation Rating (/10) and structured diagnostics.
    """

    SEVERITY_MAP = {
        "fatal": "CRITICAL",
        "error": "HIGH",
        "warning": "MEDIUM",
        "refactor": "LOW",
        "convention": "INFO",
        "info": "INFO",
    }

    CATEGORY_MAP = {
        "fatal": "SYNTAX",
        "error": "MAINTAINABILITY",
        "warning": "MAINTAINABILITY",
        "refactor": "COMPLEXITY",
        "convention": "STYLE",
        "info": "STYLE",
    }

    async def analyze(self, source_code: str) -> Tuple[PylintMetrics, List[FindingItem]]:
        findings: List[FindingItem] = []
        global_rating = 10.0
        temp_path: str = ""
        source_lines = source_code.splitlines()

        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as f:
            f.write(source_code)
            temp_path = f.name

        try:
            cmd = [
                sys.executable,
                "-m",
                "pylint",
                "--output-format=json2",
                "--persistent=n",
                "--score=y",
            ]
            if PYLINTRC_PATH.exists():
                cmd.append(f"--rcfile={PYLINTRC_PATH}")
            cmd.append(temp_path)

            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout_raw, _ = await asyncio.wait_for(proc.communicate(), timeout=10.0)

            raw_msgs = []
            if stdout_raw:
                try:
                    data = json.loads(stdout_raw.decode("utf-8", errors="replace"))
                    raw_msgs = data.get("messages", [])
                    stats = data.get("statistics", {})
                    if "score" in stats and stats["score"] is not None:
                        global_rating = float(stats["score"])
                except (json.JSONDecodeError, TypeError, ValueError):
                    raw_msgs = []

            for msg in raw_msgs:
                msg_type = msg.get("type", "convention").lower()
                severity = self.SEVERITY_MAP.get(msg_type, "INFO")
                category = self.CATEGORY_MAP.get(msg_type, "STYLE")
                line = max(1, int(msg.get("line") or 1))
                end_line = max(line, int(msg.get("endLine") or line))
                col = int(msg.get("column") or 0)
                end_col = msg.get("endColumn")
                symbol = msg.get("symbol", "")
                msg_text = msg.get("message", "")

                findings.append(
                    FindingItem(
                        analyzer_name="PYLINT",
                        finding_code=msg.get("messageId") or msg.get("message-id") or "C0001",
                        severity=severity,
                        category=category,
                        message=f"{symbol}: {msg_text}".strip(": "),
                        line_start=line,
                        line_end=end_line,
                        col_start=col,
                        col_end=end_col,
                        snippet=extract_safe_snippet(source_lines, line, line),
                        raw_metadata={
                            "symbol": symbol,
                            "module": msg.get("module"),
                            "pylint_type": msg.get("type"),
                        },
                    )
                )

            metrics = PylintMetrics(
                global_rating=round(global_rating, 2),
                messages=raw_msgs,
            )
            return metrics, findings

        except Exception as e:
            logger.error("Pylint analysis failed: %s", e, exc_info=True)
            raise
        finally:
            if temp_path and os.path.exists(temp_path):
                try:
                    os.unlink(temp_path)
                except OSError:
                    pass


pylint_analyzer = PylintAnalyzer()
