# SYSTEM ARCHITECTURE SPECIFICATION: CODESENSE

**Document ID:** ARCH-001  
**Project:** CodeSense — A Generative AI-Based Intelligent Code Review, Debugging and Explanation Assistant  
**Author:** Senior Software Architect, Database Architect & Backend Systems Designer  
**Status:** Approved Architectural Baseline  
**Phase:** Phase 02 — System Architecture and Database Design  
**Date:** 2026-11-25  

---

## 1. System Context and Architectural Purpose

CodeSense is an intelligent programming assistant designed to provide transparent, multi-stage code analysis, deterministic security and complexity metrics, isolated runtime execution, grounded test generation, and context-aware conversational guidance for Python developers and students.

The primary architectural goal is to synthesize **deterministic, reproducible static analysis and execution facts** with **probabilistic generative AI guidance**, strictly maintaining clear provenance boundaries between empirical findings and heuristic recommendations.

```mermaid
flowchart TD
    User["Python Developer / Student\n(Client Web Browser)"]
    
    subgraph CodeSense_Boundary["CodeSense System Boundary"]
        Frontend["Frontend Presentation Layer\n(React 18 + TypeScript + Monaco Editor + Tailwind CSS)"]
        Backend["Backend Orchestration Layer\n(FastAPI + Python 3.10+ Asynchronous Core)"]
        ScoringService["Deterministic Quality Scoring Engine\n(AST + Pylint + Radon + Bandit)"]
        DB[(Relational Storage\nPostgreSQL Relational DB)]
    end

    subgraph External_Host_Services["Isolated Host & Subsystem Dependencies"]
        DockerHost["CPython Docker Sandbox Daemon\n(Isolated Non-Root Linux Containers)"]
        OllamaHost["Local LLM Inference Runtime\n(Ollama + Qwen2.5-Coder 7B/14B)"]
    end

    User -->|"HTTPS / WSS / SSE\nCode Submissions & Prompts"| Frontend
    Frontend -->|"JSON REST API & SSE Streams\n(HTTP /api/v1/*)"| Backend
    Backend -->|"Persists Runs, Scores & History\n(SQLAlchemy Async ORM)"| DB
    Backend -->|"Dispatches Analysis Tasks\n(In-Process Async Worker)"| ScoringService
    Backend -->|"Dispatches Untrusted Code\n(Docker API via Unix Socket)"| DockerHost
    Backend -->|"Requests Contextual AI Guidance\n(HTTP REST Client)"| OllamaHost
```

---

## 2. Decoupled Three-Tier Architecture

CodeSense is structured into three strictly decoupled, horizontally scalable architectural tiers:

```mermaid
flowchart LR
    subgraph Tier1["Tier 1: Presentation Layer (Client)"]
        T1_Monaco["Monaco Code Editor\n(10,000 LOC View Capacity)"]
        T1_Diff["Side-by-Side Diff Viewer\n(Patch Inspection)"]
        T1_Quality["Deterministic Quality Gauges\n(0-100 Score & Metric Breakdowns)"]
        T1_Chat["Context-Aware Chat Drawer\n(SSE Token Consumer)"]
        T1_History["Historical Submission Explorer\n(Audit & Review)"]
    end

    subgraph Tier2["Tier 2: Application & Orchestration Layer (FastAPI Core)"]
        T2_Gateway["API Gateway & Middleware\n(CORS, Rate Limiting, Request ID)"]
        T2_Submission["Submission Manager\n(Max 64KB / 1,000 LOC Cap)"]
        T2_Analysis["Static Analysis Orchestrator\n(AST, Pylint, Radon, Bandit)"]
        T2_Execution["Execution Supervisor\n(5.0s Soft / 5.5s Hard Deadline)"]
        T2_AIOrch["AI Context Assembler & Prompt Registry\n(Untrusted Input Defense)"]
        T2_Repo["Data Access Repository Layer\n(Atomic Transactions)"]
    end

    subgraph Tier3["Tier 3: Persistence & Execution Infrastructure Layer"]
        T3_Postgres[(PostgreSQL 15+\nRelational Storage)]
        T3_Docker["Docker Sandbox Engine\n(CPython 3.10+, --network none, UID 1000)"]
        T3_Ollama["Ollama Runtime\n(Qwen2.5-Coder Inference)"]
    end

    Tier1 -->|"REST & SSE (HTTP/1.1 or HTTP/2)"| Tier2
    Tier2 -->|"Async SQLAlchemy / asyncpg"| T3_Postgres
    Tier2 -->|"Docker SDK (REST via /var/run/docker.sock)"| T3_Docker
    Tier2 -->|"Async HTTP (httpx Client)"| T3_Ollama
```

### 2.1 Tier Responsibilities

#### Tier 1: Presentation Layer (Frontend)
- **Technology:** React 18, TypeScript 5, Vite, Monaco Editor (`@monaco-editor/react`), Tailwind CSS.
- **Responsibilities:**
  - Manages developer input with full syntax highlighting, indentation, and code diagnostics.
  - Renders side-by-side Monaco Diff Viewer for proposed patch suggestions.
  - Displays deterministic Code Quality Score (0–100) alongside individual component breakdowns (Maintainability Index, Cyclomatic Complexity, Bandit Security issues, Pylint Global Evaluation Rating).
  - Consumes Server-Sent Events (SSE) streams for real-time AI token rendering.
  - Strictly adheres to the **14 "No-AI-Slop" design rules**: Dark navy/graphite palette (`#0F172A`, `#1E293B`), zero emojis, clear visual hierarchy, and distinct badges delineating *Deterministic Findings* from *Generative Suggestions*.

#### Tier 2: Application & Orchestration Layer (Backend)
- **Technology:** Python 3.10+, FastAPI, Pydantic v2, SQLAlchemy 2.0 (Async), Alembic.
- **Responsibilities:**
  - Validates all inbound payloads, enforcing the 64 KB and 1,000-line submission limits (HTTP 413 rejection).
  - Orchestrates deterministic static analysis across Python AST, Pylint, Radon, and Bandit.
  - Computes the bounded composite Code Quality Score ($Q \in [0, 100]$) and handles missing metrics via `DEGRADED (Partial)` state renormalization.
  - Manages the containerized execution supervisor, handling process timeouts (5.0s soft, 5.5s hard) and container lifecycles.
  - Assembles untrusted workspace context into structured prompts, communicates with Ollama, validates AI output schemas, and streams token chunks via SSE.
  - Persists submission snapshots, analysis runs, test suites, and chat histories in PostgreSQL.

#### Tier 3: Persistence & Execution Infrastructure Layer
- **PostgreSQL 15+:** Stores immutable submission snapshots, relational analyzer records, quality metrics, execution traces, test outcomes, patches, and conversational history.
- **CPython Docker Sandbox:** Provides secure, ephemeral, unprivileged Linux container sandboxes to execute untrusted user scripts and Pytest suites without network access.
- **Ollama Inference Engine:** Runs local, private open-weights foundation models (`Qwen2.5-Coder-7B-Instruct` or `14B`) on developer hardware via local HTTP REST endpoints.

---

## 3. Trust Boundaries and Security Architecture

```mermaid
flowchart TD
    subgraph Untrusted_Zone["Untrusted Client Zone"]
        ClientCode["User-Submitted Python Code\n(May contain infinite loops, fork bombs, exploits, or malware)"]
        ClientChat["User Chat Query\n(May contain prompt injection attempts)"]
    end

    subgraph Trust_Boundary_1["Trust Boundary 1: API Ingress Validation"]
        Gateway["FastAPI Gateway / Input Sanitizer\n- Max Payload: 64 KB / 1,000 Lines\n- Content-Type: application/json\n- Pydantic Type Enforcement\n- Rate Limiting (Token Bucket)"]
    end

    subgraph Trusted_Zone["Trusted Application Execution Zone"]
        BackendCore["FastAPI Backend Services\n- Database Credentials\n- Host Environment Variables\n- Orchestration State Machines\n- Deterministic Scoring Logic"]
        DBStore[(PostgreSQL Relational DB)]
    end

    subgraph Trust_Boundary_2["Trust Boundary 2: Container Sandbox Boundary"]
        DockerDaemon["Docker Daemon (Privileged Unix Socket)"]
        Sandbox["Ephemeral Container Sandbox\n- UID: 1000:1000\n- Capabilities: None (--cap-drop ALL)\n- Network: Loopback Only (--network none)\n- Root FS: Read-Only (--read-only)\n- Tmpfs: 32MB (noexec, nosuid, nodev)\n- Limits: 256MB RAM, 0.5 CPU, 32 PIDs"]
    end

    subgraph Trust_Boundary_3["Trust Boundary 3: AI Model Delimitation"]
        PromptAssembler["Context Assembler\n- Enforces Code as Data (Never Instructions)\n- Delimited via XML/Markdown Tags\n- Strict Output Pydantic Validation\n- AST Syntax Verification on Patches"]
        LLMEngine["Ollama Runtime (Qwen2.5-Coder)"]
    end

    ClientCode --> Gateway
    ClientChat --> Gateway
    Gateway --> BackendCore
    BackendCore --> DBStore
    BackendCore -->|"Privileged Launch"| DockerDaemon
    DockerDaemon -->|"Isolated Spawn"| Sandbox
    BackendCore -->|"Context Injection Payload"| PromptAssembler
    PromptAssembler --> LLMEngine
```

### Trust Boundary Rules
1. **Client Code is Hostile:** All user-submitted code is treated as potentially adversarial. It is never executed in the backend host process, never written to persistent host filesystems, and never granted outbound external network access. Containers retain local loopback (`127.0.0.1`) only.
2. **Docker Socket is Privileged:** The FastAPI backend holds access to `/var/run/docker.sock` to orchestrate containers. The Docker socket is **never exposed over TCP, never accessible to the network, and never mounted into user execution containers**.
3. **Local Application Binding (127.0.0.1) & Host Header Validation:** The application binds strictly to `127.0.0.1` by default to prevent unauthorized access from local area network (LAN) devices. Middleware enforces strict `Host` and `Origin` validation to defeat DNS rebinding attacks.
4. **CSRF & Preflight Defense:** State-changing API endpoints require custom client headers (`X-CodeSense-Client`), preventing drive-by cross-site request forgery from external web pages.
5. **User Code is Data to the LLM:** User code is injected into LLM prompts inside strict XML boundaries (`<source_code>...</source_code>`) with explicit instructions that code comments or string literals cannot alter system prompt constraints.
6. **Backend Secrets are Isolated:** Container spawn parameters strictly exclude host environment variables, ensuring database passwords and system configurations cannot be inspected by untrusted code.
7. **No Claims of Absolute Security:** Isolation boundaries provide defense-in-depth within unprivileged Linux container mechanisms; they do not claim mathematical immunity against unpatched host kernel-level zero-days.

---

## 4. Architectural Sequence Diagrams

### 4.1 Sequence 1: Code Execution Flow

```mermaid
sequenceDiagram
    autonumber
    actor User as Developer / Student
    participant UI as React Frontend
    participant API as FastAPI Router (/execute)
    participant Sup as Execution Supervisor
    participant Dkr as Docker Daemon
    participant Cont as CPython Sandbox Container
    participant DB as PostgreSQL DB

    User->>UI: Clicks "Run Code"
    UI->>API: POST /api/v1/execute {code, submission_id, input_data}
    API->>API: Validate payload size (<= 64KB, <= 1000 lines)
    API->>Sup: Dispatch execution request
    Sup->>Dkr: Create container (--network none, --read-only, --pids-limit 32, 256MB RAM, 0.5 CPU)
    Sup->>Cont: Stream script content to /tmp/script.py
    Sup->>Cont: Start execution & Start 5.0s supervisor timer
    
    alt Normal Execution (Terminates < 5.0s)
        Cont-->>Sup: Process exit (code 0 or non-zero traceback)
        Sup->>Sup: Capture stdout/stderr (bounded at 64KB)
    else Soft Timeout (Exceeds 5.0s)
        Sup->>Cont: Send SIGTERM
        Sup->>Sup: Wait 500ms grace period
        opt Still Running after 5.5s
            Sup->>Cont: Send SIGKILL (Hard Deadline)
        end
    else Out-Of-Memory (OOM) Event
        Cont->>Dkr: Kernel OOM Killer triggers (exceeds 256MB)
        Dkr->>Sup: Container exit code 137
        Sup->>Dkr: Inspect container State.OOMKilled == true
        Sup->>Sup: Classify as OOM
    else External SIGKILL (Exit 137, OOMKilled == false, Timer not expired)
        Dkr->>Sup: Container exit code 137
        Sup->>Dkr: Inspect container State.OOMKilled == false
        Sup->>Sup: Classify as UNKNOWN_TERMINATION
    end

    Sup->>Dkr: Remove container (--rm / force remove)
    Sup->>Sup: Classify status (SUCCESS, RUNTIME_ERROR, TIMEOUT, OOM, UNKNOWN_TERMINATION)
    Sup->>DB: Persist execution_runs record
    Sup-->>API: Return ExecutionResult DTO
    API-->>UI: HTTP 200 OK {stdout, stderr, exit_code, duration_ms, status}
    UI->>User: Display execution terminal & diagnostics
```

---

### 4.2 Sequence 2: Intelligent Code Review & Quality Analysis Sequence

```mermaid
sequenceDiagram
    autonumber
    actor User as Developer / Student
    participant UI as React Frontend
    participant API as FastAPI Router (/review & /quality)
    participant Static as Static Analysis Orchestrator
    participant Score as Deterministic Scoring Service
    participant AI as AI Review Synthesizer (Ollama)
    participant DB as PostgreSQL DB

    User->>UI: Clicks "Analyze & Review Code"
    UI->>API: POST /api/v1/review {submission_id, code}
    API->>Static: Trigger parallel deterministic analyzers

    par Python AST & Pylint
        Static->>Static: Parse AST tree (syntax, boundaries)
        Static->>Static: Run Pylint programmatic runner (diagnostics, Global Rating /10)
    and Radon Metrics
        Static->>Static: Compute Cyclomatic Complexity per function
        Static->>Static: Compute Maintainability Index (MI) & Raw LOC/SLOC
    and Bandit Security
        Static->>Static: Scan for vulnerabilities (eval, pickle, shell injection)
    end

    Static-->>Score: Aggregate raw analyzer outputs
    Score->>Score: Calculate S_pylint, S_mi, S_cc, S_sec (clamped [0, 100])
    
    alt All Analyzers Succeeded
        Score->>Score: Q = 0.40(S_pylint) + 0.30(S_mi) + 0.15(S_cc) + 0.15(S_sec)
        Score->>Score: Status = "CALCULATED"
    else Analyzer Outage / Failure
        Score->>Score: Re-normalize remaining component weights proportionally
        Score->>Score: Status = "DEGRADED (Partial)" + Warning Banner
    else Syntax Error Present
        Score->>Score: Status = "UNAVAILABLE (Syntax Error Present)"
    end

    Score->>DB: Persist quality_scores & analyzer_findings records
    Score-->>API: Return deterministic score & findings
    
    API->>AI: Request Executive Summary (Pass score, metrics, findings)
    AI->>AI: Synthesize natural-language summary & prioritized refactoring
    AI-->>API: Return AI Summary (Pydantic validated)
    
    API->>DB: Persist analysis_runs record
    API-->>UI: HTTP 200 OK {quality_score, findings, executive_summary}
    UI->>User: Render Quality Gauge, Metric Cards & Review Cards
```

---

### 4.3 Sequence 3: AI-Powered Debugging & Patch Verification Sequence

```mermaid
sequenceDiagram
    autonumber
    actor User as Developer / Student
    participant UI as React Frontend
    participant API as FastAPI Router (/debug & /patches/verify)
    participant AI as Ollama (Qwen2.5-Coder)
    participant AST as Python AST Validator
    participant Dkr as Sandboxed Pytest Runner
    participant DB as PostgreSQL DB

    User->>UI: Clicks "Debug & Fix" on runtime error
    UI->>API: POST /api/v1/debug {code, traceback, stdout, stderr}
    API->>AI: Prompt Root-Cause Diagnosis & Replacement Patch
    AI-->>API: Return JSON {root_cause, fix_explanation, patched_code}
    
    API->>AST: Validate patched_code syntax (ast.parse)
    alt Syntax Valid
        AST-->>API: Syntax OK (Syntax-Validated Patch Suggestion)
    else Syntax Invalid
        API->>AI: Retry prompt once with syntax error context
        AI-->>API: Return corrected JSON
        API->>AST: Re-validate syntax
    end

    API->>DB: Persist code_patches record (status = "SYNTAX_VALIDATED")
    API-->>UI: HTTP 200 OK {root_cause, explanation, patched_code, diff}
    UI->>User: Display diagnosis & side-by-side Monaco diff

    opt User Clicks "Verify Patch Against Tests"
        User->>UI: Clicks "Verify Patch"
        UI->>API: POST /api/v1/patches/verify {patch_id, test_suite_id}
        API->>Dkr: Execute test suite against original code in sandbox
        Dkr-->>API: Pre-fix results (e.g. 1 failed, 2 passed)
        API->>Dkr: Execute test suite against patched code in sandbox
        Dkr-->>API: Post-fix results (e.g. 3 passed, 0 failed)
        API->>API: Compare results & detect observed regressions
        API->>DB: Persist patch_verification_runs record
        API-->>UI: HTTP 200 OK {pre_results, post_results, verified, regressions}
        UI->>User: Display comparative verification report with disclaimers
    end
```

---

### 4.4 Sequence 4: AI Assistant Request & SSE Streaming Sequence

```mermaid
sequenceDiagram
    autonumber
    actor User as Developer / Student
    participant UI as React Frontend (EventSource / Fetch)
    participant API as FastAPI SSE Endpoint (/assistant/chat)
    participant Ctx as Context Assembler
    participant DB as PostgreSQL DB
    participant AI as Ollama Streaming Engine

    User->>UI: Submits question in chat drawer
    UI->>API: POST /api/v1/assistant/chat {conversation_id, message, active_context_flags}
    API->>DB: Fetch recent conversation history (last 10 messages)
    API->>Ctx: Assemble current workspace snapshot:
    Note over Ctx: Active code + Selection + Latest error + Diagnostics + Quality score
    Ctx->>Ctx: Apply token budgeting (max 3,000 prompt tokens)
    Ctx->>Ctx: Enforce untrusted data delimiters (<source_code>, <diagnostics>)
    
    API->>AI: Dispatch streaming prompt (HTTP stream to /api/generate)
    API-->>UI: HTTP 200 OK (Content-Type: text/event-stream)

    loop Token Streaming
        AI-->>API: Token chunk (e.g. "The ", "IndexError ", "occurs...")
        API-->>UI: event: token\ndata: {"chunk": "..."}\n\n
        UI->>User: Render streaming markdown response
    end

    AI-->>API: Stream completion signal
    API->>DB: Persist user message and complete assistant response
    API-->>UI: event: done\ndata: {"message_id": "...", "finish_reason": "stop"}\n\n
    UI->>User: Finalize rendering & enable follow-up input
```

---

### 4.5 Sequence 5: Submission History & Database Interaction Sequence

```mermaid
sequenceDiagram
    autonumber
    actor User as Developer / Student
    participant UI as React Frontend
    participant API as FastAPI Router (/history)
    participant DB as PostgreSQL DB

    User->>UI: Navigates to "History & Progress" panel
    UI->>API: GET /api/v1/history/submissions?limit=20&offset=0
    API->>DB: Query code_submissions joined with quality_scores & execution_runs
    DB-->>API: Return historical summary records
    API-->>UI: HTTP 200 OK {submissions: [...], total_count: 42}
    UI->>User: Render tabular submission timeline with score tags

    User->>UI: Clicks specific historical submission
    UI->>API: GET /api/v1/submissions/{id}
    API->>DB: Query full submission snapshot, analyzer findings & patches
    DB-->>API: Return complete relational record graph
    API-->>UI: HTTP 200 OK {submission, analyses, scores, executions, patches}
    UI->>User: Load historical code into Monaco editor and restore diagnostic panels
```

---

## 5. Architectural Quality Attributes & SLA Targets

| Attribute | Architectural Mechanism | Concrete Metric / SLA Target |
|---|---|---|
| **Performance (Static Analysis)** | Concurrent thread dispatching of AST, Radon, Pylint, and Bandit | Latency $\le 1,500\text{ms}$ on 500-LOC Python file |
| **Performance (Container Startup)** | Pre-warmed container image caching, lightweight ephemeral spawn | Initialization & dispatch overhead $\le 800\text{ms}$ |
| **Performance (AI Streaming)** | Direct asynchronous HTTP chunk piping over Server-Sent Events | Time-To-First-Token (TTFT) $\le 2,000\text{ms}$ via Qwen2.5-Coder 7B |
| **Security & Isolation** | `--network none` (loopback only, no external connectivity), `--read-only`, non-root UID 1000, 32 PIDs, no capabilities | Complete external network block, zero persistent disk writes |
| **Reliability & Resiliency** | Bounded timeouts, supervisor timers, graceful degraded quality states | 5.0s soft / 5.5s hard execution deadlines; zero unhandled crashes |
| **Data Integrity** | PostgreSQL ACID transactions, foreign key constraints with cascade rules | 100% atomic persistence of submissions, runs, and quality scores |

---

## 6. Verification and Approval Sign-Off

This document establishes the official high-level system architecture for CodeSense Phase 2. All subsequent component designs, database schemas, and API contracts derive directly from this specification.