# FUNCTIONAL REQUIREMENTS SPECIFICATION: CODESENSE

## 1. Document Overview

This document specifies the complete functional requirements for the **CodeSense** platform. Each requirement is assigned a unique identifier (`FR-XXX`), categorized by operational module, prioritized according to the MoSCoW methodology (Must Have, Should Have, Could Have), and paired with concrete, verifiable acceptance criteria.

---

## 2. Requirement Priority Classification

- **Must Have (M):** Mandatory core capability required for baseline system operation.
- **Should Have (S):** Important capability that substantially enhances usability or pedagogical value.
- **Could Have (C):** Desirable capability that can be deferred if constraints dictate.

---

## 3. Core Functional Requirements

### 3.1 Workspace, Editor, and Code Management

| ID | Title & Description | Priority | Module | Acceptance Criteria |
|---|---|---|---|---|
| **FR-001** | **Python Source Code Submission & Capacity Limits**<br>The application shall allow users to input, edit, paste, or load Python source code into a browser-based Monaco code editor, distinguishing between frontend viewing capacity and backend analysis submission limits. | Must Have | Editor / Core | 1. **Frontend Editor Capacity:** Editor renders with full Python syntax highlighting, line numbers, and indentation guides for scripts up to 10,000 lines without UI freezing.<br>2. **Backend Submission Limit:** Submissions to backend analysis and execution engines are capped at 64 KB text payload and/or 1,000 lines of code.<br>3. Submissions exceeding the backend limit receive a clear, friendly error notice: *"Submission exceeds backend analysis limit (Max: 64 KB / 1,000 lines). Please trim code or analyze individual functions."*<br>4. Editor retains content across local tab navigation within the active session. |
| **FR-002** | **Code Execution in Isolated Sandbox**<br>The application shall execute submitted Python code inside an isolated, containerized CPython Docker environment upon user request under strict resource boundaries. | Must Have | Execution Engine | 1. Clicking "Run Code" dispatches source to the execution runner.<br>2. Execution takes place in an ephemeral Docker container with no network access (`--network none`), `--pids-limit 32`, non-root user (UID 1000), read-only root filesystem, and tmpfs on `/tmp` (32MB, `noexec`).<br>3. Resource caps (CPU: 0.5 core, RAM: 256MB) are strictly enforced.<br>4. Wall-clock timeout is enforced via a **5.0-second soft timeout** (`SIGTERM`) and a **5.5-second hard total deadline** (`SIGKILL`). |
| **FR-003** | **Execution Output & Error Display**<br>The application shall capture and display standard output (`stdout`), standard error (`stderr`), execution duration, and exit codes. | Must Have | Execution Engine | 1. Successful execution displays formatted terminal stdout.<br>2. Runtime exceptions display raw stderr stack traces.<br>3. Stdout and stderr streams are capped at 64 KB to prevent buffer overflow and browser freeze.<br>4. Execution wall-clock time is reported in milliseconds.<br>5. Timeouts or memory limit exceptions trigger clear, friendly system error notices. |
| **FR-004** | **Side-by-Side Diff Comparison**<br>The application shall provide a visual split or inline diff viewer comparing the user's original source code with AI-generated or optimized code. | Must Have | UI / Editor | 1. Insertions, deletions, and modifications are highlighted using standard green/red diff styling.<br>2. User can select "Apply Correction" to replace the editor buffer with the corrected code.<br>3. User can reject or dismiss the diff at any time. |
| **FR-005** | **Analysis & Submission History**<br>The application shall persist previous code submissions, analysis results, quality scores, and execution logs in a PostgreSQL database. | Must Have | Storage / History | 1. Each submission generates a unique record with timestamp and code snapshot.<br>2. User can browse, search, and reload prior submissions from a history drawer.<br>3. Reloading a historical record repopulates the editor and associated diagnostic panels. |

---

### 3.2 Module 1: Intelligent Code Review

| ID | Title & Description | Priority | Module | Acceptance Criteria |
|---|---|---|---|---|
| **FR-006** | **Deterministic Static Code Review**<br>The application shall inspect submitted Python code using Python AST and Pylint to identify syntax errors, PEP 8 style issues, unused imports/variables, and conventions. | Must Have | Mod 1: Review | 1. Code is parsed into Python AST; syntax errors are captured with exact line and column numbers.<br>2. Pylint runs in headless mode and outputs structured diagnostic findings.<br>3. Issues are categorized by severity: `Fatal`, `Error`, `Warning`, `Convention`, `Refactor`. |
| **FR-007** | **AI-Generated Review Executive Summary**<br>The application shall synthesize deterministic static analysis findings into a natural-language executive code review summary using Generative AI. | Must Have | Mod 1: Review | 1. LLM receives structured findings and source code.<br>2. Generates an executive summary describing the general health of the code, top strengths, and key areas for refactoring.<br>3. Review output clearly differentiates between deterministic linter findings and generative recommendations. |
| **FR-008** | **In-Editor Issue Localization & Badging**<br>The application shall decorate the code editor gutter and lines with clickable visual markers corresponding to detected review issues. | Should Have | Mod 1: Review | 1. Clicking an issue marker scrolls the editor to the offending line.<br>2. Tooltip or card displays issue message, severity badge, rule code (e.g., `W0611: unused-import`), and recommended remediation. |

---

### 3.3 Module 2: AI-Powered Debugging

| ID | Title & Description | Priority | Module | Acceptance Criteria |
|---|---|---|---|---|
| **FR-009** | **Automated Bug & Exception Diagnosis**<br>The application shall analyze runtime exceptions, syntax errors, and detectable logical anomalies to deduce the underlying root cause. | Must Have | Mod 2: Debugging | 1. Parser extracts exception type (e.g., `IndexError`, `TypeError`), traceback stack, and offending code snippet.<br>2. Diagnostic engine correlates error with code context.<br>3. System produces a beginner-accessible explanation of why the Python interpreter raised the error. |
| **FR-010** | **Automated Patch & Correction Generation**<br>The application shall synthesize syntactically valid corrected Python code that fixes the diagnosed error while preserving program intent. | Must Have | Mod 2: Debugging | 1. Generative AI produces complete corrected source code.<br>2. Patch compiles cleanly through AST validation prior to presentation.<br>3. System provides a point-by-point natural language explanation of every change made. |
| **FR-011** | **Logical Error Detection Guidance**<br>The application shall evaluate code for common algorithmic and logical flaws (e.g., infinite recursion, unreachable code, flawed conditionals) using heuristic analysis and user-provided inputs. | Should Have | Mod 2: Debugging | 1. System clearly labels logical error findings as *Heuristic / Probabilistic*.<br>2. Prompt allows user to specify expected vs actual behavior when diagnosing logic bugs.<br>3. System disclaims that automated detection of all arbitrary logical bugs is undecidable. |

---

### 3.4 Module 3: Code Explanation and Learning

| ID | Title & Description | Priority | Module | Acceptance Criteria |
|---|---|---|---|---|
| **FR-012** | **Multi-Tiered Code Explanation**<br>The application shall generate comprehensive explanations of submitted code across three selectable comprehension levels: Beginner, Intermediate, and Advanced. | Must Have | Mod 3: Explanation | 1. User can toggle between Beginner, Intermediate, and Advanced tabs.<br>2. **Beginner:** Employs conversational analogies, defines basic terms, avoids cryptic jargon.<br>3. **Intermediate:** Highlights Python standard library idioms, data structure choices, and clean code principles.<br>4. **Advanced:** Explores computational complexity ($O(n)$ time/space), memory footprint, and CPython runtime details. |
| **FR-013** | **Line-by-Line & Function-Level Walkthrough**<br>The application shall provide structured step-by-step walkthroughs detailing the purpose and mechanics of individual functions, classes, and code blocks. | Must Have | Mod 3: Explanation | 1. User can highlight a specific code segment or select "Explain Line-by-Line".<br>2. System returns structured explanations mapped to corresponding line ranges.<br>3. Clicking an explanation step visually highlights the target line in the editor. |
| **FR-014** | **Algorithmic Complexity Profiling**<br>The application shall estimate the asymptotic time and space complexity ($O(n)$, $O(n^2)$, etc.) of detected algorithms with supporting technical justifications. | Should Have | Mod 3: Explanation | 1. Model evaluates loops, recursion, and data structures to propose Big-O time and auxiliary space complexity.<br>2. Provides plain-text justification (e.g., "Nested loop over input array yields $O(n^2)$"). |

---

### 3.5 Module 4: Code Quality and Optimization

| ID | Title & Description | Priority | Module | Acceptance Criteria |
|---|---|---|---|---|
| **FR-015** | **Deterministic Complexity & Maintainability Metrics**<br>The application shall compute Cyclomatic Complexity (McCabe), Maintainability Index (MI), and Halstead metrics using Radon. | Must Have | Mod 4: Quality | 1. Radon analyzes code functions and modules.<br>2. Returns exact Cyclomatic Complexity integer per function ($A$ through $F$ rating).<br>3. Computes Maintainability Index score (0–100 scale).<br>4. Reports raw metrics: LOC, SLOC, Comment count, Blank lines. |
| **FR-016** | **Static Security Vulnerability Scanning**<br>The application shall scan submitted Python code using Bandit to identify static security vulnerabilities and dangerous coding patterns. | Must Have | Mod 4: Quality | 1. Bandit executes against user code and returns structured JSON findings.<br>2. Identifies security issues (e.g., `B301: pickle`, `B602: subprocess_popen_with_shell_equals_true`, `B101: assert_used`).<br>3. Reports issue severity (Low, Medium, High) and confidence (Low, Medium, High). |
| **FR-017** | **Transparent Composite Code Quality Scoring**<br>The application shall calculate a single, transparent Code Quality Score ($Q \in [0, 100]$) using a published deterministic mathematical formula with clamped component scores, strictly prohibiting arbitrary LLM-generated scores. | Must Have | Mod 4: Quality | 1. Component scores are bounded to $[0, 100]$:<br>   - $S_{\text{pylint}} = \text{clamp}(\text{Pylint Global Evaluation Rating} \times 10, 0, 100)$ (derived from Pylint's configured global evaluation formula and enabled checks)<br>   - $S_{\text{mi}} = \text{clamp}(MI, 0, 100)$<br>   - $S_{\text{cc}} = \text{clamp}(100 - \text{penalties}, 0, 100)$<br>   - $S_{\text{sec}} = \text{clamp}(100 - \text{deductions}, 0, 100)$<br>2. Composite formula: $Q = 0.40 S_{\text{pylint}} + 0.30 S_{\text{mi}} + 0.15 S_{\text{cc}} + 0.15 S_{\text{sec}}$.<br>3. Complexity penalties are deducted per function ($CC > 5$: Rank B: 5, C: 10, D: 20, E: 30, F: 40); security deductions scaled by severity and confidence.<br>4. Missing metric handling: if an analyzer fails, its score is marked `UNAVAILABLE`, the composite score is tagged `DEGRADED (Partial)` and normalized across available components, never silently replaced with arbitrary numbers. |
| **FR-018** | **Actionable Optimization Recommendations**<br>The application shall offer concrete refactoring recommendations to improve readability, reduce complexity, and eliminate security flaws. | Should Have | Mod 4: Quality | 1. High-complexity functions ($CC > 10$) trigger specific refactoring suggestions (e.g., extract helper function).<br>2. Security violations trigger direct remediation advice (e.g., replacing `eval` with `ast.literal_eval`). |

---

### 3.6 Module 5: Automated Test Generation and Verification

| ID | Title & Description | Priority | Module | Acceptance Criteria |
|---|---|---|---|---|
| **FR-019** | **Multi-Partition Grounded Test Suite Synthesis**<br>The application shall generate comprehensive Pytest unit test suites utilizing Generative AI across five distinct input partitions, grounded in docstrings, Python type hints, documented examples, and user-provided constraints, with automated tautology filtering. | Must Have | Mod 5: Testing | 1. Test synthesis is strictly grounded in function docstrings, Python type hints, documented examples, and user-provided constraints.<br>2. When expected behavior is ambiguous or undocumented, the system requires user review or confirmation (prompting user to clarify or presenting inferred assertions explicitly for user review, flagging them as `INFERRED / UNVERIFIED`).<br>3. Synthesizes 5 partitions: Normal, Boundary, Invalid, Empty, and Large-scale.<br>4. AST validator filters out tautological assertions (e.g., `assert True`, `assert x == x`) and empty test functions.<br>5. Each test case includes docstrings, descriptive test function names, and standard `assert` statements. |
| **FR-020** | **Isolated Test Suite Execution**<br>The application shall execute generated Pytest test suites against user code inside the isolated Docker sandbox and parse test outcomes. | Must Have | Mod 5: Testing | 1. Test runner mounts code and generated test file into ephemeral sandbox.<br>2. Runs `pytest --junitxml` or JSON output reporter.<br>3. Captures individual test status: `PASSED`, `FAILED`, `ERROR`, or `TIMEOUT`.<br>4. Displays expected vs actual values for failed assertions. |
| **FR-021** | **Automated Patch Verification**<br>The application shall evaluate syntax-validated patch suggestions against defined Pytest test suites, reporting whether previously failing tests pass and identifying regressions observed within the tested cases. | Must Have | Mod 5: Testing | 1. AI-generated code is designated as a *syntax-validated patch suggestion* after `ast.parse` validation; it is not called verified until test execution completes.<br>2. When triggered, the system executes the applicable test suite against the suggested code inside the isolated Docker sandbox.<br>3. Verification report documents whether previously failing tests pass and details any observed regressions within the tested cases.<br>4. System UI explicitly disclaims that passing tests do not establish complete mathematical correctness or guarantee the absence of all possible regressions, with findings strictly bounded to the defined test suite. |

---

### 3.7 Module 6: CodeSense AI Assistant

| ID | Title & Description | Priority | Module | Acceptance Criteria |
|---|---|---|---|---|
| **FR-022** | **Context-Aware Conversational Assistant**<br>The application shall provide a real-time conversational chat assistant that automatically maintains awareness of the user's active code and analysis state. | Must Have | Mod 6: Assistant | 1. Assistant payload includes active source code, latest linter diagnostics, execution output, quality scores, and test results.<br>2. User can ask natural language questions without manually pasting code or error logs.<br>3. Assistant maintains conversational memory across the active session. |
| **FR-023** | **Interactive Code & Analysis Clarification**<br>The assistant shall answer specific questions regarding line modifications, algorithm mechanics, quality penalties, and test failures. | Must Have | Mod 6: Assistant | 1. Responds accurately to queries such as "Why did you change line 14?", "How can I reduce the cyclomatic complexity of this function?", or "Why did the empty-input test case fail?".<br>2. Assistant outputs code snippets with syntax highlighting and clear Markdown formatting. |
| **FR-024** | **Restricted Pedagogical Scope Enforcement**<br>The assistant shall politely decline queries unrelated to programming, computer science, Python development, or the submitted code. | Must Have | Mod 6: Assistant | 1. System prompt strictly constrains assistant persona to programming assistance.<br>2. Out-of-scope inquiries (e.g., general chat, non-technical queries) receive polite redirection to programming topics. |

---

### 3.8 Resilience, Error Handling, and System Integrity

| ID | Title & Description | Priority | Module | Acceptance Criteria |
|---|---|---|---|---|
| **FR-025** | **Graceful Handling of AI Service Outages**<br>The application shall handle local LLM service (Ollama) disconnects, timeouts, or invalid JSON responses gracefully without crashing the UI or blocking deterministic tools. | Must Have | Core / Backend | 1. If Ollama is offline or times out, deterministic static review, complexity analysis, and Docker execution continue to operate normally.<br>2. User receives an informative UI alert stating AI features are temporarily unavailable with retry options. |
| **FR-026** | **AI Response Schema Validation**<br>The application shall parse and validate all LLM-generated JSON outputs against strict Pydantic schemas before rendering to the frontend. | Must Have | Backend / AI | 1. Malformed or hallucinated JSON triggers automatic retries or fallback to sanitized text formatting.<br>2. Invalid code blocks within AI responses do not execute or corrupt frontend state. |
| **FR-027** | **Execution Sandbox Crash, OOM & Timeout Handling**<br>The application shall accurately distinguish between Out-Of-Memory (OOM) termination, execution timeouts, and other container crashes using container metadata and supervisor state, returning clear diagnostic messages. | Must Have | Execution Engine | 1. System inspects Docker container metadata (`State.OOMKilled`) and supervisor timeout state.<br>2. If `State.OOMKilled == true` (exit code 137), system returns: *"Execution halted: Process exceeded the 256MB memory limit (OOMKilled)."*<br>3. If supervisor timer fired and `State.OOMKilled == false`, system returns: *"Execution timed out: Exceeded 5.0s execution limit (terminated at 5.5s hard deadline)."*<br>4. Exit code 137 is never solely classified as an OOM event without inspecting `State.OOMKilled`. |
