import asyncio
import logging
import time
from decimal import Decimal
from typing import Tuple, List

from app.services.analyzers.models import AnalysisResult, FindingItem
from app.services.analyzers.ast_analyzer import ast_analyzer
from app.services.analyzers.radon_analyzer import radon_analyzer
from app.services.analyzers.pylint_analyzer import pylint_analyzer
from app.services.analyzers.bandit_analyzer import bandit_analyzer
from app.services.scoring_engine import scoring_engine, CalculatedQualityScore

logger = logging.getLogger("codesense.orchestrator")


class AnalysisOrchestrationService:
    """Coordinates deterministic static analyzers: AST, Pylint, Radon, and Bandit.
    Ensures safe, bounded execution without blocking FastAPI.
    Handles partial analyzer degradation independently.
    """

    async def analyze(self, source_code: str) -> Tuple[AnalysisResult, CalculatedQualityScore]:
        t0 = time.monotonic()
        all_findings: List[FindingItem] = []
        missing_analyzers: List[str] = []

        # 1. AST Parser and Syntax Analysis (Always runs first)
        syntax_valid, syntax_err, err_line, err_col, ast_findings, ast_details = ast_analyzer.analyze(source_code)
        all_findings.extend(ast_findings)

        if not syntax_valid:
            duration = Decimal(str(round((time.monotonic() - t0) * 1000, 2)))
            result = AnalysisResult(
                status="UNAVAILABLE_SYNTAX_ERROR",
                syntax_valid=False,
                syntax_error=syntax_err,
                syntax_line=err_line,
                syntax_col=err_col,
                findings=all_findings,
                ast_details=ast_details,
                missing_analyzers=["PYLINT", "RADON", "BANDIT"],
                duration_ms=duration,
            )
            score = scoring_engine.calculate(
                syntax_valid=False,
                pylint_metrics=None,
                radon_metrics=None,
                bandit_metrics=None,
                missing_analyzers=["AST", "PYLINT", "RADON", "BANDIT"],
            )
            return result, score

        # 2. Run Pylint, Radon, and Bandit concurrently in thread/subprocess
        # Radon is pure Python CPU-bound, can run directly in asyncio executor
        loop = asyncio.get_running_loop()

        async def run_radon():
            return await loop.run_in_executor(None, radon_analyzer.analyze, source_code)

        pylint_task = asyncio.create_task(pylint_analyzer.analyze(source_code))
        radon_task = asyncio.create_task(run_radon())
        bandit_task = asyncio.create_task(bandit_analyzer.analyze(source_code))

        results = await asyncio.gather(
            pylint_task,
            radon_task,
            bandit_task,
            return_exceptions=True,
        )

        pylint_res, radon_res, bandit_res = results

        # Process Pylint
        pylint_metrics = None
        if isinstance(pylint_res, Exception):
            logger.warning("Pylint analyzer failed: %s", pylint_res)
            missing_analyzers.append("PYLINT")
        else:
            pylint_metrics, p_findings = pylint_res
            all_findings.extend(p_findings)

        # Process Radon
        radon_metrics = None
        if isinstance(radon_res, Exception):
            logger.warning("Radon analyzer failed: %s", radon_res)
            missing_analyzers.append("RADON")
        else:
            radon_metrics, r_findings = radon_res
            all_findings.extend(r_findings)

        # Process Bandit
        bandit_metrics = None
        if isinstance(bandit_res, Exception):
            logger.warning("Bandit analyzer failed: %s", bandit_res)
            missing_analyzers.append("BANDIT")
        else:
            bandit_metrics, b_findings = bandit_res
            all_findings.extend(b_findings)

        # 3. Calculate Deterministic Quality Score
        score = scoring_engine.calculate(
            syntax_valid=True,
            pylint_metrics=pylint_metrics,
            radon_metrics=radon_metrics,
            bandit_metrics=bandit_metrics,
            missing_analyzers=missing_analyzers,
        )

        duration = Decimal(str(round((time.monotonic() - t0) * 1000, 2)))
        status = "DEGRADED_PARTIAL" if missing_analyzers else "COMPLETED"

        result = AnalysisResult(
            status=status,
            syntax_valid=True,
            findings=all_findings,
            ast_details=ast_details,
            pylint_metrics=pylint_metrics,
            radon_metrics=radon_metrics,
            bandit_metrics=bandit_metrics,
            missing_analyzers=missing_analyzers,
            duration_ms=duration,
        )

        return result, score


orchestration_service = AnalysisOrchestrationService()
