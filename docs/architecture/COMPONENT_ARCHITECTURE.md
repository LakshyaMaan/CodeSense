# COMPONENT ARCHITECTURE SPECIFICATION: CODESENSE

**Document ID:** ARCH-002  
**Project:** CodeSense — A Generative AI-Based Intelligent Code Review, Debugging and Explanation Assistant  
**Author:** Senior Software Architect, Database Architect & Backend Systems Designer  
**Status:** Approved Architectural Baseline  
**Phase:** Phase 02 — System Architecture and Database Design  
**Date:** 2026-11-25  

---

## 1. Subsystem Decomposition Overview

CodeSense is structured into six modular, loosely coupled subsystems that interact via typed Python protocols, Pydantic DTOs, and asynchronous message streams:

```mermaid
flowchart TD
    subgraph Frontend_Subsystem["1. Frontend Presentation Subsystem"]
        F1[Monaco Workspace Controller]
        F2[Diff & Patch Viewer]
        F3[Quality & Metrics Visualizer]
        F4[Conversational Assistant Panel]
        F5[Submission & Audit Explorer]
        F6[SSE Stream Client]
    end

    subgraph Core_Gateway_Subsystem["2. Backend Core & Gateway Subsystem"]
        G1[FastAPI Application Factory]
        G2[Middleware Pipeline]
        G3[Payload Validation Guard]
        G4[Dependency Injection Container]
        G5[Error Mapping & Exception Handler]
    end

    subgraph Static_Analysis_Subsystem["3. Static Code Analysis Subsystem"]
        S1[AST Structural Parser]
        S2[Pylint Diagnostic Runner]
        S3[Radon Complexity Engine]
        S4[Bandit Security Scanner]
        S5[Deterministic Quality Scoring Engine]
    end

    subgraph Execution_Sandbox_Subsystem["4. Docker Execution & Sandboxing Subsystem"]
        E1[Execution Supervisor]
        E2[Docker Container Lifecycle Manager]
        E3[Process Timer & Signal Dispatcher]
        E4[Stream Reader & Buffer Limiter]
        E5[OOM & Exit State Inspector]
    end

    subgraph AI_Orchestration_Subsystem["5. AI Orchestration Subsystem"]
        A1[Ollama HTTP Client Wrapper]
        A2[Prompt Template Registry]
        A3[Context Assembly Engine]
        A4[Pydantic Response Validator]
        A5[SSE Token Streaming Dispatcher]
    end

    subgraph Persistence_Subsystem["6. Data Persistence Subsystem"]
        P1[SQLAlchemy Async Engine]
        P2[Unit of Work & Session Manager]
        P3[Repository Layer]
        P4[Alembic Migration Controller]
    end

    Frontend_Subsystem -->|"HTTP / SSE"| Core_Gateway_Subsystem
    Core_Gateway_Subsystem --> Static_Analysis_Subsystem
    Core_Gateway_Subsystem --> Execution_Sandbox_Subsystem
    Core_Gateway_Subsystem --> AI_Orchestration_Subsystem
    Core_Gateway_Subsystem --> Persistence_Subsystem
    Static_Analysis_Subsystem --> Persistence_Subsystem
    Execution_Sandbox_Subsystem --> Persistence_Subsystem
    AI_Orchestration_Subsystem --> Persistence_Subsystem
```

---

## 2. Detailed Subsystem Specifications

### 2.1 Subsystem 1: Frontend Presentation Subsystem (Client)

- **Technology Stack:** React 18 (Functional Components, Hooks), TypeScript 5, Vite, Monaco Editor, Tailwind CSS, Lucide React (outline icons).
- **Primary Modules:**
  1. `MonacoWorkspaceController`: Manages the active code buffer, syntax tokens, line/column cursor state, and inline diagnostic markers (lint errors, security flags). Handles up to 10,000 lines without UI freezing.
  2. `DiffPatchViewer`: Renders original user code side-by-side with proposed AI-generated patches using Monaco's native DiffEditor, color-coding insertions and deletions.
  3. `QualityVisualizer`: Renders the deterministic Code Quality Score (0–100 circular gauge) along with individual progress bars for Pylint rating, Maintainability Index, Cyclomatic Complexity penalty deductions, and Bandit security deductions. Highlights `DEGRADED (Partial)` warning banners when analyzers fail.
  4. `ConversationalAssistantPanel`: Collapsible drawer providing chat interaction with the CodeSense Assistant. Renders markdown responses with code snippet blocks, copy buttons, and citations.
  5. `SSEStreamClient`: Manages persistent `fetch` stream connections, decoding `text/event-stream` chunks, handling reconnection logic, and dispatching tokens to React state.
  6. `SubmissionAuditExplorer`: Paginated timeline showing past runs, timestamps, quality scores, and diff previews.

---

### 2.2 Subsystem 2: Backend Core & Gateway Subsystem

- **Technology Stack:** FastAPI, Starlette, Pydantic v2, Python 3.10+ `asyncio`.
- **Primary Modules:**
  1. `FastAPI Application Factory`: Configures the ASGI application instance, registers route blueprints (`/api/v1/submissions`, `/api/v1/execute`, `/api/v1/review`, `/api/v1/debug`, `/api/v1/explain`, `/api/v1/quality`, `/api/v1/tests`, `/api/v1/assistant`, `/api/v1/history`), and initializes lifespan handlers for database connection pools and HTTP clients.
  2. `Middleware Pipeline`:
     - `CORSMiddleware`: Restricts origins to trusted frontend domains (`http://localhost:5173`, `http://127.0.0.1:5173`).
     - `RequestIDMiddleware`: Generates and propagates a unique UUID `X-Request-ID` for every HTTP request and SSE stream.
     - `RateLimitingMiddleware`: Token-bucket limiter protecting container execution and LLM inference endpoints from resource exhaustion.
     - `PayloadSizeGuard`: Rejects submissions exceeding 64 KB or 1,000 lines of code with HTTP 413.
  3. `Dependency Injection Container`: Injects database sessions (`AsyncSession`), execution supervisors, static analysis engines, and Ollama clients into route handlers via FastAPI `Depends`.
  4. `Global Exception Handler`: Catches domain exceptions (`CodeExecutionTimeoutError`, `DockerResourceError`, `OllamaUnavailableError`, `ScoringDegradedError`) and formats them into standardized RFC 9457 JSON error responses (Problem Details for HTTP APIs).

---

### 2.3 Subsystem 3: Static Code Analysis Subsystem

- **Technology Stack:** Standard library `ast`, `pylint.lint.Run`, `radon.complexity`, `radon.metrics`, `bandit.core`.
- **Primary Modules:**
  1. `ASTStructuralParser`:
     - Parses code into an Abstract Syntax Tree using `ast.parse`.
     - Detects structural boundaries: functions, classes, decorators, imports.
     - Validates that code compiles syntactically prior to execution or quality scoring.
     - Validates AI-generated patch suggestions before presenting them to the user.
  2. `PylintDiagnosticRunner`:
     - Executes Pylint programmatically using a dedicated `pylintrc` configuration optimized for beginner and intermediate Python developers.
     - Extracts the **Pylint Global Evaluation Rating (/10)**.
     - Maps diagnostic messages (Convention, Refactor, Warning, Error) to exact line/column coordinates.
  3. `RadonComplexityEngine`:
     - Calculates Cyclomatic Complexity ($CC$) per function/method and assigns letter ranks ($A$ through $F$).
     - Calculates Maintainability Index ($MI \in [0, 100]$) using Halstead volume, cyclomatic complexity, and line counts.
     - Computes raw metrics: Lines of Code (LOC), Source Lines of Code (SLOC), comments, and blank lines.
  4. `BanditSecurityScanner`:
     - Runs Bandit rulesets across the AST.
     - Detects dangerous functions (`eval`, `exec`, `pickle.loads`, `subprocess.Popen(..., shell=True)`), insecure temporary files, and hardcoded secrets.
     - Assigns Severity (Low, Medium, High) and Confidence (Low, Medium, High).
  5. `DeterministicQualityScoringEngine`:
     - Applies the formalized mathematical scoring formula.
     - Computes clamped component scores: $S_{\text{pylint}}, S_{\text{mi}}, S_{\text{cc}}, S_{\text{sec}} \in [0, 100]$.
     - Calculates composite score: $Q = 0.40 S_{\text{pylint}} + 0.30 S_{\text{mi}} + 0.15 S_{\text{cc}} + 0.15 S_{\text{sec}}$.
     - Evaluates analyzer health: handles missing metrics by triggering `DEGRADED (Partial)` status with proportional weight renormalization.

---

### 2.4 Subsystem 4: Docker Execution & Sandboxing Subsystem

- **Technology Stack:** Docker Engine API, `docker-py` Python SDK / `aiodocker`, Linux cgroups v2, unprivileged user namespaces.
- **Primary Modules:**
  1. `ExecutionSupervisor`:
     - Manages the lifecycle of container execution requests.
     - Enforces concurrency limits (maximum concurrent containers per host).
     - Instantiates ephemeral containers from the pre-built `codesense-runner:latest` base image.
  2. `ContainerLifecycleManager`:
     - Applies security flags: `--network none` (loopback only, no external connectivity), `--read-only`, `--cap-drop ALL`, non-root UID `1000:1000`, `--pids-limit 32`, 256MB RAM, 0.5 CPU, `--ipc none`, tmpfs 32MB at `/tmp` (`noexec,nosuid,nodev`).
     - Injects Python script into `/tmp/script.py` via Docker stream API (avoiding host volume binds).
     - Automatically cleans up containers using `--rm` and guaranteed supervisor exit hooks.
  3. `ProcessTimerAndSignalDispatcher`:
     - Manages the two-stage execution deadline:
       - **5.0s Soft Timeout:** Sends `SIGTERM` to allow graceful script cleanup.
       - **500ms Termination Grace Period.**
       - **5.5s Hard Deadline:** Sends `SIGKILL` to force termination.
  4. `StreamReaderAndBufferLimiter`:
     - Reads `stdout` and `stderr` streams as chunks.
     - Enforces a strict 64 KB cap per stream, discarding excess output with a truncation notice.
  5. `OOMAndExitStateInspector`:
     - Inspects Docker container state upon exit (`State.OOMKilled`).
     - Differentiates Out-Of-Memory kills (`State.OOMKilled == true`) from application timeouts (supervisor timer expired), unexpected external kills (`UNKNOWN_TERMINATION`), and standard runtime exceptions.

---

### 2.5 Subsystem 5: AI Orchestration Subsystem

- **Technology Stack:** Ollama HTTP REST API, `httpx` AsyncClient, Pydantic v2 schemas, `Qwen2.5-Coder` (7B/14B).
- **Primary Modules:**
  1. `OllamaClientWrapper`:
     - Asynchronous HTTP client communicating with Ollama daemon (`POST /api/generate`, `POST /api/chat`).
     - Implements connection pooling, timeout policies (30s max response timeout), and exponential backoff retry for transient connection failures.
  2. `PromptTemplateRegistry`:
     - Central repository of typed prompt templates for each AI capability (Review Summary, Debugging Diagnosis, Multi-Tier Explanation, Quality Optimization, Test Suite Generation, Conversational Assistant).
     - Enforces system prompt immutability and XML boundary isolation for untrusted user inputs.
  3. `ContextAssemblyEngine`:
     - Gathers relevant workspace artifacts: active code, line selection, execution output, AST/Pylint/Radon/Bandit findings, quality score, test results.
     - Applies AST-guided structural slicing and skeletonization when submissions exceed active code budget, preserving signatures and docstrings while inserting explicit omission markers.
     - Enforces model-specific context budgets (3k/6k/12k tokens) and sets explicit partial-context provenance notices, never implying whole-program review when given partial context.
     - Strips redundant or excessively verbose diagnostic lines.
  4. `PydanticResponseValidator`:
     - Validates JSON output from Ollama against strict Pydantic schemas.
     - In the event of schema failure or malformed JSON, triggers an automated single-retry prompt containing the specific validation error.
  5. `SSETokenStreamingDispatcher`:
     - Streams token deltas from Ollama directly into FastAPI's `StreamingResponse` using Server-Sent Events format (`event: token\ndata: {"chunk": "..."}\n\n`).

---

### 2.6 Subsystem 6: Data Persistence Subsystem

- **Technology Stack:** PostgreSQL 15+, SQLAlchemy 2.0 (Async), `asyncpg` driver, Alembic migration framework.
- **Primary Modules:**
  1. `SQLAlchemyAsyncEngine`:
     - Manages connection pooling (`pool_size=10`, `max_overflow=20`), connection pinging, and transactional isolation.
  2. `UnitOfWorkAndSessionManager`:
     - Async context manager ensuring all database writes within an operation (e.g., submission + execution run + quality score) commit atomically or roll back cleanly.
  3. `RepositoryLayer`:
     - Dedicated repository classes: `SubmissionRepository`, `AnalysisRepository`, `QualityScoreRepository`, `ExecutionRepository`, `TestRepository`, `PatchRepository`, `ConversationRepository`.
     - Implements optimized queries with explicit joins, eager loading where required, and soft-delete filters.
  4. `AlembicMigrationController`:
     - Tracks database schema versions, generating reversible linear migration scripts.

---

## 3. Inter-Subsystem Data Transfer Objects (DTOs)

```mermaid
classDiagram
    class CodeSubmissionDTO {
        +UUID id
        +str code
        +int line_count
        +int byte_size
        +str language_version
        +datetime created_at
    }

    class ExecutionResultDTO {
        +UUID execution_id
        +str status
        +int exit_code
        +str stdout
        +str stderr
        +float duration_ms
        +bool oom_killed
        +bool timed_out
    }

    class StaticAnalysisResultDTO {
        +UUID analysis_id
        +List~AnalyzerFindingDTO~ findings
        +RadonMetricsDTO radon_metrics
        +float pylint_rating
        +QualityScoreDTO quality_score
    }

    class QualityScoreDTO {
        +UUID score_id
        +float composite_score
        +float pylint_component
        +float mi_component
        +float cc_component
        +float sec_component
        +str status
        +List~str~ missing_analyzers
    }

    class PatchProposalDTO {
        +UUID patch_id
        +str root_cause
        +str explanation
        +str original_code
        +str patched_code
        +str unified_diff
        +str status
    }

    CodeSubmissionDTO --> ExecutionResultDTO : triggers
    CodeSubmissionDTO --> StaticAnalysisResultDTO : triggers
    StaticAnalysisResultDTO --> QualityScoreDTO : calculates
    ExecutionResultDTO --> PatchProposalDTO : diagnoses
```

---

## 4. Verification and Subsystem Decoupling Review

Each subsystem communicates strictly via defined interfaces and DTOs:
1. The **Frontend** has zero awareness of database schemas or Docker mechanics; it interacts strictly with versioned `/api/v1/` REST endpoints and SSE streams.
2. The **Execution Sandbox** has zero awareness of the web framework or database; it accepts a Python string and limits, executing in an isolated container and returning a structured `ExecutionResultDTO`.
3. The **Static Analysis Engine** has zero awareness of the LLM; it executes deterministic tools and calculates the mathematical quality score independently.
4. The **AI Orchestrator** never calculates quality scores; it consumes deterministic findings as grounded inputs and produces structured, validated guidance.

This clean separation ensures high maintainability, unit-testability, and architectural compliance across the entire CodeSense system.