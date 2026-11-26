import asyncio
import json
import statistics
import sys
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List

# Ensure backend package is importable cleanly
ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.services.analyzers.orchestrator import orchestration_service
from app.services.docker_runner import execution_service
from app.services.ai.context_assembler import context_assembler
from app.services.ai.ollama_client import ollama_client
from app.services.ai.prompts import PromptTemplateKey, prompt_registry
from app.services.ai.schemas import AIDebugPatchLLMOutput, AIExplanationLLMOutput, AIReviewLLMOutput
from app.services.testing.grounding import extract_grounding_context
from app.services.testing.validator import test_suite_validator
from app.services.testing.schemas import TestGenerateLLMOutput

BENCH_DIR = ROOT_DIR / "tests" / "benchmark"
MANIFEST_PATH = BENCH_DIR / "manifest.json"
OUT_JSON_PATH = ROOT_DIR / "docs" / "evaluation" / "benchmark_results.json"


async def evaluate_benchmark(run_ai_subset: bool = True) -> Dict[str, Any]:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    programs = manifest["programs"]

    results: List[Dict[str, Any]] = []
    # Precision / recall accumulators for deterministic expectation categories
    tp_bandit = fp_bandit = fn_bandit = 0
    tp_unused_imp = fp_unused_imp = fn_unused_imp = 0
    tp_high_cc = fp_high_cc = fn_high_cc = 0
    tp_syntax_or_exec_fail = fn_syntax_or_exec_fail = 0
    quality_scores: List[float] = []
    analysis_latencies_ms: List[float] = []
    exec_latencies_ms: List[float] = []

    ai_eval_items: List[Dict[str, Any]] = []
    ai_target_ids = {p["program_id"] for p in programs if p.get("ai_review_required")}

    for prog in programs:
        pid = prog["program_id"]
        src_path = BENCH_DIR / prog["file"]
        source_code = src_path.read_text(encoding="utf-8")

        # 1. Deterministic static analysis & quality scoring
        t0 = time.monotonic()
        analysis_res, calc_score = await orchestration_service.analyze(source_code)
        ana_ms = round((time.monotonic() - t0) * 1000, 2)
        analysis_latencies_ms.append(ana_ms)

        score_val = float(calc_score.composite_score)
        quality_scores.append(score_val)

        # Sandbox execution
        exec_res = await execution_service.execute_code(source_code=source_code)
        exec_latencies_ms.append(float(exec_res.duration_ms))

        # Summarize analyzer findings
        ast_codes = [f.finding_code for f in analysis_res.findings if f.analyzer_name == "AST"]
        pylint_codes = [f.finding_code for f in analysis_res.findings if f.analyzer_name == "PYLINT"]
        bandit_codes = [f.finding_code for f in analysis_res.findings if f.analyzer_name == "BANDIT"]
        max_cc = analysis_res.radon_metrics.max_complexity if analysis_res.radon_metrics else 0

        # Deterministic precision/recall checks
        expect_bandit = bool(prog["expected_bandit_findings"])
        got_bandit = len(bandit_codes) > 0
        if expect_bandit and got_bandit:
            tp_bandit += 1
        elif (not expect_bandit) and got_bandit:
            fp_bandit += 1
        elif expect_bandit and (not got_bandit):
            fn_bandit += 1

        expect_unused = any("unused" in x.lower() for x in prog["expected_pylint_findings"] + prog["expected_ast_findings"])
        got_unused = any(c in ("W0611", "AST-IMP-001") for c in pylint_codes + ast_codes)
        if expect_unused and got_unused:
            tp_unused_imp += 1
        elif (not expect_unused) and got_unused:
            fp_unused_imp += 1
        elif expect_unused and (not got_unused):
            fn_unused_imp += 1

        expect_high_cc = prog["expected_radon_metrics"].get("expect_cc_gt_10", False)
        got_high_cc = max_cc > 10
        if expect_high_cc and got_high_cc:
            tp_high_cc += 1
        elif (not expect_high_cc) and got_high_cc:
            fp_high_cc += 1
        elif expect_high_cc and (not got_high_cc):
            fn_high_cc += 1

        expect_exec_err = prog.get("expect_runtime_error", False)
        if expect_exec_err:
            if exec_res.status != "SUCCESS":
                tp_syntax_or_exec_fail += 1
            else:
                fn_syntax_or_exec_fail += 1

        entry: Dict[str, Any] = {
            "program_id": pid,
            "title": prog["title"],
            "category": prog["category"],
            "execution_status": exec_res.status,
            "execution_exit_code": exec_res.exit_code,
            "execution_duration_ms": float(exec_res.duration_ms),
            "analysis_latency_ms": ana_ms,
            "composite_quality_score": score_val,
            "quality_status": calc_score.status,
            "pylint_raw_rating": float(calc_score.pylint_raw_rating) if calc_score.pylint_raw_rating is not None else None,
            "mi_raw_score": float(calc_score.mi_raw_score) if calc_score.mi_raw_score is not None else None,
            "max_cc": max_cc,
            "finding_counts": {
                "AST": len(ast_codes),
                "PYLINT": len(pylint_codes),
                "BANDIT": len(bandit_codes),
            },
            "ast_codes": sorted(set(ast_codes)),
            "pylint_codes": sorted(set(pylint_codes)),
            "bandit_codes": sorted(set(bandit_codes)),
        }

        # 2. Live AI evaluation on designated benchmark programs
        if run_ai_subset and pid in ai_target_ids:
            ctx = context_assembler.assemble(
                model_name=ollama_client.default_model,
                source_code=source_code,
                findings=[
                    {"source": f.analyzer_name, "ruleId": f.finding_code, "severity": f.severity, "line": f.line_start, "message": f.message}
                    for f in analysis_res.findings
                ],
                quality_summary={"composite_score": score_val, "status": calc_score.status},
                execution_stderr=exec_res.stderr,
                execution_stdout=exec_res.stdout,
                execution_status=exec_res.status,
            )
            ai_rec: Dict[str, Any] = {"program_id": pid, "score_before_ai": score_val}

            # Review test
            try:
                t_rev = time.monotonic()
                rev_out, _ = await ollama_client.generate_structured_json(
                    messages=[
                        {"role": "system", "content": prompt_registry.get_system_prompt(PromptTemplateKey.REVIEW_SUMMARY, ctx)},
                        {"role": "user", "content": prompt_registry.build_context_user_prompt(ctx, "Provide executive review.")},
                    ],
                    schema_cls=AIReviewLLMOutput,
                )
                ai_rec["review_ok"] = True
                ai_rec["review_latency_ms"] = round((time.monotonic() - t_rev) * 1000, 2)
                ai_rec["review_summary_excerpt"] = rev_out.executive_summary[:180]
            except Exception as exc:
                ai_rec["review_ok"] = False
                ai_rec["review_error"] = str(exc)

            # Debug patch test on failing programs
            if expect_exec_err:
                try:
                    import ast as _ast
                    t_dbg = time.monotonic()
                    dbg_out, _ = await ollama_client.generate_structured_json(
                        messages=[
                            {"role": "system", "content": prompt_registry.get_system_prompt(PromptTemplateKey.PATCH_GENERATION, ctx)},
                            {"role": "user", "content": prompt_registry.build_context_user_prompt(ctx, "Diagnose traceback and return syntactically valid patched_code.")},
                        ],
                        schema_cls=AIDebugPatchLLMOutput,
                        max_tokens=2048,
                    )
                    from app.services.ai.ollama_client import strip_python_fences
                    patched = strip_python_fences(dbg_out.patched_code)
                    try:
                        _ast.parse(patched)
                        ast_valid = True
                    except SyntaxError:
                        ast_valid = False
                    ai_rec["debug_patch_ok"] = True
                    ai_rec["debug_patch_ast_valid"] = ast_valid
                    ai_rec["debug_latency_ms"] = round((time.monotonic() - t_dbg) * 1000, 2)
                except Exception as exc:
                    ai_rec["debug_patch_ok"] = False
                    ai_rec["debug_error"] = str(exc)

            # Test generation check
            try:
                t_tst = time.monotonic()
                gr = extract_grounding_context(source_code)
                tst_out, _ = await ollama_client.generate_structured_json(
                    messages=[
                        {"role": "system", "content": prompt_registry.get_system_prompt(PromptTemplateKey.TEST_GEN_PREPARATION, ctx)},
                        {"role": "user", "content": prompt_registry.build_context_user_prompt(ctx, f"{gr.formatted_summary}\nGenerate compact 5-partition Pytest tests importing from submission.")},
                    ],
                    schema_cls=TestGenerateLLMOutput,
                    max_tokens=2048,
                )
                from app.services.ai.ollama_client import strip_python_fences
                tcode = strip_python_fences(tst_out.test_code)
                tval = test_suite_validator.validate(tcode)
                ai_rec["test_gen_ok"] = True
                ai_rec["test_gen_ast_valid"] = tval.is_valid
                ai_rec["test_gen_count"] = len(tval.validated_test_names)
                ai_rec["test_gen_latency_ms"] = round((time.monotonic() - t_tst) * 1000, 2)
            except Exception as exc:
                ai_rec["test_gen_ok"] = False
                ai_rec["test_gen_error"] = str(exc)

            entry["ai_evaluation"] = ai_rec
            ai_eval_items.append(ai_rec)

        results.append(entry)
        print(
            f"[{pid}] {prog['title']} | Exec={exec_res.status} ({exec_res.duration_ms}ms) | "
            f"Score={score_val} | CC={max_cc} | Findings AST={len(ast_codes)} Pylint={len(pylint_codes)} Bandit={len(bandit_codes)}"
        )

    def _prf(tp: int, fp: int, fn: int) -> Dict[str, float]:
        prec = tp / (tp + fp) if (tp + fp) > 0 else 1.0
        rec = tp / (tp + fn) if (tp + fn) > 0 else 1.0
        f1 = (2 * prec * rec) / (prec + rec) if (prec + rec) > 0 else 0.0
        return {"tp": tp, "fp": fp, "fn": fn, "precision": round(prec, 4), "recall": round(rec, 4), "f1": round(f1, 4)}

    report = {
        "total_programs": len(programs),
        "model": ollama_client.default_model,
        "summary_metrics": {
            "bandit_security_detection": _prf(tp_bandit, fp_bandit, fn_bandit),
            "unused_import_detection": _prf(tp_unused_imp, fp_unused_imp, fn_unused_imp),
            "high_complexity_detection": _prf(tp_high_cc, fp_high_cc, fn_high_cc),
            "expected_runtime_error_caught": {"tp": tp_syntax_or_exec_fail, "fn": fn_syntax_or_exec_fail},
            "mean_quality_score": round(statistics.mean(quality_scores), 2),
            "analysis_latency_ms": {
                "avg": round(statistics.mean(analysis_latencies_ms), 2),
                "median": round(statistics.median(analysis_latencies_ms), 2),
                "max": round(max(analysis_latencies_ms), 2),
            },
            "execution_latency_ms": {
                "avg": round(statistics.mean(exec_latencies_ms), 2),
                "median": round(statistics.median(exec_latencies_ms), 2),
                "max": round(max(exec_latencies_ms), 2),
            },
        },
        "ai_subset_evaluated": len(ai_eval_items),
        "programs": results,
    }

    OUT_JSON_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    await ollama_client.close()
    return report


if __name__ == "__main__":
    rep = asyncio.run(evaluate_benchmark(run_ai_subset=True))
    print("\n=== BENCHMARK SUMMARY ===")
    print(json.dumps(rep["summary_metrics"], indent=2))
