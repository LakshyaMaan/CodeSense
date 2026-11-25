# PROJECT SCOPE AND BOUNDARIES: CODESENSE

## 1. Scope Overview

CodeSense is an intelligent, specialized developer workbench engineered specifically for Python code analysis, review, debugging, explanation, quality evaluation, automated testing, and conversational guidance. Establishing explicit functional boundaries is vital to ensure that the project remains achievable, secure, and focused on its core educational and developer-assistance mission.

---

## 2. In-Scope Capabilities (Initial Project Baseline)

The following features and capabilities are formally included in the initial release of CodeSense:

### 2.1 Language and Runtime
- **Python 3.10+ Source Code Support:** Dedicated analysis, execution, and review for standard Python syntax.
- **Single-File and Structured Multi-Function Scripts:** Complete support for typical student and developer scripts, functions, classes, and algorithms.

### 2.2 Core Modules & Workflows
- **Code Editing:** Browser-based code editing via Monaco Editor with Python syntax highlighting, line numbers, error markers, and code folding.
- **Isolated Code Execution:** Ephemeral execution of user-submitted Python code inside a secure, resource-limited Docker container utilizing the official standard CPython runtime.
- **Intelligent Code Review (Module 1):** Static inspection of syntax, style (PEP 8), unused variables/imports, and complex anti-patterns via Python AST and Pylint, summarized with an AI-generated natural language report.
- **AI-Powered Debugging (Module 2):** Automated analysis of compile-time syntax errors and runtime tracebacks, root-cause diagnosis, side-by-side diff generation, and syntax-validated patch suggestions (validated via `ast.parse`).
- **Code Explanation & Learning (Module 3):** Line-by-line, function-level, and algorithmic explanations categorized into three selectable comprehension tiers (Beginner, Intermediate, Advanced).
- **Code Quality & Optimization (Module 4):** Objective complexity profiling (Radon Cyclomatic Complexity, Maintainability Index), security vulnerability scanning (Bandit), and a deterministic 0–100 Code Quality Score.
- **Automated Test Generation & Verification (Module 5):** Generation of grounded Pytest unit test suites covering all five partitions (Normal, Boundary, Invalid, Empty, Large), executed in the Docker sandbox to evaluate syntax-validated patch suggestions, report test status transitions, and identify observed regressions within tested cases (disclaiming complete mathematical correctness).
- **Context-Aware AI Assistant (Module 6):** Conversational chat interface grounded in the active editor code, static analysis diagnostics, execution logs, quality scores, and test results.
- **Code Comparison & Diffing:** Visual side-by-side comparison illustrating exactly what changes were recommended and why.
- **Analysis History & Persistence:** Relational database storage of user submissions, execution logs, quality scores, and chat sessions.

---

## 3. Out-of-Scope Capabilities (Explicit Exclusions)

To avoid feature creep and unmaintainable complexity, the following features are **explicitly excluded** from the initial release:

1. **Multi-Language Support (No Java, C++, JavaScript, Go, Rust, etc.):** The initial platform is exclusively optimized for Python. Multi-language engines introduce disparate AST structures, compilers, and linters that dilute focus.
2. **Developing a Custom Python Interpreter or Compiler:** CodeSense will not attempt to write an interpreter or parser from scratch. It relies strictly on the official, battle-tested standard CPython interpreter.
3. **Autonomous Full-Repository Code Modification:** The platform does not autonomously traverse Git repositories, open pull requests, or alter external file systems. It evaluates code explicitly submitted within the editor.
4. **Enterprise CI/CD Pipeline Replacement:** CodeSense is a developer workspace and learning assistant, not a distributed CI/CD runner (such as Jenkins, GitHub Actions, or GitLab CI).
5. **General-Purpose Unconstrained Conversational Chatbot:** The AI assistant will not engage in open-ended conversations regarding unrelated topics (e.g., history, creative writing, general knowledge). Its prompt boundaries strictly restrict responses to programming, Python code analysis, and computer science concepts.
6. **Unrestricted / Native Host Code Execution:** CodeSense will never execute user code directly on the host operating system or server environment.
7. **Unlimited Autonomous Debugging Loops:** The system will not trigger uncontrolled multi-step self-healing loops that query LLMs infinitely until code passes. Debugging is user-driven and bounded to single-iteration patch verifications.
8. **Third-Party Platform Bloat:** Integrations with Jira, Slack, Trello, Discord, or enterprise ticketing systems are strictly excluded from the initial release.

---

## 4. Crucial Technical Distinction: Execution vs. Intelligence

> [!IMPORTANT]
> **CodeSense does NOT build a custom Python interpreter.**
> 
> CodeSense utilizes the official, battle-tested **CPython** runtime executing within an isolated, strictly monitored **Docker Linux container**. 
> 
> The core technical and intellectual contribution of CodeSense lies in the **orchestration layer built around execution**:
> - Deterministic extraction of AST structures, linter diagnostics, cyclomatic complexity, and security vulnerabilities.
> - Translation of raw execution tracebacks and linter errors into pedagogically structured natural language explanations.
> - Synthesis of verified code patches, automated test case generation, and continuous patch verification.
> - Grounding a conversational coding assistant in deep, real-time workspace context.

---

## 5. Technical Limitations & Operational Constraints

1. **Code Size and Submission Limits:**
   - **Frontend Monaco Editor Capacity:** Supports viewing and interactive editing for scripts up to **10,000 lines** without UI freezing.
   - **Backend Submission Payload Limit:** Automated analysis, linting, quality scoring, and container execution strictly enforce a payload limit of **64 KB** and/or **1,000 lines of code**. Submissions exceeding this threshold are rejected with HTTP 413 and a clear prompt to analyze modular functions.
2. **Standard Library vs. Third-Party Dependencies:**
   - In the initial release, execution and analysis are optimized for Python standard library modules and common educational packages (e.g., `math`, `random`, `collections`, `itertools`, `re`, `json`, `sys`, `time`).
   - Arbitrary `pip install` commands at runtime within user submissions are restricted to preserve sandbox performance and security.
3. **Deterministic vs. Heuristic Boundaries:**
   - Static analysis tools (AST, Pylint, Radon, Bandit) provide deterministic, reproducible facts and quantitative metrics.
   - Generative AI suggestions (Qwen2.5-Coder) provide heuristic guidance. Heuristic suggestions can occasionally misinterpret developer intent or suggest sub-optimal logic. Therefore, user review and automated test verification are required. The LLM never invents or alters numerical quality scores.
4. **Execution Sandboxing & Resource Constraints:**
   - Wall-clock timeout: **5.0-second soft timeout** (`SIGTERM`), followed by a 500ms grace period leading to a **5.5-second hard total deadline** (`SIGKILL`).
   - Maximum memory allocation per container: **256 MB** cgroup limit (with kernel `OOMKilled` inspection).
   - Maximum CPU quota: **50% of 1 core (0.5 CPU)**.
   - Maximum process count: `--pids-limit 32` (mitigates fork bombs).
   - Maximum output buffer: `stdout` and `stderr` streams capped at **64 KB** each.
   - Network access inside execution containers: **Completely disabled (`--network none`)**.
   - Persistent disk writes inside execution containers: **Disabled (read-only root filesystem with ephemeral memory-backed `/tmp` mounted with `noexec,nosuid,nodev`, capped at 32MB)**.
   - Non-root user execution: Enforced under unprivileged UID `1000:1000` with all Linux capabilities dropped (`--cap-drop ALL`).
5. **Local Hardware Constraints for Generative AI:**
   - Local inference with Qwen2.5-Coder via Ollama requires sufficient host RAM/VRAM. Quantized 7B/14B parameter models are the intended deployment targets.

---

## 6. Architecture Decision Required for Phase 2 (ADR-01)

- **Deployment & User Model Decision:** An unresolved architectural decision must be formally evaluated and resolved during Phase 2 (System Architecture and Database Design):
  - *Option A (Single-User Local Application):* Running on `localhost` without authentication, using local session state and local PostgreSQL storage.
  - *Option B (Multi-User Hosted Web Application):* Requiring user registration, authentication (JWT/OAuth), password hashing, session management, and tenant-isolated PostgreSQL tables.
- **Database Consistency:** In accordance with FR-005, PostgreSQL is maintained across both options (no SQLite substitution).
- **Evaluation Trade-offs:** Phase 2 task `P2-07` will formally analyze implications across:
  1. Authentication overhead and credential management.
  2. Database structure and multi-tenant schema isolation.
  3. User and session state lifecycle.
  4. Data ownership and isolation boundaries.
  5. Access control and API security.
  6. Deployment and operational complexity.
- *Strict Boundary:* Authentication mechanisms (JWT, OAuth) are NOT implemented in Phase 1 and must be formally designed in Phase 2 before implementation.

---

## 7. Future Roadmap Possibilities (Post-Phase 10)

These capabilities are recognized as valuable long-term enhancements to be evaluated strictly after all initial ten phases are successfully implemented, benchmarked, and verified:
- Support for additional programming languages (e.g., Java, C++, TypeScript, Go).
- Multi-file Python project navigation and virtual file tree exploration.
- Retrieval-Augmented Generation (RAG) indexing official Python PEPs and Python 3.12+ documentation.
- Multi-agent iterative self-healing pipelines orchestrated via LangGraph.
- Exportable PDF/HTML diagnostic code quality and security audit reports.
