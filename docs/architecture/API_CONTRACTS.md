# REST API AND SERVER-SENT EVENTS (SSE) CONTRACT SPECIFICATION

**Document ID:** ARCH-006  
**Project:** CodeSense — A Generative AI-Based Intelligent Code Review, Debugging and Explanation Assistant  
**Author:** Senior Software Architect, Database Architect & Backend Systems Designer  
**Status:** Approved Architectural Baseline  
**Phase:** Phase 02 — System Architecture and Database Design  
**Date:** 2026-11-25  

---

## 1. API Architecture Overview

The CodeSense backend exposes a versioned RESTful API under the `/api/v1/` route prefix, accompanied by dedicated Server-Sent Events (SSE) streaming endpoints for real-time generative token streaming.

### Core Architectural Principles:
1. **Pydantic Type Contracts:** Every request and response schema is defined using Pydantic v2 models with strict field validation, type coercions, and field constraints.
2. **Payload Protection:** Submissions are validated at the ingress boundary. Submissions exceeding 64 KB or 1,000 lines are rejected with HTTP 413 (Payload Too Large).
3. **Standardized Error Bodies:** All errors return an RFC 9457-compliant JSON schema (`ErrorResponse`) containing a machine-readable error code, human-readable message, and diagnostic metadata (Problem Details for HTTP APIs, obsoleting RFC 7807).
4. **SSE for Streaming:** Real-time AI token streaming is implemented using Server-Sent Events (`text/event-stream`), avoiding unnecessary bidirectional WebSocket overhead.

---

## 2. API Endpoint Catalogue

| Category | HTTP Method | Endpoint Route | Description |
|---|---|---|---|
| **System & Health** | `GET` | `/api/v1/health` | Comprehensive health check (PostgreSQL, Docker, Ollama). |
| **System & Health** | `GET` | `/api/v1/status` | Detailed system status and active resource metrics. |
| **Code Submissions**| `POST`| `/api/v1/submissions` | Create an immutable code submission snapshot. |
| **Code Submissions**| `GET` | `/api/v1/submissions/{id}` | Retrieve full submission details by UUID. |
| **Code Execution** | `POST`| `/api/v1/execute` | Execute submitted code inside isolated Docker sandbox. |
| **Code Execution** | `GET` | `/api/v1/execute/{id}` | Retrieve execution trace and container exit diagnostics. |
| **Static Review** | `POST`| `/api/v1/review` | Trigger static code review (AST, Pylint) + AI summary. |
| **Quality Analysis**| `POST`| `/api/v1/quality` | Calculate deterministic Code Quality Score (0–100). |
| **Debugging** | `POST`| `/api/v1/debug` | Diagnose exception tracebacks and generate syntax-checked patch. |
| **Code Explanation**| `POST`| `/api/v1/explain` | Generate multi-tier (Beginner/Intermediate/Advanced) explanation. |
| **Test Generation** | `POST`| `/api/v1/tests/generate` | Synthesize grounded 5-partition Pytest unit test suite. |
| **Test Execution** | `POST`| `/api/v1/tests/execute` | Execute Pytest suite in Docker sandbox. |
| **Patch Verification**| `POST`| `/api/v1/patches/verify` | Verify patch against tests and report observed regressions. |
| **Submission History**| `GET` | `/api/v1/history/submissions` | Paginated listing of past code submissions and scores. |
| **AI Assistant** | `POST`| `/api/v1/assistant/chat` | SSE streaming endpoint for context-aware conversational chat. |
| **AI Assistant** | `GET` | `/api/v1/assistant/conversations` | Retrieve conversation threads and chat history. |

---

## 3. Standardized Error Response Contract

All non-2xx responses return the standardized `ErrorResponse` schema conforming to RFC 9457 (Problem Details for HTTP APIs):

```json
{
  "error": {
    "code": "PAYLOAD_TOO_LARGE",
    "message": "Submission exceeds backend analysis limit (Max: 64 KB / 1,000 lines). Please trim code or analyze individual functions.",
    "details": {
      "line_count": 1420,
      "byte_size": 78240,
      "max_lines": 1000,
      "max_bytes": 65536
    },
    "timestamp": "2026-11-25T14:30:00Z",
    "request_id": "req_8f1a2c3d4e5f"
  }
}
```

### Table 3.1: Standard Error Code Registry (RFC 9457)

*Note on Status Code Semantics:* In accordance with REST best practices, successfully processed execution requests—including those where the executed script terminates with runtime exceptions, timeouts, memory limits (OOM), or unexplained kills—return **HTTP 200 OK** with structured diagnostics in the response payload. HTTP 4xx/5xx status codes are reserved strictly for protocol, input validation, or backend infrastructure failures.

| Error Code | HTTP Status | Scenario |
|---|---|---|
| `VALIDATION_ERROR` | 422 | Inbound JSON violates Pydantic schema constraints. |
| `PAYLOAD_TOO_LARGE` | 413 | Code submission exceeds 64 KB or 1,000 lines of code. |
| `SYNTAX_ERROR` | 400 | Code cannot compile; blocks quality scoring until resolved. |
| `RATE_LIMIT_EXCEEDED` | 429 | Client exceeded execution or inference rate limit. |
| `DOCKER_SERVICE_UNAVAILABLE` | 503 | Infrastructure failure: Docker daemon unreachable or execution pool saturated. |
| `CONTAINER_SPAWN_FAILURE` | 500 | Infrastructure failure: Docker container could not be initialized or started. |
| `OLLAMA_SERVICE_UNAVAILABLE` | 503 | Infrastructure failure: Ollama inference engine unreachable or model not loaded. |
| `DATABASE_ERROR` | 500 | Infrastructure failure: Database connection dropout or transactional conflict. |
| `RESOURCE_NOT_FOUND` | 404 | Requested submission, patch, or conversation ID does not exist. |

---

## 4. Detailed Endpoint Specifications

### 4.1 System Health: `GET /api/v1/health`
- **Purpose:** Verifies live connectivity across PostgreSQL, Docker socket, and Ollama HTTP service.
- **Request:** None.
- **Success Response (HTTP 200 OK):**
```json
{
  "status": "HEALTHY",
  "version": "1.0.0",
  "timestamp": "2026-11-25T14:30:00Z",
  "dependencies": {
    "database": {
      "status": "UP",
      "latency_ms": 2.45
    },
    "docker": {
      "status": "UP",
      "active_containers": 1,
      "runner_image": "codesense-runner:latest"
    },
    "ollama": {
      "status": "UP",
      "model": "qwen2.5-coder:7b",
      "latency_ms": 14.20
    }
  }
}
```

---

### 4.2 Code Submission: `POST /api/v1/submissions`
- **Purpose:** Ingests source code, validates capacity constraints, and persists an immutable snapshot.
- **Validation Rules:**
  - `source_code`: Required string, $1 \le \text{lines} \le 1000$, $\text{size} \le 64\text{KB}$.
  - `workspace_id`: Required UUID.
- **Request Example:**
```json
{
  "workspace_id": "a0eebc99-9c0b-4ef8-bb6d-6bb9bd380a11",
  "source_code": "def binary_search(arr, target):\n    low, high = 0, len(arr) - 1\n    while low <= high:\n        mid = (low + high) // 2\n        if arr[mid] == target:\n            return mid\n        elif arr[mid] < target:\n            low = mid + 1\n        else:\n            high = mid - 1\n    return -1\n"
}
```
- **Success Response (HTTP 201 Created):**
```json
{
  "submission_id": "b1eebc99-9c0b-4ef8-bb6d-6bb9bd380a22",
  "workspace_id": "a0eebc99-9c0b-4ef8-bb6d-6bb9bd380a11",
  "code_hash": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
  "line_count": 11,
  "byte_size": 268,
  "created_at": "2026-11-25T14:31:00Z"
}
```

---

### 4.3 Code Execution: `POST /api/v1/execute`
- **Purpose:** Spawns an ephemeral Docker container to execute untrusted code under approved resource constraints.
- **HTTP Status Code Policy:** All successfully dispatched and monitored container runs return **HTTP 200 OK** with the operational result (`status` set to `SUCCESS`, `RUNTIME_ERROR`, `TIMEOUT`, `OOM`, or `UNKNOWN_TERMINATION`). HTTP 5xx codes are reserved strictly for infrastructure failures (e.g., Docker daemon down, container spawn failure).
- **Validation Rules:** Requires either `submission_id` (UUID) or inline `source_code` (validated to 64KB/1000 lines). Optional `stdin_data` string capped at 16 KB.
- **Request Example:**
```json
{
  "submission_id": "b1eebc99-9c0b-4ef8-bb6d-6bb9bd380a22",
  "stdin_data": ""
}
```
- **Success Response (HTTP 200 OK):**
```json
{
  "execution_id": "f5eebc99-9c0b-4ef8-bb6d-6bb9bd380a66",
  "submission_id": "b1eebc99-9c0b-4ef8-bb6d-6bb9bd380a22",
  "status": "SUCCESS",
  "exit_code": 0,
  "stdout": "Execution completed.\n",
  "stderr": "",
  "duration_ms": 342.12,
  "is_truncated": false,
  "oom_killed": false,
  "timed_out": false,
  "created_at": "2026-11-25T14:32:00Z"
}
```
- **OOM Error Response (HTTP 200 OK with Diagnostics):**
```json
{
  "execution_id": "f5eebc99-9c0b-4ef8-bb6d-6bb9bd380a67",
  "submission_id": "b1eebc99-9c0b-4ef8-bb6d-6bb9bd380a22",
  "status": "OOM",
  "exit_code": 137,
  "stdout": "",
  "stderr": "Execution halted: Process exceeded the 256MB memory limit (OOMKilled).\n",
  "duration_ms": 1210.50,
  "is_truncated": false,
  "oom_killed": true,
  "timed_out": false,
  "created_at": "2026-11-25T14:32:05Z"
}
```
- **Unknown Termination Response (HTTP 200 OK with Diagnostics):**
```json
{
  "execution_id": "f5eebc99-9c0b-4ef8-bb6d-6bb9bd380a68",
  "submission_id": "b1eebc99-9c0b-4ef8-bb6d-6bb9bd380a22",
  "status": "UNKNOWN_TERMINATION",
  "exit_code": 137,
  "stdout": "",
  "stderr": "Execution halted unexpectedly (Exit code 137): Process was terminated by an external SIGKILL signal. Neither cgroup OOM nor supervisor timeout was reported.\n",
  "duration_ms": 142.10,
  "is_truncated": false,
  "oom_killed": false,
  "timed_out": false,
  "created_at": "2026-11-25T14:32:10Z"
}
```

---

### 4.4 Static Quality Analysis: `POST /api/v1/quality`
- **Purpose:** Runs Python AST, Radon, Bandit, and Pylint, computing the bounded deterministic Code Quality Score ($Q$).
- **Request Example:**
```json
{
  "submission_id": "b1eebc99-9c0b-4ef8-bb6d-6bb9bd380a22"
}
```
- **Success Response (HTTP 200 OK):**
```json
{
  "score_id": "e4eebc99-9c0b-4ef8-bb6d-6bb9bd380a55",
  "submission_id": "b1eebc99-9c0b-4ef8-bb6d-6bb9bd380a22",
  "composite_score": 88.50,
  "status": "CALCULATED",
  "formula_version": "1.0.0",
  "components": {
    "pylint": {
      "score": 92.00,
      "raw_rating": 9.20,
      "weight": 0.40,
      "weighted_contribution": 36.80
    },
    "maintainability_index": {
      "score": 82.50,
      "raw_score": 82.50,
      "weight": 0.30,
      "weighted_contribution": 24.75
    },
    "complexity": {
      "score": 90.00,
      "total_penalties": 10,
      "weight": 0.15,
      "weighted_contribution": 13.50,
      "function_breakdown": [
        {
          "name": "binary_search",
          "complexity": 6,
          "rank": "B",
          "penalty": 5
        }
      ]
    },
    "security": {
      "score": 90.00,
      "total_deductions": 10,
      "weight": 0.15,
      "weighted_contribution": 13.45,
      "issues_detected": 1
    }
  },
  "missing_analyzers": [],
  "warning_banner": null
}
```
- **Degraded Status Response (When Bandit fails / times out):**
```json
{
  "score_id": "e4eebc99-9c0b-4ef8-bb6d-6bb9bd380a56",
  "submission_id": "b1eebc99-9c0b-4ef8-bb6d-6bb9bd380a22",
  "composite_score": 87.25,
  "status": "DEGRADED_PARTIAL",
  "formula_version": "1.0.0",
  "missing_analyzers": ["BANDIT"],
  "warning_banner": "Notice: Security scanning (Bandit) was temporarily unavailable. Composite score is marked DEGRADED (Partial) and calculated across remaining available analyzers using proportionally renormalized weights."
}
```

---

### 4.5 Automated Patch Verification: `POST /api/v1/patches/verify`
- **Purpose:** Executes the applicable Pytest suite against original and patched code in the Docker sandbox, returning empirical pass/fail transitions and observed regressions.
- **Request Example:**
```json
{
  "patch_id": "28eebc99-9c0b-4ef8-bb6d-6bb9bd380a99",
  "test_suite_id": "06eebc99-9c0b-4ef8-bb6d-6bb9bd380a77"
}
```
- **Success Response (HTTP 200 OK):**
```json
{
  "verification_id": "39eebc99-9c0b-4ef8-bb6d-6bb9bd380aaa",
  "patch_id": "28eebc99-9c0b-4ef8-bb6d-6bb9bd380a99",
  "test_suite_id": "06eebc99-9c0b-4ef8-bb6d-6bb9bd380a77",
  "verified": true,
  "pre_patch_results": {
    "passed": 2,
    "failed": 1,
    "total": 3
  },
  "post_patch_results": {
    "passed": 3,
    "failed": 0,
    "total": 3
  },
  "transitions": [
    {
      "test_name": "test_boundary_empty_input",
      "pre_status": "FAILED",
      "post_status": "PASSED"
    }
  ],
  "regressions_observed": [],
  "disclaimer": "Automated patch verification evaluates the corrected implementation against the defined test suite, reports whether previously failing tests pass, and identifies regressions observed within the tested cases. Passing tests do not establish complete mathematical correctness or guarantee the absence of all possible regressions."
}
```

---

## 5. Server-Sent Events (SSE) Streaming Protocol Specification

The CodeSense AI Assistant delivers streaming tokens over a persistent Server-Sent Events connection.

### 5.1 Connection Establishment
- **Endpoint:** `POST /api/v1/assistant/chat`
- **Request Headers:**
  - `Accept: text/event-stream`
  - `Content-Type: application/json`
- **Response Headers:**
  - `Content-Type: text/event-stream; charset=utf-8`
  - `Cache-Control: no-cache, no-transform`
  - `Connection: keep-alive`
  - `X-Accel-Buffering: no` (disables reverse proxy Nginx buffering)

### 5.2 SSE Event Stream Protocol Schema

The server dispatches typed event blocks adhering strictly to the SSE specification:

```text
event: <event_type>
data: <json_string>
\n\n
```

#### Event Type 1: `meta` (Initial Connection Metadata)
Dispatched once immediately upon establishing the stream.
```text
event: meta
data: {"conversation_id": "4aeebc99-9c0b-4ef8-bb6d-6bb9bd380abb", "model": "qwen2.5-coder:7b", "tokens_prompt": 412}

```

#### Event Type 2: `token` (Incremental Token Delta)
Dispatched for every generated token chunk.
```text
event: token
data: {"chunk": "The "}

event: token
data: {"chunk": "IndexError "}

event: token
data: {"chunk": "occurs "}

```

#### Event Type 3: `status` (Optional Sub-Task Status)
Informs the UI of background milestones (e.g. static analysis complete).
```text
event: status
data: {"stage": "CONTEXT_ASSEMBLED", "message": "Injected 3 linter findings and quality score 84.5"}

```

#### Event Type 4: `done` (Stream Completion)
Dispatched when generation finishes successfully.
```text
event: done
data: {"message_id": "5beebc99-9c0b-4ef8-bb6d-6bb9bd380acc", "tokens_generated": 145, "finish_reason": "stop"}

```

#### Event Type 5: `error` (Stream Exception)
Dispatched if Ollama fails or a runtime exception interrupts generation.
```text
event: error
data: {"code": "INFERENCE_FAILED", "message": "Ollama connection lost during token generation."}

```

### 5.3 Client Disconnection & Cancellation Handling
1. **Cooperative Cancellation:** The client can abort generation at any time by closing the HTTP stream (`AbortController.abort()` in JavaScript/TypeScript).
2. **Backend Cancellation Detection:** FastAPI monitors the client disconnect state via `request.is_disconnected()`. Upon detecting a disconnect, the backend immediately cancels the upstream async HTTP request to Ollama, freeing local GPU/CPU resources.
3. **Heartbeat Pings:** To prevent intermediate proxies or load balancers from terminating idle connections during model pre-fill, the server emits a comment heartbeat (`: ping\n\n`) every 10 seconds.

---

## 6. Verification and Compliance Sign-Off

The REST API and SSE Contract Specification satisfies all functional and non-functional requirements for client-backend communication (`FR-001` through `FR-027`, `NFR-SEC-03`, `NFR-PERF-03`). All backend route handlers in Phase 5 and frontend service clients in Phase 4 derive directly from this contract.