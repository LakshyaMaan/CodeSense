# CodeSense Phase 10 Empirical Evaluation, Security & Performance Report

**Project:** CodeSense — *A Generative AI-Based Intelligent Code Review, Debugging and Explanation Assistant*  
**Deployment Model:** Option A — Single-User Local Application with Extensible Workspace Abstractions  
**Evaluation Date:** 2026-11-27  

---

## 1. Measurement Environment & Hardware Constraints

- **Operating System / Virtualization:** Windows host (`~15.7 GB` system RAM) running Docker Desktop WSL2 (`7.599 GiB` container memory ceiling observed via `docker stats`).
- **GPU Hardware:** NVIDIA GeForce RTX 2050 (`4 GB` VRAM).
- **Ollama Runtime Reality:** Inside the Docker Desktop WSL2 Linux container (`codesense_ollama`), Ollama autodiscovery fell back to **CPU inference** across 6 host threads (`~595–600%` container CPU during active decoding; `2.53–2.89 GiB` container RSS). GPU acceleration is **not claimed** for containerized WSL2 runs.
- **Model:** `qwen2.5-coder:3b` (`1.9 GB` weights on persistent volume `ollama_data`), `AI_CONTEXT_BUDGET_TOKENS = 3000`, `OLLAMA_TIMEOUT_SECONDS = 120.0`.

---

## 2. 20-Program Python Benchmark Evaluation (`scripts/run_benchmark.py`)

Suite location: [`tests/benchmark/manifest.json`](file:///C:/Users/Maan/.gemini/antigravity/scratch/codesense/tests/benchmark/manifest.json) and [`tests/benchmark/programs/`](file:///C:/Users/Maan/.gemini/antigravity/scratch/codesense/tests/benchmark/programs/).  
Raw machine output: [`docs/evaluation/benchmark_results.json`](file:///C:/Users/Maan/.gemini/antigravity/scratch/codesense/docs/evaluation/benchmark_results.json).

### 2.1 Deterministic Static Analysis & Execution Accuracy

| Metric | TP | FP | FN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|
| **Bandit Security Detection** (`P19`, `P20`) | 2 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| **Unused Import Detection** (`P17`, `P20`) | 2 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| **High Cyclomatic Complexity (`CC > 10`)** (`P18`, `P20`) | 2 | 0 | 0 | 1.00 | 1.00 | 1.00 |
| **Expected Runtime Error Caught** (`P16`, `P20`) | 2 | 0 | 0 | 1.00 | 1.00 | 1.00 |

- **Mean Deterministic Quality Score (20 programs):** `85.44 / 100`
- **Clean Baselines (`P01`–`P15`):** Scores `84.69` to `97.47`; all 15 executed cleanly (`SUCCESS`, exit code `0`).
- **Defective Programs (`P16`–`P20`):**
  - `P16` (Boundary IndexError): Executed -> `RUNTIME_ERROR` (`IndexError`); Quality Score `92.26`.
  - `P17` (Unused imports + PEP8 names): Score dropped to `56.89` (`Pylint: 1.43/10`, 6 findings: `W0611`, `W0612`, `C0103`).
  - `P18` (High complexity branching): Score `79.04`, Radon `max_cc = 17`, Pylint `R0911`/`R0917`.
  - `P19` (Unsafe `eval`, `md5`, `subprocess shell=True`): Score `72.30`, Bandit detected 4 findings (`B307`, `B324`, `B404`, `B602`).
  - `P20` (Combined defects + division by zero): Executed -> `RUNTIME_ERROR`, Score `71.39`, `max_cc = 14`, 8 Pylint findings, Bandit `B307`.

### 2.2 AI Subset Evaluation Rubric (`P01`, `P05`, `P16`, `P18`, `P19`, `P20`)

Assessed via structured schema compliance, AST syntax parsing (`ast.parse`), `TestSuiteValidator` gating, score immutability verification, and human inspection of generated summaries/excerpts:

- **AI Review (`6 / 6` succeeded, `23.6s`–`56.8s`):** Referenced exact deterministic findings (`IndexError`, Radon `CC`, Bandit `eval`/`md5`) and never altered deterministic quality scores (`score_before_ai` preserved).
- **AI Debug Patch Synthesis (`P16`, `P20`):** `P16` produced an AST-valid fix in `39.2s`; single-shot `P20` synthesis failed `ast.parse` in `57.8s` and was safely caught by the AST gate (demonstrating why AST pre-validation + bounded repair retry are mandatory).
- **AI Test Generation (`4 / 6` AST-valid suites generated):** `P05` (6 tests), `P16` (5 tests), `P18` (5 tests), `P20` (5 tests) produced clean AST-valid suites (`54.9s`–`96.3s`); `P01` hit the `120s` CPU inference timeout; `P19` produced invalid test AST blocked by `TestSuiteValidator`.

*Scope Limitation:* Evaluating 20 representative Python programs demonstrates core analyzer accuracy and integration behavior, **not** universal correctness across arbitrary Python codebases.

---

## 3. Empirical Performance & Resource Measurements (`scripts/run_performance_eval.py`)

Raw data: [`docs/evaluation/performance_results.json`](file:///C:/Users/Maan/.gemini/antigravity/scratch/codesense/docs/evaluation/performance_results.json).

### 3.1 Backend, Database & Docker Execution Latency

| Operation / Endpoint | Samples | Avg (ms) | Median (ms) | P95 (ms) | Max (ms) |
|---|---|---|---|---|---|
| `GET /health` | 5 | 3.00 | 0.00 | 15.00 | 15.00 |
| `GET /api/v1/health/db` (PostgreSQL `SELECT 1`) | 5 | 18.80 | 16.00 | 32.00 | 32.00 |
| `POST /api/v1/submissions` | 5 | 34.00 | 31.00 | 46.00 | 46.00 |
| `POST /api/v1/quality` (AST+Pylint+Radon+Bandit) | 5 | 593.80 | 594.00 | 640.00 | 640.00 |
| `POST /api/v1/execute` (Docker container run + cleanup) | 5 | 794.20 | 797.00 | 891.00 | 891.00 |
| Concurrent 2x Docker Sandbox Runs | 1 pair | 968.00 | — | — | 968.00 |
| 20-Program Static Analysis Latency | 20 | 628.75 | 601.50 | — | 859.00 |
| 20-Program Docker Execution Latency | 20 | 745.40 | 734.50 | — | 922.00 |

### 3.2 Ollama (`qwen2.5-coder:3b` on WSL2 CPU) Latency & Footprint

- **Short Completion Cold/First Call:** `2875.0 ms` (`14.46 tok/s`)
- **Short Completion Warm Call:** `1813.0 ms` (`14.97 tok/s`)
- **Ollama Internal Prompt Prefill (from container logs):** `~58.4–59.2 tok/s`; Generation: `~11.9–13.4 tok/s`
- **SSE `/api/v1/assistant/chat` Stream (30 token events):** `11968.0 ms` total (`ASGITransport` buffered prefill latency observed)
- **Container Memory Usage:** `codesense_ollama`: `2.53–2.89 GiB / 7.599 GiB` (`38.06%`); `codesense_postgres`: `39.27 MiB / 7.599 GiB` (`0.50%`).

---

## 4. Security & Isolation Verification Summary (`tests/test_phase10_security_and_e2e.py`)

### 4.1 Verified Controls
- **Docker Effective Runtime Inspection:** Confirmed `--network none` (`NetworkMode=none`), `ReadonlyRootfs=True`, non-root `User=1000:1000`, `CapDrop=["ALL"]`, `no-new-privileges:true`, `Memory=268435456` (`256m`), `NanoCpus=500000000` (`0.5 CPU`), `PidsLimit=32`, `/tmp` tmpfs (`rw,noexec,nosuid,nodev,size=32m`), zero host directory binds, zero `/var/run/docker.sock` mounts, and container cleanup.
- **Sandbox Secret & Filesystem Isolation Probing:** Confirmed inside running sandbox container: `os.getuid() == 1000`, `DATABASE_URL`/`POSTGRES_PASSWORD` absent from `os.environ`, write to `/etc` raises `OSError`, outbound TCP socket to `1.1.1.1:80` raises `OSError`.
- **Application & AI Security:** Cross-site `POST` (`sec-fetch-site: cross-site`) rejected HTTP `403`, invalid `Host` rejected HTTP `400`, disallowed `Origin` rejected HTTP `403`, `>64KB` rejected HTTP `413` (`application/problem+json` RFC 9457), prompt injection comment inside `<source_code>` did not alter deterministic quality score, rejected/tautological test suites blocked HTTP `422` prior to Docker.

### 4.2 Residual Risks & Operational Assumptions
1. **Docker Daemon Privilege Boundary:** FastAPI accesses `/var/run/docker.sock` to spawn sibling sandbox containers; container compromise of the backend would inherit Docker socket control on the local host (mitigated by localhost binding, CSRF/CORS/Host guards, and never mounting `docker.sock` into `codesense-runner` containers).
2. **Host Kernel Dependency:** Cgroups/namespaces isolate execution containers but do not provide hardware-VM isolation against unpatched host Linux kernel zero-days.
3. **Local LLM Hallucination & CPU Latency Risk:** `qwen2.5-coder:3b` on CPU can occasionally time out (`120s`) on large structured test outputs or emit imperfect code/expectations; safeguarded via AST gates, `INFERRED / UNVERIFIED` provenance flags, and non-blocking deterministic fallback.
