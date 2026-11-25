# NON-FUNCTIONAL REQUIREMENTS SPECIFICATION: CODESENSE

## 1. Document Overview

This document defines the non-functional requirements (NFRs) for the **CodeSense** platform across six fundamental dimensions: **Security**, **Reliability**, **Performance**, **Usability**, **Maintainability**, and **Scalability**. In compliance with Phase 1 planning principles, measurable targets are established for architectural guidance and subsequent empirical evaluation, without asserting premature numerical guarantees before implementation.

---

## 2. Security Requirements

```mermaid
flowchart TD
    subgraph Browser Client
        UI["React Monaco UI (No Secrets)"]
    end
    subgraph FastAPI Host Backend
        API["FastAPI Backend (Input Validation & Rate Limiting)"]
        DB[("PostgreSQL (Encrypted Credentials)")]
    end
    subgraph Sandboxed Docker Runtime
        C1["Isolated Container (--network none)"]
        C2["Dropped Linux Capabilities (--cap-drop ALL)"]
        C3["Non-Root Execution (uid 1000)"]
        C4["Resource Limits (256MB RAM, 0.5 CPU, 5s Timeout)"]
        C5["Read-Only Root Filesystem"]
    end

    UI -->|HTTPS / WSS| API
    API -->|Protected Pool| DB
    API -->|Docker Engine API| Sandboxed Docker Runtime
```

### SEC-01: Sandboxed Execution Isolation & Defense-in-Depth
- User-submitted Python code and generated test suites must execute strictly within an isolated Docker container environment.
- The execution container must operate under multi-layered defense-in-depth controls:
  - Network access completely disabled (`--network none`).
  - Read-only root filesystem (`--read-only`), with an ephemeral tmpfs mount at `/tmp` restricted to 32MB mounted with `noexec,nosuid,nodev`.
  - Non-root user context (unprivileged UID `1000:1000`).
  - All Linux capabilities dropped (`--cap-drop ALL`).
  - Process limits enforced: `--pids-limit 32` to prevent fork bombs and thread starvation.
  - Cgroup resource limits: 256MB RAM cap and 0.5 CPU quota.
  - Output stream buffers: `stdout` and `stderr` streams capped at 64 KB each to prevent host memory saturation.
  - Ephemeral lifecycle: Container runs with `--rm` and automated supervisor cleanup hooks to prevent orphan containers.
  - Disabled inter-process communication (`--ipc none`).
- *Security Boundary Disclosure:* The sandbox architecture provides robust defense-in-depth against unauthorized host access, network exfiltration, and resource exhaustion. However, it does not assert an absolute, mathematically impossible guarantee against unknown zero-day Linux kernel vulnerabilities; its testable guarantee is strict containment within standard unprivileged container boundaries. Under no circumstances shall user code execute directly on the host operating system.

### SEC-02: Secret & Credential Protection
- Backend configuration secrets, database credentials, and host environmental variables must never be mounted, passed, or accessible inside the user execution container.
- API endpoints must sanitize and scrub potential sensitive environment paths from stack traces before returning responses to the browser.
- All database passwords, tokens, and encryption keys must be managed through secure environment variables (`.env`) excluded from version control.

### SEC-03: Input Sanitization, Output Defense & Capacity Boundaries
- The application enforces a clear distinction between frontend editor capacity and backend submission payload limits:
  - **Frontend Editor Capacity:** The Monaco editor client supports viewing and editing scripts up to 10,000 lines without browser freezing.
  - **Backend Submission Payload Limit:** API endpoints for code analysis, review, and execution enforce a strict maximum payload size of 64 KB and/or 1,000 lines of code.
  - Submissions exceeding the backend limit are rejected with HTTP 413 (Payload Too Large) and a user-friendly error message: *"Submission exceeds backend analysis limit (Max: 64 KB / 1,000 lines). Please trim code or analyze individual functions."*
- All source code submissions, chat messages, and API parameters must be validated against strict Pydantic schemas.
- LLM outputs must be parsed, stripped of malicious control characters, and sanitized against Cross-Site Scripting (XSS) before rendering in the Monaco editor or markdown display.

### SEC-04: Resource Depletion & Denial of Service Protection
- Hard limits must be placed on concurrent container executions (worker pool size) to prevent host resource starvation.
- API endpoints for code execution and AI inference must implement rate-limiting mechanisms per client session to prevent abusive flooding.

---

## 3. Reliability Requirements

### REL-01: Fault Isolation and Graceful Degradation
- The failure, crash, or unavailability of the local LLM inference engine (Ollama) must not crash the FastAPI backend or prevent deterministic tools (Python AST, Pylint, Radon, Bandit, Docker execution) from functioning.
- If the Docker execution service encounters an engine failure, static analysis and AI explanation must remain accessible with clear notifications.

### REL-02: Predictable Error Messaging & Precise Termination Classification
- Unhandled runtime exceptions in backend services must be caught by global exception handlers and returned as standardized JSON error payloads (`{"error": str, "code": str, "detail": str}`).
- The system must never expose raw Python internal tracebacks from FastAPI or PostgreSQL to end users.
- The execution supervisor must accurately classify termination causes using Docker inspection metadata and supervisor timer state, never classifying exit code 137 as an OOM event on its own:
  - *Out-of-Memory:* Triggered when `State.OOMKilled == true`. Returns: *"Execution halted: Process exceeded the 256MB memory limit (OOMKilled). Optimize data structures or check unbounded memory allocations."*
  - *Application Timeout:* Triggered when supervisor timer expires (5.0s soft limit, 5.5s hard kill) and `State.OOMKilled == false`. Returns: *"Execution timed out: Your code exceeded the 5.0s execution limit (terminated at 5.5s hard deadline). Check loop termination conditions."*
  - *Generic Container Failure:* Returns standard diagnostic error with exit code.

### REL-03: Data Consistency and Persistence
- All code submissions and analysis snapshots must be committed using atomic PostgreSQL transactions.
- Historical records must be append-only for audit integrity; deletion requests must follow soft-delete semantics to prevent accidental data loss.

### REL-04: Model Failure & Malformed Response Handling
- If the LLM generates malformed JSON, invalid syntax, or truncated responses, the backend must employ a retry mechanism (maximum 1 automatic retry with corrective prompting).
- If retries fail, the system must gracefully fall back to structured plain text presentation, notifying the user that structured parsing was partially degraded.

---

## 4. Performance Requirements

*Note: In accordance with Phase 1 guidelines, these performance targets represent benchmarks for architectural evaluation and testing during Phase 10.*

### PERF-01: Static Analysis Latency Target
- Deterministic static analysis (Python AST, Pylint, Radon, Bandit) for code scripts under 500 lines of code should complete within an architectural target of **$\le$ 1,500 milliseconds**.

### PERF-02: Code Execution Latency Target
- Container initialization, code injection, execution, and output capture for basic scripts should complete container lifecycle overhead within an architectural target of **$\le$ 800 milliseconds** (excluding user script runtime).

### PERF-03: Responsive UI & Streaming AI Interactions
- The web interface must remain interactive during long-running tasks. Code execution and AI generation must never lock the browser main thread.
- Conversational AI responses and long-form code explanations should utilize Server-Sent Events (SSE) or WebSockets to stream tokens progressively, targeting a time-to-first-token (TTFT) under **2,000 milliseconds** on recommended hardware.
- Visual loading skeletons and progress indicators must be displayed whenever an operation exceeds 300 milliseconds.

### PERF-04: Deterministic Timeout Enforcement & Deadlines
- The execution engine must enforce a **5.0-second soft timeout** (issuing `SIGTERM` to allow clean process exit), followed by a 500ms grace period leading to an absolute **5.5-second hard total deadline** (issuing `SIGKILL`).

---

## 5. Usability Requirements

### USAB-01: Beginner-Accessible Mental Model
- Technical error messages and AI explanations must be structured to accommodate beginners without condescension.
- Core terminology must be consistent: terms like *Syntax Error*, *Runtime Exception*, *Complexity*, and *Test Case* must be clearly defined or contextualized.

### USAB-02: Information Architecture & Visual Clarity
- Workspace layouts must maintain a clean, uncluttered visual hierarchy.
- The user must never be forced to scroll horizontally to read error cards or code explanations.
- Diagnostic findings must be categorized by clear severity levels (High, Medium, Low, Informational) with semantic, restrained color indicators.

### USAB-03: Deterministic vs. AI Provenance Transparency
- Every insight, score, or recommendation displayed in the interface must clearly indicate its provenance:
  - **Deterministic (Verified):** Tools such as Python AST, Pylint, Radon, Bandit, Pytest.
  - **Generative (Model-Assisted):** Recommendations from Qwen2.5-Coder.

### USAB-04: State Feedback & System Visibility
- The application must provide unambiguous visual states for every operation:
  - *Idle State*
  - *Running / Analyzing State* (with active stage indicators)
  - *Success State*
  - *Warning / Error State*
  - *Empty State* (with helpful initial instructions)

---

## 6. Maintainability Requirements

### MAINT-01: Modular, Decoupled Architecture
- The system must maintain strict separation of concerns across three distinct layers:
  1. **Frontend Presentation:** React with TypeScript and Tailwind CSS.
  2. **API & Orchestration:** FastAPI backend handling HTTP routing, session management, and service orchestration.
  3. **Analysis & Tool Engines:** Independent standalone services for Static Analysis, Container Execution, and LLM Inference.
- AI prompt templates must be isolated from API route handlers in dedicated prompt registries to facilitate iteration and testing without modifying backend business logic.

### MAINT-02: Type Safety and API Contracts
- Frontend-backend communication must be governed by shared TypeScript interfaces generated directly from backend Pydantic schemas.
- 100% of backend API endpoints must feature explicit Pydantic request and response models with OpenAPI documentation.

### MAINT-03: Testability & Quality Standards
- Backend business logic, parsers, scoring algorithms, and orchestration workflows must be verified through automated Pytest unit and integration test suites.
- Linter and static typing checks (`mypy`, `ruff`, `eslint`) must pass cleanly across both frontend and backend codebases.

---

## 7. Scalability Requirements

### SCAL-01: Extensible Execution Engine
- The Docker execution harness must be decoupled from the FastAPI application process.
- The architecture must allow transitioning from a local Docker daemon runner to a distributed worker queue (e.g., Celery/Redis) without requiring architectural rewrites of the frontend or core API.

### SCAL-02: Modular Multi-Language Extensibility
- While Python 3 is the exclusive language for the initial release, all internal engine abstractions (Analyzers, Runners, Scanners) must use language-agnostic interfaces.
- Adding a future language analyzer (e.g., for TypeScript or Go) should only require registering a new analyzer adapter without modifying the core orchestration pipeline.
