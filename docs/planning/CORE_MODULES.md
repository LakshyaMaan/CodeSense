# CORE MODULES ARCHITECTURE & SPECIFICATION: CODESENSE

## 1. Scope and Module Architecture

CodeSense is structured strictly around **six core functional modules**. These modules define the exact boundaries of the application and operate collaboratively within an integrated workflow.

```mermaid
flowchart TD
    UserCode["User Python Source Code"] --> M1["Module 1: Intelligent Code Review"]
    UserCode --> M2["Module 2: AI-Powered Debugging"]
    UserCode --> M3["Module 3: Code Explanation & Learning"]
    UserCode --> M4["Module 4: Code Quality & Optimization"]
    UserCode --> M5["Module 5: Automated Testing & Verification"]
    
    M1 & M2 & M3 & M4 & M5 --> M6["Module 6: CodeSense AI Assistant"]
    
    subgraph Deterministic Engines
        M1Static["Python AST & Pylint"]
        M4Static["Radon & Bandit"]
        M5Run["CPython Docker Sandbox & Pytest"]
    end
    
    subgraph Generative AI Engine
        LLM["Qwen2.5-Coder via Ollama"]
    end

    M1 -.-> M1Static & LLM
    M2 -.-> M5Run & LLM
    M3 -.-> LLM
    M4 -.-> M4Static & LLM
    M5 -.-> LLM & M5Run
    M6 -.-> LLM
```

---

## 2. Module 1: Intelligent Code Review

### 2.1 Purpose
Analyze submitted Python source code to identify syntax violations, stylistic non-conformance (PEP 8), unused elements, anti-patterns, and code smells, synthesizing deterministic linter findings into a coherent, educational review report.

### 2.2 Inputs
- Raw Python source code string.
- Optional user configuration (e.g., target PEP 8 conventions).

### 2.3 Processing Logic
1. **Deterministic Static Inspection:**
   - Parse code with `ast.parse` to extract the Abstract Syntax Tree and capture syntax issues.
   - Execute `pylint` programmatically against the code buffer, collecting structured JSON issues.
   - Tag findings with category (`convention`, `refactor`, `warning`, `error`, `fatal`), exact line number, column offset, and rule code (e.g., `C0103`, `W0611`).
2. **Generative Review Synthesis:**
   - Construct a prompt containing the source code and the structured list of deterministic linter issues.
   - LLM (Qwen2.5-Coder) generates an executive summary highlighting major patterns, strengths, and prioritized refactoring opportunities.
3. **Classification:**
   - Clearly delineate between *Deterministic Findings* (provable static checks) and *AI Recommendations* (heuristic suggestions).

### 2.4 Expected Outputs
- Structured JSON report containing:
  - Executive review summary.
  - List of detected issues with severity, line/column coordinates, and remediation advice.
  - Editor gutter annotations and inline markers.

### 2.5 Dependencies
- Python AST, Pylint, Ollama (Qwen2.5-Coder), Monaco Editor annotations.

---

## 3. Module 2: AI-Powered Debugging

### 3.1 Purpose
Help users identify, understand, and repair Python programming errors, including syntax errors, runtime exceptions, and detectable logical defects, providing side-by-side patch comparisons and clear root-cause explanations.

### 3.2 Inputs
- Python source code.
- Runtime execution traceback, exit code, and container metadata from the Execution Engine (with precise distinction between runtime exception, 5.0s soft / 5.5s hard timeout, and `State.OOMKilled` out-of-memory termination).
- Optional user description of expected vs. actual behavior.

### 3.3 Processing Logic
1. **Error Categorization & Extraction:**
   - Parse traceback to extract exception type (`TypeError`, `IndexError`, `ZeroDivisionError`), error message, and the stack frame pointing to the fault line.
2. **Root-Cause Analysis:**
   - LLM investigates the code structure around the fault line to explain the conceptual reason for the failure in beginner-friendly terms.
3. **Patch Generation:**
   - LLM synthesizes a clean, minimal code correction that addresses the bug while preserving original variable names and algorithmic logic.
4. **Patch Pre-Verification (Syntax Validation):**
   - Generated code is validated via `ast.parse` to ensure it is syntactically valid before presentation, designating it as a **syntax-validated patch suggestion**. (It is not termed verified until automated test execution in Module 5).
5. **Diff Generation:**
   - Compute unified diff between original and corrected code for visual split-view rendering.

### 3.4 Expected Outputs
- Error classification and localized line reference.
- Beginner-friendly root cause explanation.
- Syntax-validated patch suggestion (Python source code validated via `ast.parse`).
- Step-by-step summary of changes made.
- Side-by-side Monaco diff representation.

### 3.5 Dependencies
- CPython Execution Runner (Docker), Python AST, Ollama (Qwen2.5-Coder), Monaco Diff Editor.

*Important Boundary:* Logical errors may require test cases or explicit user-stated expected behavior. The system explicitly disclaims the ability to detect every possible arbitrary logical bug automatically.

---

## 4. Module 3: Code Explanation and Learning

### 4.1 Purpose
Foster deep comprehension of Python code, algorithms, and data structures by providing multi-tiered, level-appropriate explanations and line-by-line pedagogical walkthroughs.

### 4.2 Inputs
- Python source code (entire script or selected snippet).
- Selected comprehension tier: `Beginner`, `Intermediate`, or `Advanced`.
- Scope selection: `Full Program`, `Function/Class`, or `Line-by-Line`.

### 4.3 Processing Logic
1. **Tier Adaptation:**
   - **Beginner Tier:** System prompt instructs the model to use real-world analogies, explain foundational programming concepts (variables, loops, conditions), and avoid obscure technical jargon.
   - **Intermediate Tier:** System prompt focuses on standard Python idioms (list comprehensions, generators, context managers), standard library functions, and maintainability.
   - **Advanced Tier:** System prompt analyzes computational complexity ($O(n)$ time and auxiliary space), memory allocations, GIL/concurrency impacts, and CPython internal considerations.
2. **Structural Decomposition:**
   - Parse functions, classes, and main blocks to generate structured section-by-section walkthroughs.
3. **Algorithmic Profiling:**
   - Evaluate algorithmic patterns (e.g., two-pointer, recursion, binary search) and summarize behavior.

### 4.4 Expected Outputs
- Structured Markdown explanation tailored to the requested comprehension tier.
- Interactive line-by-line explanation mapping code lines to narrative descriptions.
- Algorithmic complexity summary with Big-O notations and theoretical justifications.

### 4.5 Dependencies
- Python AST (for block boundaries), Ollama (Qwen2.5-Coder), Markdown renderer.

---

## 5. Module 4: Code Quality and Optimization

### 5.1 Purpose
Deliver objective, reproducible software quality analysis by calculating empirical complexity, maintainability, and security metrics, synthesized through a published mathematical scoring model.

### 5.2 Inputs
- Python source code string.

### 5.3 Processing Logic
1. **Deterministic Static Inspection Sequence:**
   - **Step 1: Metric Extraction:** Python AST, Pylint, Radon, and Bandit execute against the code buffer to generate deterministic, reproducible findings.
     - *Radon:* Compute Cyclomatic Complexity ($CC$) per function/method, Maintainability Index ($MI$), and raw metrics (LOC, SLOC, Comments, Blank lines).
     - *Bandit:* Scan for security anti-patterns (`eval`, `pickle`, `subprocess` shell injection, hardcoded secrets), recording issue severity and confidence.
     - *Pylint:* Extract Pylint Global Evaluation Rating (/10) and categorized diagnostics, noting that this rating depends on Pylint's configured global evaluation formula and enabled checks.
   - **Step 2: Deterministic Scoring Computation:** The **Deterministic Scoring Service** computes the composite Code Quality Score ($Q$) using the formalized mathematical formula below. *The LLM never calculates or invents the numerical quality score.*
   - **Step 3: Metrics & Score Ingestion:** The calculated score, individual component metrics, and structured issues are passed to the local LLM.
   - **Step 4: Generative Advice Synthesis:** The LLM generates natural-language executive summaries and prioritized, actionable refactoring recommendations.
   - **Step 5: Output Provenance Delineation:** The final report strictly separates deterministic metrics from AI-suggested optimizations.

2. **Formalized Quality Scoring Formula:**
   To guarantee absolute transparency and reproducibility, the composite **Code Quality Score ($Q \in [0, 100]$)** is computed as a weighted sum of four independently clamped component scores:

$$S_{\text{pylint}} = \text{clamp}\left(\text{Pylint Global Evaluation Rating} \times 10, \, 0, \, 100\right)$$

$$S_{\text{mi}} = \text{clamp}\left(\text{Maintainability Index}, \, 0, \, 100\right)$$

$$S_{\text{cc}} = \text{clamp}\left(100 - \text{Total Complexity Penalties}, \, 0, \, 100\right)$$

$$S_{\text{sec}} = \text{clamp}\left(100 - \text{Total Security Deductions}, \, 0, \, 100\right)$$

$$Q = 0.40 \times S_{\text{pylint}} + 0.30 \times S_{\text{mi}} + 0.15 \times S_{\text{cc}} + 0.15 \times S_{\text{sec}}$$

3. **Detailed Penalty & Deduction Rules:**
   - **Complexity Penalties ($\text{Total Complexity Penalties}$):** Evaluated for each function and method based on Radon Cyclomatic Complexity ($CC$):
     - $CC \le 5$ (Rank A - Low risk): $0$ penalty points.
     - $CC \in [6, 10]$ (Rank B - Low/moderate risk): $5$ penalty points per function.
     - $CC \in [11, 20]$ (Rank C - Moderate risk): $10$ penalty points per function.
     - $CC \in [21, 30]$ (Rank D - High risk): $20$ penalty points per function.
     - $CC \in [31, 40]$ (Rank E - Very high risk): $30$ penalty points per function.
     - $CC > 40$ (Rank F - Untestable/extreme): $40$ penalty points per function.
   - **Security Deductions ($\text{Total Security Deductions}$):** Evaluated for each detected Bandit vulnerability based on issue severity and confidence:
     - *Base Severity Deductions:* Low Severity = $10$ points; Medium Severity = $25$ points; High Severity = $50$ points.
     - *Confidence Scaling Multiplier:* High Confidence = $1.0\times$; Medium Confidence = $0.8\times$; Low Confidence = $0.5\times$.
     - $\text{Total Security Deductions} = \sum (\text{Base Severity Deduction} \times \text{Confidence Multiplier})$.

4. **Analyzer Failure and Missing Metric Handling:**
   - *No Silent Guessing:* The system will never replace missing or failed metrics with arbitrary default numbers (such as zero or 100).
   - *Syntax Error Blocking:* If code cannot be parsed due to a `SyntaxError`, AST and Radon cannot produce valid metrics. In this scenario, the Code Quality Score calculation is deferred with status `UNAVAILABLE (Syntax Error Present)` until syntax errors are resolved in Module 2.
   - *Degraded Non-Fatal Analyzer Outage:* If a single static tool fails or times out (e.g., Pylint execution error), that specific component is flagged as `UNAVAILABLE`. The composite score is clearly tagged in the UI as `DEGRADED (Partial)` and calculated by re-normalizing the weights across the remaining available components:
     $$Q_{\text{degraded}} = \frac{\sum_{i \in \text{available}} w_i S_i}{\sum_{i \in \text{available}} w_i}$$
     An explicit warning banner displays the specific failed analyzer.

5. **Refactoring & Optimization Recommendations:**
   - For any function with $CC > 10$, low $MI$, or security flags, the LLM generates specific, actionable refactoring recommendations.

### 5.4 Expected Outputs
- Overall Code Quality Score (0–100) with visual metric gauge.
- Breakdown of Maintainability Index, Cyclomatic Complexity per function, and raw LOC.
- Itemized Bandit security vulnerabilities report.
- Actionable, prioritized optimization recommendations.

### 5.5 Dependencies
- Pylint, Radon, Bandit, Python AST, Ollama (Qwen2.5-Coder for optimization suggestions).

---

## 6. Module 5: Automated Test Generation and Verification

### 6.1 Purpose
Automatically synthesize rigorous Pytest unit test suites across diverse input partitions, execute them inside the Docker sandbox, evaluate pass/fail criteria, and re-test AI-corrected code to ensure empirical patch validity.

### 6.2 Inputs
- Python source code containing functions or classes to be tested.
- Optional user-defined specifications or constraints.

### 6.3 Processing Logic
1. **Grounded Test Synthesis & Input Partitioning:**
   - The test synthesis engine must never blindly guess expected outputs. Test synthesis is strictly grounded in:
     - Function docstrings and explicit parameter documentation.
     - Python type hints and type annotations.
     - Documented examples, assert statements, or doctests.
     - Explicit user-provided constraints, expected behavior, or test specifications.
     - Transparent, documented assumptions when requirements are implicit.
   - When expected behavior is ambiguous or undocumented, user review or confirmation is strictly required:
     1. CodeSense prompts the user to clarify intended function behavior; or
     2. CodeSense explicitly presents inferred expected behavior for user review, flagging tests and assertions as `INFERRED / UNVERIFIED` until confirmed. *Inferred assertions are never presented as guaranteed ground truth.*
   - Generates five distinct test partitions:
     1. *Normal / Happy Path:* Typical valid inputs within domain constraints.
     2. *Boundary / Edge Cases:* Min/max values, $0$, $-1$, empty strings, `None`.
     3. *Invalid / Exceptional:* Type errors, out-of-range arguments, expected exceptions (`pytest.raises`).
     4. *Empty / Null Inputs:* Empty lists, empty dictionaries, zero-length strings.
     5. *Scale / Large Inputs:* Larger datasets to evaluate recursion limits and algorithm scaling.

2. **Tautological & Invalid Test Filtering:**
   - Before compiling the test suite, an AST validator inspects generated test functions to reject:
     - Tautological assertions (e.g., `assert True`, `assert x == x`, `assert len(s) == len(s)`).
     - Empty test functions lacking assertions.
     - Structurally invalid syntax or references to unimported fixtures.

3. **Sandboxed Execution & Diagnostics:**
   - Test suites execute inside the isolated Docker container (`--network none`, 256MB RAM cap, `--pids-limit 32`, non-root user).
   - Execution is governed by a **5.0-second soft timeout** (`SIGTERM`) and a **5.5-second hard total deadline** (`SIGKILL`).
   - The execution supervisor inspects Docker metadata:
     - `State.OOMKilled == true` $\rightarrow$ Classifies as Out-Of-Memory failure.
     - Supervisor timer fired and `State.OOMKilled == false` $\rightarrow$ Classifies as Test Execution Timeout.
     - Script completion $\rightarrow$ Parses Pytest XML/JSON output, reporting status (`PASSED`, `FAILED`, `ERROR`), assertion diffs, and execution timing. Stdout/stderr buffers are capped at 64 KB.

4. **Patch Verification Workflow:**
   - When an AI correction is generated in Module 2, it is treated as a **syntax-validated patch suggestion** (after passing `ast.parse` syntax checks) and must not be designated as verified until test execution completes.
   - Automated patch verification evaluates the corrected implementation against the defined test suite, reports whether previously failing tests pass, and identifies regressions observed within the tested cases.
   - The verification report documents test transitions and explicitly notes that passing tests do not establish complete mathematical correctness or guarantee the absence of all possible regressions, with conclusions strictly limited to the tested cases.

### 6.4 Expected Outputs
- Structured test suite source code formatted for Pytest, categorized by partition.
- Grounding status metadata (`Grounded in docstring`, `User-confirmed`, or `Inferred`).
- Execution report with granular test status (`PASSED`, `FAILED`, `ERROR`, `TIMEOUT`, `OOM`).
- Assertion failure details (Expected vs. Actual values).
- Patch verification summary comparing pre-fix and post-fix test results, noting observed regressions within tested cases.

### 6.5 Dependencies
- Pytest, CPython Docker Sandbox, Ollama (Qwen2.5-Coder).

*Important Caveat:* Passing AI-generated tests validates empirical behavior against specific assertions in the defined test suite, but does not constitute formal mathematical proof of total program correctness or guarantee the absence of all regressions.

---

## 7. Module 6: CodeSense AI Assistant

### 7.1 Purpose
Provide a persistent, conversational AI programming assistant that possesses real-time, context-aware insight into the user's active code, linter diagnostics, execution outputs, quality metrics, and test results.

### 7.2 Inputs
- User natural language query or instruction.
- Current active workspace context snapshot:
  - Active Python source code.
  - Latest execution stdout/stderr and exit code.
  - Deterministic static review findings (Module 1).
  - Debugging diagnostics and patch proposals (Module 2).
  - Code Quality score and breakdown (Module 4).
  - Generated test suites and pass/fail execution results (Module 5).
  - Active conversation session history (previous user and assistant messages).

### 7.3 Processing Logic
1. **Context Assembly & Prompt Grounding:**
   - Construct a structured prompt injecting the full workspace state into the LLM system context.
2. **Conversational Intent Handling:**
   - Answer code-specific queries ("Why did line 12 fail?", "Explain why cyclomatic complexity is high in `process_data`").
   - Propose alternative algorithmic approaches or idiomatic Python refactorings.
   - Provide educational explanations of computer science concepts referenced in the user's script.
3. **Guardrails & Persona Enforcement:**
   - Strictly bound the assistant's behavior to programming assistance, Python education, and software design. Politely decline out-of-scope non-technical queries.

### 7.4 Expected Outputs
- Contextual, formatted Markdown responses with syntax-highlighted code blocks.
- Actionable suggestions that can be directly applied to the editor.
- Threaded conversation history within the user session.

### 7.5 Dependencies
- Ollama (Qwen2.5-Coder), Workspace Context Store (FastAPI Session/State), PostgreSQL (for persistent chat history).
