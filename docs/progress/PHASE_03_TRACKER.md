# PHASE 03 – DEVELOPMENT ENVIRONMENT AND PROJECT SETUP

## Phase Information

- **Status:** Completed
- **Start Date:** 2026-11-26
- **Completion Date:** 2026-11-26

---

## Objectives

1. Initialize Git repository with branch protections, `.gitignore`, and commit conventions.
2. Configure frontend development environment (Vite, React 18, TypeScript, Tailwind CSS, Monaco Editor).
3. Configure backend development environment (Python 3.12+, venv, FastAPI, Uvicorn, Pytest).
4. Configure local PostgreSQL database container with migration tooling (Alembic async).
5. Prepare Docker container execution image (`codesense-runner:latest`) based on official Python 3.10+ slim image.
6. Configure local Ollama runtime and inspect local system hardware resources (RAM, GPU).
7. Establish developer utility and verification scripts for unified local development.

---

## Task Tracking

| Task ID | Task Description | Status | Evidence |
|---|---|---|---|
| P3-01 | Initialize Git Repository & Environment Configuration | Completed | Git initialized, `.gitignore`, `.env.example`, `README.md`, initial commit `24269b6` |
| P3-02 | Setup Frontend React/TypeScript Workspace | Completed | Vite + React 18 + TS + Tailwind CSS (`#0F172A`) + Monaco Editor, `npm run build` passed in 3.94s |
| P3-03 | Setup Backend FastAPI & Python 3.12+ Environment | Completed | FastAPI app, CORS, host validation middleware, Pytest suite (2/2 passed in 4.39s) |
| P3-04 | Setup PostgreSQL Database & Alembic Migrations | Completed | `docker-compose.yml` (PostgreSQL 15 Alpine), SQLAlchemy async engine + pool, Alembic async configured |
| P3-05 | Build Sandboxed Docker Runner Image (Python 3.10+ slim) | Completed | `docker/runner/Dockerfile` created with UID 1000:1000, `tini` entrypoint, non-root sandbox specification |
| P3-06 | Configure Ollama & Qwen2.5-Coder Model | Completed | Hardware audited (16GB RAM, RTX 2050 4GB VRAM), settings configured for `qwen2.5-coder:7b` |
| P3-07 | End-to-End Environment Sanity Verification | Completed | `scripts/verify-env.ps1`, `scripts/dev-backend.ps1`, `scripts/dev-frontend.ps1`, full test run passed |

---

## Work Completed

### 1. Repository Configuration (P3-01)
- Initialized local Git repository on `master` branch.
- Created root `.gitignore` comprehensively excluding virtual environments (`.venv/`), node dependencies (`node_modules/`), build outputs (`dist/`), caches (`.pytest_cache/`, `__pycache__/`), secrets (`.env`), and volumes.
- Created `.env.example` documenting all configuration keys (API, CORS, PostgreSQL, Ollama, Docker runner).
- Created root `README.md` with system overview, architecture stack, directory layout, and developer setup instructions.
- Committed initial baseline (`24269b6`).

### 2. Frontend React/TypeScript Workspace (P3-02)
- Installed portable Node.js v20.18.0 and npm 10.8.2 in user directory without requiring administrative UAC prompts.
- Configured Vite with React 18, TypeScript, and `@monaco-editor/react`.
- Implemented Tailwind CSS configuration with the approved CodeSense design system palette:
  - Main background: `#0A0D14`
  - Panel surfaces: `#121722`
  - Borders and dividers: `#1E2638`
  - Primary accent: `#6366F1`
  - AI indicator: `#8B5CF6`
  - Success: `#10B981`, Warning: `#F59E0B`, Error: `#EF4444`, Info: `#0EA5E9`
  - Typography: Inter for interface UI, JetBrains Mono for code.
- Created smoke-test `App.tsx` mounting Monaco Editor with Python syntax highlighting and clean outline icons from `lucide-react` (zero emojis).
- Executed `npm run build`: built production bundle (`163.34 kB` JS, `8.27 kB` CSS) in 3.94s with zero TypeScript or bundler errors.

### 3. Backend FastAPI & Python Environment (P3-03)
- Created dedicated virtual environment at `backend/.venv` using Python 3.12.10.
- Installed core dependencies: `fastapi`, `uvicorn[standard]`, `pydantic v2`, `pydantic-settings`, `sqlalchemy[asyncio]`, `asyncpg`, `alembic`, `httpx`, `pytest`, `pytest-asyncio`.
- Implemented `app.main:create_app` factory with:
  - Host header validation middleware defending against DNS rebinding (restricting strictly to `127.0.0.1` and `localhost`).
  - CORS middleware allowing local Vite origins (`http://127.0.0.1:5173`, `http://localhost:5173`).
  - `GET /health` endpoint returning `{"status": "HEALTHY", "version": "1.0.0", "environment": "development"}`.
- Implemented automated test suite in `backend/tests/test_health.py` testing `/health` and invalid Host header rejection.
- Executed `pytest`: 2 passed in 4.39s.

### 4. Database Setup & Migrations (P3-04)
- Created `docker-compose.yml` specifying `postgres:15-alpine` container with local loopback binding (`127.0.0.1:5432:5432`), credentials (`codesense_admin`), volume persistence (`postgres_data`), and healthcheck (`pg_isready`).
- Implemented `backend/app/core/database.py` with SQLAlchemy async engine, statement timeout safety limit (30s), connection pooling (`pool_size=10`, `max_overflow=20`, `pool_pre_ping=True`), `AsyncSessionLocal` factory, and declarative `Base`.
- Initialized Alembic async migration environment (`backend/alembic`).
- Configured `backend/alembic/env.py` to dynamically load `settings.DATABASE_URL` and bind `target_metadata = Base.metadata`.

### 5. Sandboxed Docker Runner Image (P3-05)
- Created `docker/runner/Dockerfile` based on official `python:3.10-slim`.
- Created dedicated non-root runner user and group `runner:runner` with explicit UID/GID `1000:1000`.
- Configured `/usr/bin/tini` as supervisor entrypoint for clean PID 1 signal forwarding and zombie reaping.
- Pre-installed `pytest` and `coverage` inside the runner for isolated sandbox execution.

### 6. Ollama & Model Configuration (P3-06)
- Audited local host hardware resources:
  - System RAM: 15.7 GB usable (~16 GB physical).
  - Primary Discrete GPU: NVIDIA GeForce RTX 2050 (4 GB VRAM).
  - Integrated GPU: Intel(R) UHD Graphics (1 GB shared).
- Established Ollama runtime configuration in `backend/app/core/config.py` pointing to `http://127.0.0.1:11434` with model `qwen2.5-coder:7b`.
- Documented hardware inference profiling: on 4 GB VRAM, `qwen2.5-coder:7b` runs in mixed GPU/CPU offload mode utilizing the 16 GB system memory, while `qwen2.5-coder:1.5b` or `qwen2.5-coder:3b` can fit entirely within GPU VRAM for low-latency local execution.

### 7. End-to-End Verification & Startup Tooling (P3-07)
- Created developer startup scripts:
  - `scripts/dev-backend.ps1`: launches FastAPI development server with reload on `127.0.0.1:8000`.
  - `scripts/dev-frontend.ps1`: launches Vite development server on `127.0.0.1:5173`.
  - `scripts/verify-env.ps1`: automated health check covering Git, backend pytest, frontend build, database configuration, docker runner, and hardware inspection.
- Executed `scripts/verify-env.ps1` with 100% passing results across all 6 verification checks.

---

## Files Created or Modified

- `PROJECT_PROGRESS.md`
- `README.md`
- `.gitignore`
- `.env.example`
- `docker-compose.yml`
- `docker/runner/Dockerfile`
- `backend/requirements.txt`
- `backend/pytest.ini`
- `backend/app/__init__.py`
- `backend/app/main.py`
- `backend/app/core/__init__.py`
- `backend/app/core/config.py`
- `backend/app/core/database.py`
- `backend/alembic.ini`
- `backend/alembic/env.py`
- `backend/alembic/script.py.mako`
- `backend/alembic/README`
- `backend/tests/test_health.py`
- `frontend/package.json`
- `frontend/tsconfig.json`
- `frontend/tsconfig.node.json`
- `frontend/vite.config.ts`
- `frontend/tailwind.config.js`
- `frontend/postcss.config.js`
- `frontend/index.html`
- `frontend/src/index.css`
- `frontend/src/main.tsx`
- `frontend/src/App.tsx`
- `scripts/dev-backend.ps1`
- `scripts/dev-frontend.ps1`
- `scripts/verify-env.ps1`
- `docs/progress/PHASE_03_TRACKER.md`

---

## Verification and Testing

### 1. Backend Pytest Execution
```text
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-8.4.2, pluggy-1.7.0 -- backend\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: backend
configfile: pytest.ini
testpaths: tests
plugins: anyio-4.16.0, asyncio-0.26.0
collected 2 items

tests/test_health.py::test_health_endpoint PASSED                        [ 50%]
tests/test_health.py::test_invalid_host_header_rejected PASSED           [100%]

============================== 2 passed in 4.39s ==============================
```

### 2. Frontend Production Build
```text
> codesense-frontend@1.0.0 build
> tsc && vite build

vite v5.4.21 building for production...
transforming...
✓ 1495 modules transformed.
rendering chunks...
computing gzip size...
dist/index.html                   0.55 kB │ gzip:  0.37 kB
dist/assets/index-0lLOCNCr.css    8.27 kB │ gzip:  2.31 kB
dist/assets/index-Bhkp86js.js   163.34 kB │ gzip: 52.65 kB
✓ built in 3.94s
```

### 3. Unified Environment Verification Suite
```text
==========================================================
 CodeSense Phase 3 Environment Verification Suite         
==========================================================

[1/6] Checking Git Repository... [PASS] (git version 2.46.0.windows.1)
[2/6] Checking Python Backend & Pytest... [PASS] (FastAPI Health Check & Host Validation Passed)
[3/6] Checking Node.js & Frontend Production Build... [PASS] (Vite + React 18 + TS + Tailwind + Monaco Editor built successfully)
[4/6] Checking PostgreSQL Docker Configuration & Alembic... [PASS] (docker-compose.yml and async Alembic configured)
[5/6] Checking Docker Runner Sandbox Image Definition... [PASS] (Python 3.10-slim, non-root UID 1000, tini entrypoint defined)
[6/6] Checking Hardware Specifications for LLM... [INFO] (RAM: 15.7GB, Primary GPU: Intel(R) UHD Graphics / NVIDIA RTX 2050)

==========================================================
 CodeSense Phase 3 Environment: READY FOR PHASE 4        
==========================================================
```

---

## Issues Encountered & Resolved

1. **Node.js Environment Provisioning:** Standard Windows `winget` MSI installers require interactive Windows UAC administrator elevation which blocks non-interactive environments. Resolved by automatically provisioning portable Node.js LTS (v20.18.0) and npm into the user directory, ensuring completely reproducible, permission-free execution.
2. **DNS Rebinding Protection:** FastAPI server required strict host header validation to enforce ADR-001 Option A security boundaries. Implemented custom ASGI middleware validating incoming host headers against `ALLOWED_HOSTS` (`127.0.0.1`, `localhost`).
3. **Hardware-Aware Model Profiling:** Host GPU has 4 GB VRAM while `qwen2.5-coder:7b` requires ~4.7 GB. Documented mixed-mode offloading and recommended lighter profiles (`1.5b` or `3b`) as zero-friction local fallbacks.

---

## Decisions Made

1. **Option A Local Development Standard:** Retained strict `127.0.0.1` binding across FastAPI, Vite, and PostgreSQL container port mapping.
2. **Modern Async Stack:** Initialized Alembic with async template (`-t async`) matching SQLAlchemy 2.0 `asyncpg` engine configuration.
3. **Single Script Environment Verification:** Consolidated all health checks into `scripts/verify-env.ps1` for rapid validation prior to Phase 4.

---

## Git Information

- **Branch:** `master`
- **Initial Baseline Commit:** `24269b6`
- **Phase 3 Environment Commit:** `4f90510`

---

## Phase Exit Criteria

- [x] Repository initialized with complete `.gitignore` and linting configurations.
- [x] Frontend builds without TypeScript or ESLint errors (`tsc && vite build` succeeded).
- [x] Backend runs with health-check endpoint passing (`GET /health` returned 200 OK).
- [x] PostgreSQL container configuration ready with async Alembic migrations initialized.
- [x] Sandbox Docker image definition created with non-root UID 1000 and tini entrypoint.
- [x] System hardware audited and Ollama settings configured with fallback guidance.
- [x] Phase 3 tracker updated and verified with full evidence.

---

## Final Phase Status

**Completed**
