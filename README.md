# CodeSense

> **A Generative AI-Based Intelligent Code Review, Debugging and Explanation Assistant**

CodeSense is a high-performance, developer-first programming assistant dedicated to Python code intelligence. It combines deterministic static analysis (AST, Pylint, Radon, Bandit), isolated containerized code execution (Docker/CPython), and local LLM reasoning (Ollama + Qwen2.5-Coder) to deliver verifiable, hallucination-free code reviews, automated debugging suggestions, test case generation, and conceptual explanations.

---

## Architecture Overview

- **Frontend:** React 18, TypeScript, Vite, Monaco Editor, Tailwind CSS
- **Backend:** Python 3.10+, FastAPI, Uvicorn, Pydantic v2
- **Database:** PostgreSQL 15+, SQLAlchemy (Async), Alembic
- **Execution Sandbox:** Docker (`codesense-runner:latest`), CPython slim runtime, non-root UID 1000, `--network none` (loopback retained), 5.0s soft / 5.5s hard timeouts
- **Static Analysis:** Deterministic Python AST analysis, Radon (Cyclomatic Complexity), Bandit (Security vulnerability scanning), Pylint
- **Generative AI:** Ollama running `qwen2.5-coder:7b` with dynamic token budgeting and AST slicing

---

## Directory Structure

```text
codesense/
├── frontend/             # React + TypeScript + Monaco Editor UI
├── backend/              # FastAPI application, core engines, API routes
│   ├── app/
│   │   ├── api/          # Route handlers (v1)
│   │   ├── core/         # Settings, database, security
│   │   ├── models/       # SQLAlchemy models
│   │   ├── schemas/      # Pydantic schemas
│   │   └── services/     # Execution, static analysis, AI orchestration
│   ├── tests/            # Pytest test suite
│   └── alembic/          # Database migration scripts
├── docker/
│   ├── runner/           # Dockerfile for isolated Python runner
│   └── postgres/         # DB initialization scripts
├── docs/                 # Planning, Architecture, and Progress tracking
├── scripts/              # Developer utility and startup scripts
├── docker-compose.yml    # Local services (PostgreSQL)
└── README.md
```

---

## Quickstart & Local Setup

### 1. Prerequisites
- **Git** 2.40+
- **Python** 3.10+ (Recommended: Python 3.12)
- **Node.js** 18+ & **npm**
- **Docker Desktop** (for containerized execution & PostgreSQL)
- **Ollama** with `qwen2.5-coder:7b`

### 2. Environment Setup
Copy the example environment configuration:
```bash
cp .env.example .env
```

### 3. Backend Setup
```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

pip install -r requirements.txt
pytest
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### 4. Database Setup
```bash
docker compose up -d db
```

### 5. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```

---

## Documentation
Comprehensive technical documentation is maintained under the [`docs/`](file:///C:/Users/Maan/.gemini/antigravity/scratch/codesense/docs/) directory:
- [Planning Documents](file:///C:/Users/Maan/.gemini/antigravity/scratch/codesense/docs/planning/)
- [Architecture Specifications](file:///C:/Users/Maan/.gemini/antigravity/scratch/codesense/docs/architecture/)
- [Phase Trackers](file:///C:/Users/Maan/.gemini/antigravity/scratch/codesense/docs/progress/)
- [Master Project Progress Tracker](file:///C:/Users/Maan/.gemini/antigravity/scratch/codesense/PROJECT_PROGRESS.md)
