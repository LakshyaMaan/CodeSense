# PROJECT OBJECTIVES: CODESENSE

## 1. Primary Project Objectives

CodeSense is designed around thirteen concrete, measurable objectives that govern the functional capabilities and technical quality of the system.

```mermaid
flowchart TD
    subgraph Core Engine
        OBJ1["1. Intelligent Code Review"]
        OBJ2["2. Defect & Bug Detection"]
        OBJ3["3. Accessible Error Explanation"]
        OBJ4["4. Corrected Code Generation"]
        OBJ5["5. Multi-Tier Code Explanation"]
    end
    subgraph Measurement & Security
        OBJ6["6. Quality & Complexity Metrics"]
        OBJ7["7. Static Security Analysis"]
    end
    subgraph Execution & Verification
        OBJ8["8. Automated Test Generation"]
        OBJ9["9. Isolated CPython Execution"]
        OBJ10["10. Automated Patch Verification"]
    end
    subgraph Context & Reliability
        OBJ11["11. Context-Aware AI Assistant"]
        OBJ12["12. Audit Trail & History"]
        OBJ13["13. Structured Empirical Evaluation"]
    end

    OBJ1 --> OBJ6
    OBJ2 --> OBJ3 --> OBJ4
    OBJ4 --> OBJ10
    OBJ8 --> OBJ9 --> OBJ10
    OBJ6 & OBJ7 & OBJ9 & OBJ10 --> OBJ11
    OBJ11 --> OBJ12
    OBJ10 & OBJ12 --> OBJ13
```

---

## 2. Detailed Objective Specifications

### Objective 1: Develop an Intelligent Python Code-Review System
- **Specification:** Implement a multi-stage review engine that evaluates user-submitted Python code using deterministic static linters (Python AST, Pylint) coupled with Generative AI synthesis.
- **Target Capability:** Detect style violations, naming convention irregularities, unused imports, dead variables, unnecessary nesting, and code duplications with exact line-number localization.
- **Deliverable:** Structured review report containing categorized findings and an AI-generated natural language executive summary.

### Objective 2: Identify Syntax, Runtime, and Logical Programming Problems
- **Specification:** Establish diagnostic mechanisms capable of capturing compile-time syntax errors, anticipating runtime exceptions (e.g., `ZeroDivisionError`, `TypeError`, `KeyError`), and identifying common logical flaws (e.g., incorrect base cases, off-by-one boundary conditions).
- **Target Capability:** Differentiate cleanly between syntax/runtime failures (provable via execution or AST) and algorithmic/logical anomalies (heuristic or test-dependent).

### Objective 3: Explain Programming Errors in Understandable Language
- **Specification:** Convert cryptic Python tracebacks, compiler error messages, and static linter warnings into clear, jargon-free explanations tailored to beginner comprehension.
- **Target Capability:** Explain *what* happened, *why* it occurred in terms of Python semantics, and *how* the developer can conceptually resolve it.

### Objective 4: Generate Corrected Python Code Suggestions
- **Specification:** Provide concrete, syntactically valid replacement code that repairs identified errors while preserving the user's original logic, intent, and stylistic structure.
- **Target Capability:** Generate clean patches accompanied by side-by-side diffs and detailed annotations explaining every line modified.

### Objective 5: Provide Multi-Tiered Code Explanations
- **Specification:** Implement an adaptive explanation generator providing three distinct comprehension tiers:
  - **Beginner:** Emphasizes fundamental programming concepts, plain-English analogies, and step-by-step logic.
  - **Intermediate:** Focuses on standard Python idioms, standard library conventions, data structure trade-offs, and clean-code principles.
  - **Advanced:** Explores computational complexity ($O(n)$ time/space), memory footprint, CPython internals, and concurrency considerations.

### Objective 6: Analyze Code Readability, Maintainability, and Complexity
- **Specification:** Calculate empirical, non-arbitrary software metrics using Radon and AST inspection.
- **Target Capability:** Compute Cyclomatic Complexity (McCabe), Maintainability Index (MI), Halstead metrics, and lines of code metrics (LOC, SLOC, Comment Ratio), synthesizing them into a transparent 0–100 Code Quality Score.

### Objective 7: Identify Potential Security Issues in Submitted Code
- **Specification:** Integrate static security analysis using Bandit to detect dangerous Python patterns.
- **Target Capability:** Identify unsafe deserialization (`pickle`), shell injection risks (`subprocess` with `shell=True`), dynamic code execution (`eval`, `exec`), and hardcoded credentials.

### Objective 8: Generate Automated Test Cases Using Generative AI
- **Specification:** Synthesize structured Pytest test suites covering five distinct, grounded test partitions:
  1. *Normal / Happy Path:* Standard valid inputs within domain constraints.
  2. *Boundary / Edge Cases:* Min/max values, $0$, $-1$, empty strings, `None`.
  3. *Invalid / Exceptional Inputs:* Type mismatches, out-of-range values, expected exceptions (`pytest.raises`).
  4. *Empty / Null Inputs:* Empty lists, empty dictionaries, zero-length strings, `None`.
  5. *Scale / Large Inputs:* Larger datasets evaluating recursion depth and algorithmic performance scaling.
- **Target Capability:** Output self-contained, executable test functions complete with explicit assertions, docstrings, and automated filtering of tautological assertions (`assert True`, `assert x == x`). Ground test synthesis strictly in docstrings, Python type hints, documented examples, and user-provided constraints. When expected behavior is ambiguous, require user review or confirmation (prompting the user to clarify intended behavior or explicitly labeling inferred expected behavior as `INFERRED / UNVERIFIED` until confirmed).

### Objective 9: Execute Python Programs Inside an Isolated Environment
- **Specification:** Run user code and test suites inside isolated, ephemeral Docker containers utilizing the standard CPython interpreter.
- **Target Capability:** Enforce strict, testable sandbox security controls: non-root execution (UID 1000:1000), dropped Linux capabilities (`--cap-drop ALL`), read-only root filesystem (`--read-only`), restricted temporary filesystem (tmpfs at `/tmp` max 32MB, `noexec,nosuid,nodev`), process limit (`--pids-limit 32`), network isolation (`--network none`), restricted memory (256MB cgroup limit), CPU quota (0.5 CPU core), stdout/stderr caps (64 KB each), and a two-stage execution timeout: **5.0-second soft timeout** (`SIGTERM`), **500ms termination grace period**, and **5.5-second absolute hard deadline** (`SIGKILL`). Accurately classify termination via Docker metadata (`State.OOMKilled`) vs supervisor timeout. Document residual security limitations without claiming mathematical proof of escape immunity.

### Objective 10: Verify AI-Generated Corrections Through Automated Testing
- **Specification:** Automated patch verification evaluates the corrected implementation against the defined test suite, reports whether previously failing tests pass, and identifies regressions observed within the tested cases.
- **Target Capability:** Re-execute the applicable Pytest suite against AI-generated code (initially treated as a *syntax-validated patch suggestion* after `ast.parse` validation). A patch is not designated as verified until the test suite has actually been executed. Explicitly state that passing tests do not establish complete mathematical correctness or guarantee the absence of all regressions, and results are strictly limited to the tested cases.

### Objective 11: Develop a Context-Aware Conversational AI Assistant
- **Specification:** Provide a dedicated conversational assistant grounded in the developer's current workspace state.
- **Target Capability:** Provide real-time answers referencing the active source code, linter diagnostics, execution outputs, quality metrics, and test results without requiring manual copy-pasting by the user.

### Objective 12: Maintain a Complete Audit History of Submissions and Analyses
- **Specification:** Persist historical records of submitted code snippets, analysis runs, detected bugs, quality scores, generated tests, and conversation sessions in a PostgreSQL relational schema.
- **Target Capability:** Allow users to track their learning progress, compare code evolution over time, and revisit previous diagnostic reports.

### Objective 13: Evaluate System Performance and Reliability with Structured Test Suites
- **Specification:** Formulate a benchmark suite of standard Python programs (ranging from basic syntax errors to complex algorithmic bugs) to evaluate system accuracy, prompt consistency, and execution latency.
- **Target Capability:** Document empirical performance baselines, model inference times, static tool runtimes, and correction success rates across standard benchmarks.

---

## 3. Supporting Objectives

1. **Deterministic-AI Boundary Separation:** Clearly label all findings in the UI and data models as either *Deterministic* (provable, tool-derived) or *Generative* (model-suggested, probabilistic).
2. **Transparent Scoring Algorithm:** Publish and implement a fully deterministic mathematical formula for the Code Quality Score (0–100) to ensure predictable, reproducible results.
3. **Resilience & Graceful Degradation:** Ensure that a failure in the local LLM inference engine or Docker daemon does not crash the web interface or prevent static analysis from completing.

---

## 4. Expected Outcomes

| Objective Category | Deliverable / Expected Outcome | Verification Metric |
|---|---|---|
| **Analysis & Review** | Structured JSON report + UI review cards with line-specific highlights | 100% of Pylint/Bandit issues localized to exact line numbers. |
| **Debugging & Patches** | Side-by-side Monaco diff viewer showing original vs corrected code | Generated patch compiles and passes isolated syntax validation. |
| **Education & Learning** | Tabbed explanation panel toggling Beginner, Intermediate, and Advanced tiers | Multi-tier explanations generated without technical jargon in Beginner mode. |
| **Quality & Security** | Visual score gauge (0–100) + breakdown of Radon & Bandit metrics | Mathematical score matches formula calculation exactly. |
| **Testing & Sandboxing** | Ephemeral Docker execution runner returning stdout, stderr, and Pytest XML | Configured isolation controls verified by defined security test suite; 5.0s soft / 5.5s hard timeout enforced. |
| **Conversational Context** | Sidebar chat interface with full context injection payload | Assistant correctly identifies line numbers and variables from active code. |
| **History & Tracking** | Persistent project submission logs queryable by session and timestamp | Submissions and analysis records reliably stored in database. |
