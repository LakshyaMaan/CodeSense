# REQUIREMENTS TRACEABILITY MATRIX: CODESENSE

## 1. Document Overview

This Requirements Traceability Matrix (RTM) establishes forward and backward traceability for every functional requirement (`FR-001` through `FR-027`) and non-functional requirement (`NFR`) defined for **CodeSense**. It maps each requirement to its corresponding core module, planned development phase (Phases 04 through 10), and the objective verification method required for final acceptance.

---

## 2. Functional Requirements Traceability Matrix

| Requirement ID | Requirement Summary | Core Module | Planned Phase | Verification Method & Test Approach |
|---|---|---|---|---|
| **FR-001** | Python Source Code Submission & Capacity Limits | Editor / Core | Phase 04 | Automated UI test verifying Monaco Editor accepts up to 10k lines; integration test verifying backend rejects $>64\text{KB}$ or $>1,000$ lines with HTTP 413 and clear message. |
| **FR-002** | Code Execution in Isolated Sandbox | Execution Engine | Phase 06 | Docker harness integration test verifying code runs inside container with `--network none`, `--pids-limit 32`, 256MB RAM, 5.0s soft timeout / 5.5s hard total deadline. |
| **FR-003** | Execution Output & Error Display | Execution Engine | Phase 06 | Pytest integration test checking stdout, stderr (capped at 64 KB), execution duration, and exit codes match expected values. |
| **FR-004** | Side-by-Side Diff Comparison | UI / Editor | Phase 04 | Visual component test verifying Monaco Diff Editor highlights additions/deletions and applies code patches. |
| **FR-005** | Analysis & Submission History | Storage / History | Phase 05 | PostgreSQL integration test verifying code snapshots, scores, and logs are persisted and reloaded accurately. |
| **FR-006** | Deterministic Static Code Review | Mod 1: Review | Phase 07 | Unit tests verifying Python AST & Pylint parser outputs structured issues with correct line/column coordinates. |
| **FR-007** | AI-Generated Review Summary | Mod 1: Review | Phase 08 | Prompt integration test verifying LLM synthesizes structured linter findings into a natural-language summary. |
| **FR-008** | In-Editor Issue Localization & Badging | Mod 1: Review | Phase 04 | Frontend test verifying editor gutter markers render at correct lines and scroll into view when clicked. |
| **FR-009** | Automated Bug & Exception Diagnosis | Mod 2: Debugging | Phase 08 | Automated evaluation on benchmark programs checking root-cause explanations correspond to runtime tracebacks. |
| **FR-010** | Automated Patch Generation | Mod 2: Debugging | Phase 08 | Synthetic code test ensuring AI patches compile via `ast.parse` and resolve target exceptions. |
| **FR-011** | Logical Error Detection Guidance | Mod 2: Debugging | Phase 08 | Prompt evaluation verifying heuristic warnings for infinite loops and unreachable code with intent disclaimers. |
| **FR-012** | Multi-Tiered Code Explanation | Mod 3: Explanation | Phase 08 | Automated prompt evaluation verifying Beginner, Intermediate, and Advanced tiers adhere to complexity constraints. |
| **FR-013** | Line-by-Line & Function Walkthrough | Mod 3: Explanation | Phase 08 | Structural test checking AST block boundaries match generated walkthrough step annotations. |
| **FR-014** | Algorithmic Complexity Profiling | Mod 3: Explanation | Phase 08 | Verification against benchmark algorithms checking generated Big-O time/space complexity matches theoretical values. |
| **FR-015** | Deterministic Complexity & Maintainability | Mod 4: Quality | Phase 07 | Unit tests verifying Radon metrics (Cyclomatic Complexity, Maintainability Index, LOC/SLOC) match CLI outputs. |
| **FR-016** | Static Security Vulnerability Scanning | Mod 4: Quality | Phase 07 | Security test suite running Bandit against insecure code snippets (eval, pickle) to verify issue detection. |
| **FR-017** | Transparent Composite Quality Scoring | Mod 4: Quality | Phase 07 | Mathematical unit test verifying composite Quality Score ($Q \in [0, 100]$) matches the clamped formula (with $S_{\text{pylint}}$ based on Pylint Global Evaluation Rating /10) and handles missing metrics via `DEGRADED (Partial)` tag. |
| **FR-018** | Actionable Optimization Recommendations | Mod 4: Quality | Phase 08 | Evaluation verifying high-complexity functions ($CC > 10$) trigger concrete refactoring suggestions. |
| **FR-019** | Multi-Partition Grounded Test Suite Synthesis | Mod 5: Testing | Phase 09 | Schema test verifying AI-generated Pytest suites cover 5 partitions, ground in docstrings, Python type hints, documented examples, and user constraints, label inferred expected behavior as `INFERRED / UNVERIFIED`, require user review/confirmation for ambiguous behavior, and filter tautological tests via AST. |
| **FR-020** | Isolated Test Suite Execution | Mod 5: Testing | Phase 09 | Docker test runner verifying Pytest runs inside sandbox and parses test outcomes (`PASSED`, `FAILED`, `ERROR`, `TIMEOUT`, `OOM`). |
| **FR-021** | Automated Patch Verification | Mod 5: Testing | Phase 09 | Automated test runner verifying patch verification evaluates corrected implementation against defined test suites, reports whether previously failing tests pass, identifies regressions observed within tested cases, and disclaims complete mathematical correctness. |
| **FR-022** | Context-Aware Conversational Assistant | Mod 6: Assistant | Phase 08 | Context injection test verifying LLM receives active code, execution logs, quality scores, and test results. |
| **FR-023** | Interactive Code Clarification | Mod 6: Assistant | Phase 08 | Functional test querying assistant about specific line edits and verifying accurate line-number citations. |
| **FR-024** | Restricted Pedagogical Scope Enforcement | Mod 6: Assistant | Phase 08 | System prompt boundary test verifying assistant declines non-programming queries. |
| **FR-025** | Graceful Handling of AI Service Outages | Core / Backend | Phase 05 / 08 | Chaos test verifying static review and Docker execution remain operational when Ollama service is stopped. |
| **FR-026** | AI Response Schema Validation | Backend / AI | Phase 08 | Pydantic validation unit test verifying malformed LLM outputs trigger corrective retries or safe fallbacks. |
| **FR-027** | Sandbox Resource Kill, OOM & Timeout Handling | Execution Engine | Phase 06 | Container test verifying Docker `State.OOMKilled` and supervisor timer state accurately differentiate OOM kills from timeouts without relying on exit code 137 alone. |

---

## 3. Non-Functional Requirements Traceability Matrix

| Requirement ID | Category | Target / Requirement | Planned Phase | Verification Method & Evaluation Approach |
|---|---|---|---|---|
| **SEC-01** | Security | Sandboxed Execution Isolation & Defense-in-Depth | Phase 06 | Security audit verifying `--network none`, `--read-only`, `--cap-drop ALL`, `--pids-limit 32`, non-root user, 64KB buffers, and resource caps with realistic boundary disclosures. |
| **SEC-02** | Security | Secret & Credential Protection | Phase 05 | Penetration test verifying user code cannot access host environment variables or database credentials. |
| **SEC-03** | Security | Input Validation, Capacity & Output Sanitization | Phase 05 / 08 | Payload test verifying Monaco handles 10,000 lines, backend rejects $>64\text{KB}$ or $>1,000$ lines with HTTP 413, and LLM markdown output is sanitized against XSS. |
| **SEC-04** | Security | DoS & Concurrency Throttling | Phase 05 / 06 | Load test verifying rate limiting and concurrency throttling on container execution endpoints. |
| **REL-01** | Reliability | Fault Isolation & Graceful Degradation | Phase 08 | Fault-injection test verifying system remains responsive when Ollama or Docker runner is terminated. |
| **REL-02** | Reliability | Standardized Error Handling & OOM Classification | Phase 05 | API regression test verifying all unhandled backend exceptions return standardized JSON error bodies, and OOM vs timeout are accurately diagnosed. |
| **REL-03** | Reliability | Data Consistency & Soft Deletes | Phase 05 | Database transactional test verifying atomic commits and historical record preservation. |
| **REL-04** | Reliability | Model Failure & JSON Retry | Phase 08 | Mock test injecting malformed JSON from model and verifying automatic single-retry correction. |
| **PERF-01** | Performance | Static Analysis Latency ($\le 1,500\text{ms}$) | Phase 07 / 10 | Benchmark test measuring AST, Pylint, Radon, and Bandit execution on 500-LOC Python files. |
| **PERF-02** | Performance | Container Lifecycle Latency ($\le 800\text{ms}$) | Phase 06 / 10 | Benchmark test measuring container initialization, execution dispatch, and teardown overhead. |
| **PERF-03** | Performance | Streaming AI Latency (TTFT $\le 2,000\text{ms}$) | Phase 08 / 10 | Latency probe measuring time-to-first-token over SSE connection using Qwen2.5-Coder 7B. |
| **PERF-04** | Performance | Strict Wall-Clock Timeout & Deadlines | Phase 06 | Precision timer test verifying container soft timeout at $5.0\text{s}$ (`SIGTERM`) and hard termination at $5.5\text{s}$ (`SIGKILL`). |
| **USAB-01** | Usability | Beginner-Accessible Mental Model | Phase 04 / 10 | Qualitative evaluation with sample student programming errors verifying clarity of generated explanations. |
| **USAB-02** | Usability | Clean Visual Hierarchy & No Horizontal Scroll | Phase 04 | Responsive UI layout testing on standard 1080p and 1440p viewport dimensions. |
| **USAB-03** | Usability | Deterministic vs. AI Provenance Badges | Phase 04 | UI inspection verifying every analysis card displays either a "Deterministic" or "Generative" pill. |
| **USAB-04** | Usability | Complete UI State Transitions | Phase 04 | Frontend test verifying Idle, Loading, Success, Error, and Empty states render correctly for all panels. |
| **MAINT-01** | Maintainability | Decoupled Three-Tier Architecture | Phase 03 / 05 | Architectural review verifying frontend, API routes, and service engines maintain zero cyclic imports. |
| **MAINT-02** | Maintainability | Strict Type Safety & Pydantic Contracts | Phase 04 / 05 | CI validation running `mypy` on backend and `tsc` on frontend with zero typing errors. |
| **MAINT-03** | Maintainability | Automated Test Coverage | Phase 05 – 10 | Pytest test suite maintaining robust unit and integration test coverage across all core services. |
| **SCAL-01** | Scalability | Decoupled Execution Harness | Phase 06 | Architectural audit verifying Docker runner communicates via abstracted adapter interface. |
| **SCAL-02** | Scalability | Language-Agnostic Engine Interfaces | Phase 07 | Architectural audit verifying analyzer abstractions support plugging in alternative language linters. |
