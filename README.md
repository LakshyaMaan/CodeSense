# CodeSense

> **A Generative AI-Based Intelligent Code Review, Debugging and Explanation Assistant**

CodeSense is a local-first Python code intelligence workstation pairing deterministic static analyzers (**Python AST**, **Pylint**, **Radon**, **Bandit**), isolated containerized execution (**Docker** + non-root CPython + Pytest), **PostgreSQL** persistence, and local Generative AI inference (**Ollama** + `qwen2.5-coder:3b`) behind a **React + TypeScript + Monaco Editor** developer workspace.

---

## 1. Problem Statement & Design Philosophy

Pure LLM coding tools suffer from hallucinated bug scores, unverified fixes, unsafe execution of untrusted snippets, and false confidence on undocumented behavior. CodeSense addresses these gaps through three core principles:

1. **Deterministic-First Scoring:** Numerical Code Quality Scores ($0\text{--}100$) are computed strictly by Pylint, Radon, Bandit, and Python AST formulas—never by an LLM.
2. **Sandbox-Isolated Execution:** All user Python code and AI-generated Pytest suites execute inside ephemeral, network-disabled, read-only, non-root Docker containers.
3. **Traceable Provenance & Honest Verification:** Inferred test expectations are explicitly flagged `INFERRED / UNVERIFIED`, AST tautology/security filters block unsafe tests, and automated patch verification explicitly states that passing tests never prove complete mathematical correctness.

---

## 2. Six Core Modules

| Module | Capability | Grounding & Controls |
|---|---|---|
| **1. Intelligent Code Review** | AST syntax/structure + Pylint lint + AI executive summary | Deterministic findings strictly separated from AI commentary |
| **2. AI-Powered Debugging** | Sandboxed execution traceback capture, root-cause diagnosis & unified diff patch | `ast.parse` syntax gate + explicit manual Monaco editor application |
| **3. Code Explanation & Learning** | Beginner, Intermediate, and Advanced tiers + line-by-line & Big-O walkthroughs | Context budget trimming + AST structural slicing disclosures |
| **4. Code Quality & Optimization** | Composite score ($0\text{--}100$), Radon complexity, Maintainability Index, Bandit scan | Deterministic weighted formula with `DEGRADED_PARTIAL` renormalization |
| **5. Automated Testing & Patch Verification** | Grounded 5-partition Pytest synthesis (`NORMAL`, `BOUNDARY`, `INVALID`, `EMPTY_NULL`, `LARGE_INPUT`) | AST tautology/security filter, `INFERRED / UNVERIFIED` user confirmation, pre/post Docker patch verification |
| **6. Context-Aware AI Assistant** | Streaming SSE chat over workspace code, tracebacks, findings, quality, and tests | PostgreSQL conversation history, cooperative disconnect cancellation, anti-hallucination rules |

---

## 3. System Architecture & Technology Stack

- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, Monaco Editor (`127.0.0.1:5173`)
- **Backend:** Python 3.12 (3.10+ compatible), FastAPI, Uvicorn, Pydantic v2 (`127.0.0.1:8000`)
- **Database:** PostgreSQL 15+, SQLAlchemy 2.0 (async + `asyncpg`), Alembic (`0001_initial`, `0002_phase9_metadata`)
- **Execution Sandbox:** Docker (`codesense-runner:latest` on `python:3.10-slim` + `pytest` + `tini`)
- **Static Analyzers:** Python `ast`, Pylint, Radon, Bandit
- **Generative AI:** Local Ollama HTTP API + `qwen2.5-coder:3b`
- **Transport:** REST JSON (`/api/v1/*`, RFC 9457 Problem Details) + Server-Sent Events (`/api/v1/assistant/chat`)

---

## 4. Hardware Requirements & Prerequisites

- **OS:** Windows 10/11 (with Docker Desktop WSL2), Linux, or macOS
- **RAM:** 16 GB system RAM recommended (~2.9 GB consumed by `qwen2.5-coder:3b` container + PostgreSQL/FastAPI)
- **GPU (Optional):** 4+ GB VRAM NVIDIA GPU supported when Ollama runs natively on host/CUDA; inside Docker Desktop WSL2 CPU fallback operates cleanly across multi-core CPUs (`~12–15 tok/s` observed on `qwen2.5-coder:3b`)
- **Prerequisites:** Docker Engine / Docker Desktop with Docker Compose v2 (`docker compose`)
  - *For local non-Docker dev:* Python 3.10+, Node.js 18+, npm

---

## 5. One-Command Docker Compose Deployment (Recommended)

### Step 1: Environment Configuration
Copy the template environment file:
```bash
cp .env.example .env
```

### Step 2: Ensure Ollama Model Volume Exists (No Unnecessary Redownload)
CodeSense mounts the external persistent volume `ollama_data`.
- If `ollama_data` already contains `qwen2.5-coder:3b`, Compose reuses it immediately.
- On a **brand-new machine**, create the volume and pull the model once (`~1.9 GB`):
```bash
docker volume create ollama_data
docker compose up -d ollama
docker exec codesense_ollama ollama pull qwen2.5-coder:3b
```

### Step 3: Start the Complete Stack
```bash
docker compose up -d --build
```
This builds `codesense-runner:latest`, `codesense_backend` (waiting for PostgreSQL readiness and running `alembic upgrade head` automatically), `codesense_frontend`, PostgreSQL (`db`), and Ollama (`ollama`) — all bound strictly to `127.0.0.1`:

- **Frontend UI:** `http://127.0.0.1:5173`
- **Backend API & Swagger:** `http://127.0.0.1:8000` (`/docs`, `/api/v1/health`)
- **PostgreSQL:** `127.0.0.1:5432`
- **Ollama API:** `127.0.0.1:11434`

### Stopping Safely (Preserves All Data & Models)
```bash
docker compose down
```
*(Avoid `-v` during normal operation so PostgreSQL submissions and the `qwen2.5-coder:3b` model volume remain preserved.)*

---

## 6. Alternative Local Developer Startup (Without Containerizing Backend/Frontend)

```bash
# 1. Start PostgreSQL and Ollama
docker compose up -d db ollama

# 2. Build execution runner image once
docker build -t codesense-runner:latest ./docker/runner

# 3. Backend (from backend/)
cd backend
python -m venv .venv
.venv\Scripts\activate      # Windows (or source .venv/bin/activate on Linux/macOS)
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# 4. Frontend (from frontend/)
cd frontend
npm install
npm run dev
```

---

## 7. How to Use CodeSense (19-Step Demonstration Workflow)

1. Open `http://127.0.0.1:5173` to view the **Dashboard** (live quality state, sandbox isolation summary, model status, preset launchers).
2. Click **Open Active Workspace** (or choose the **Binary Search Off-By-One Bug** preset).
3. Inspect/edit Python code in **Monaco Editor** (`1000`-line / `64 KB` ingress limit).
4. Click **Run Code** to execute inside the hardened Docker sandbox; view `stdout`, `stderr` (`IndexError`), and sandbox metrics in the bottom panel.
5. Open the **Code Review** tab to inspect deterministic AST/Pylint/Bandit line findings alongside the AI executive summary.
6. Open **Quality Breakdown** to inspect the deterministic Quality Score ($0.40 \cdot S_{\text{pylint}} + 0.30 \cdot S_{\text{mi}} + 0.15 \cdot S_{\text{cc}} + 0.15 \cdot S_{\text{sec}}$), Cyclomatic Complexity breakdown, and Bandit security deductions.
7. Open **AI Explanation** and toggle **Beginner / Intermediate / Advanced** tiers for line annotations and complexity analysis.
8. Open **Debugging & Patching** to synthesize an `ast.parse`-validated root-cause fix and inspect the **Side-by-Side Diff** (note: CodeSense never mutates editor code without manual user approval).
9. Open **Automated Testing**:
   - Optionally supply explicit **User Constraints**, then click **Generate Tests**.
   - Review the **AST Test Validation & Tautology Filter** status and all five partitions (`NORMAL`, `BOUNDARY`, `INVALID`, `EMPTY_NULL`, `LARGE_INPUT`).
   - Review any expectations flagged `INFERRED / UNVERIFIED` and confirm ambiguities explicitly (`USER_CONFIRMED`).
   - Click **Run Tests in Sandbox** to execute JUnit-tracked Pytest tests inside Docker.
   - Click **Verify Patch Against Suite** to run pre-patch vs. post-patch tests, inspect `FIXED` / `REGRESSION` transitions and engineering limitations, and optionally click **Apply Correction to Monaco Editor**.
10. Switch to **History** to inspect persisted PostgreSQL submissions/scores and restore past snapshots, and open the **AI Assistant** drawer for streaming SSE Q&A grounded in your active workspace.

---

## 8. Security & Quality Formulas

### Deterministic Code Quality Formula (`v1.0.0`)
$$Q = \text{clamp}\big(0.40\,S_{\text{pylint}} + 0.30\,S_{\text{mi}} + 0.15\,S_{\text{cc}} + 0.15\,S_{\text{sec}},\; 0,\; 100\big)$$
If an individual analyzer fails or times out, `QualityScore` switches cleanly to `DEGRADED_PARTIAL` and renormalizes weights proportionally across available components; files with `SyntaxError` yield `UNAVAILABLE_SYNTAX_ERROR` (`score_available: false`).

### Docker Sandbox Controls
Every `codesense-runner:latest` container executes with `--network none`, `--read-only`, `--user 1000:1000`, `--cap-drop ALL`, `--security-opt no-new-privileges:true`, `--memory 256m`, `--cpus 0.5`, `--pids-limit 32`, `--tmpfs /tmp:rw,noexec,nosuid,nodev,size=32m`, `64 KB` output truncation caps, `5.0s` soft / `5.5s` hard timeouts, zero host bind mounts, and **no Docker socket** inside execution containers.
*(The backend mounts `/var/run/docker.sock` as a documented local control boundary strictly to orchestrate ephemeral containers.)*

---

## 9. Known Limitations

- **CPU Fallback under WSL2 Docker:** On Windows hosts using Docker Desktop WSL2, `codesense_ollama` may fall back to CPU (`~12–15 tok/s` on `qwen2.5-coder:3b`), causing complex JSON test-generation calls to take `50–100s` (or occasionally hit the `120s` timeout).
- **Partial-Context Slicing:** Code exceeding the `3,000`-token profile triggers AST structural slicing (`PARTIAL_SLICED`) with explicit omission warnings.
- **Verification Bounds:** Automated patch verification demonstrates pass/fail transitions strictly on the defined test suite and cannot prove complete mathematical correctness or absence of untested regressions.
- **Single-User Localhost Design (Option A):** Intended exclusively for local developer usage (`127.0.0.1`), not internet-exposed multi-tenant hosting.

---

## 10. Troubleshooting

- **Ollama shows `UNAVAILABLE` in Header:** Verify `docker ps` shows `codesense_ollama` running and `qwen2.5-coder:3b` is pulled (`docker exec codesense_ollama ollama list`). Static analysis, scoring, and Docker execution continue operating normally even while Ollama is offline.
- **Test execution returns HTTP 422:** The AST validator rejected the generated test suite (e.g., syntax error, tautology `assert True`, or restricted import `os`/`socket`). Regenerate tests rather than bypassing validation.
- **Port `5432`, `8000`, `5173`, or `11434` already in use:** Stop standalone host services (`docker stop ...` or local Uvicorn/Vite processes) before running `docker compose up -d --build`.

---

## 11. Repository Folder Structure

```text
codesense/
├── backend/
│   ├── alembic/                  # Migrations 0001_initial & 0002_phase9_metadata
│   ├── app/
│   │   ├── api/v1/endpoints/     # REST & SSE handlers (health, submissions, execution, analysis, ai, testing, chat)
│   │   ├── core/                 # Settings, logging, RFC 9457 exceptions
│   │   ├── middleware/           # Correlation ID, 64KB limit, Host/Origin/CSRF checks
│   │   ├── models/               # SQLAlchemy 2.0 ORM models (12 tables)
│   │   ├── repositories/         # Async PostgreSQL repositories
│   │   └── services/             # docker_runner, analyzers, scoring_engine, ai, testing
│   ├── tests/                    # Pytest unit, integration, live Ollama & security suites
│   ├── Dockerfile & entrypoint.sh
│   └── requirements.txt
├── docker/runner/Dockerfile      # Hardened Python 3.10 + Pytest + tini sandbox image
├── docs/
│   ├── evaluation/               # Empirical 20-program benchmark & perf outputs
│   └── progress/                 # Phase 01–10 trackers
├── frontend/                     # React 18 + TypeScript + Vite + Monaco UI & nginx Dockerfile
├── scripts/                      # run_benchmark.py, run_performance_eval.py, dev scripts
├── tests/benchmark/              # 20 reproducible Python benchmark programs + manifest.json
├── .env.example
├── docker-compose.yml            # One-command full local stack orchestration
├── PROJECT_PROGRESS.md
└── README.md
```
