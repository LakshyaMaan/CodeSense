# COMPLETE USER WORKFLOW & JOURNEY: CODESENSE

## 1. Journey Overview

The CodeSense user journey is structured as a frictionless, 10-step progressive workflow designed to guide Python learners and software developers from initial code composition to deep diagnostic review, patch verification, and conversational learning.

```mermaid
sequenceDiagram
    autonumber
    actor User as Developer / Student
    participant UI as CodeSense Workspace (Monaco)
    participant API as FastAPI Backend Orchestrator
    participant Static as Deterministic Tools (AST/Pylint/Radon/Bandit)
    participant Sand as Docker CPython Sandbox
    participant AI as Local LLM (Qwen2.5-Coder)
    participant DB as PostgreSQL Database

    User->>UI: 1. Opens CodeSense & Navigates to Editor
    User->>UI: 2. Enters / Pastes Python Code
    User->>UI: 3. Selects Operation (Run, Review, Debug, Explain, Quality, Test)
    UI->>API: 4. Dispatches Code & Selected Action
    API->>DB: 5. Records Submission Snapshot
    
    alt Action: Run / Execute
        API->>Sand: Execute code in isolated container
        Sand-->>API: Return stdout, stderr, execution time, exit code
    else Action: Static Review & Quality
        API->>Static: Run AST, Pylint, Radon, Bandit
        Static-->>API: Return structured metrics, linter findings, CC, MI
        API->>API: Deterministic Scoring Service calculates Quality Score Q (0-100)
        API->>AI: Pass code, deterministic findings & calculated Quality Score
        AI-->>API: Synthesize Executive Summary & Optimization Recommendations
    else Action: Debug & Repair
        API->>Sand: Execute code & capture error traceback
        Sand-->>API: Return exception traceback
        API->>AI: Diagnose error & synthesize verified patch + diff
        AI-->>API: Return explanation, corrected code & change log
    else Action: Multi-Tier Explanation
        API->>AI: Generate explanation (Beginner, Intermediate, or Advanced)
        AI-->>API: Return structured walkthrough & Big-O complexity
    else Action: Generate & Verify Tests
        API->>AI: Synthesize 5-partition Pytest test suite
        AI-->>API: Return Pytest suite
        API->>Sand: Run test suite against code in container
        Sand-->>API: Return pass/fail test results & assertion diffs
    end

    API-->>UI: 6. Render Structured Results (Reports, Diffs, Badges, Metrics)
    
    opt Step 7-8: Apply & Verify Patch Suggestion
        User->>UI: Inspects side-by-side diff & selects "Verify Patch"
        UI->>API: Dispatch syntax-validated patch suggestion to Sandbox
        API->>Sand: Re-run generated Pytest suite against suggested code
        Sand-->>API: Return test outcome transitions and observed regressions
        API-->>UI: Display verification report (reports status transitions and disclaims full correctness)
        User->>UI: "Apply to Editor"
    end

    opt Step 9: Contextual AI Assistant
        User->>UI: Queries Assistant ("Why did this test fail?")
        UI->>API: Send query with full workspace state payload
        API->>AI: Generate grounded response using code, logs, and metrics
        AI-->>UI: Stream contextual explanation to chat drawer
    end

    opt Step 10: History Review
        User->>UI: Opens History Drawer to inspect prior runs
        UI->>API: Retrieve historical submissions from DB
        API-->>UI: Populate timeline of past analyses and quality scores
    end
```

---

## 2. Step-by-Step User Journey

### Step 1: Open CodeSense
- **User Action:** The user launches the application in the browser, arriving at the CodeSense workspace.
- **System State:** The dashboard initializes cleanly, displaying an overview of recent coding sessions, a quick-action bar, and the primary coding environment entry point.
- **UX Highlights:** Fast initial render without intrusive splash animations or modal dialogs.

### Step 2: Open the Code Editor
- **User Action:** The user navigates to the core workspace view.
- **System State:** The Monaco Editor is initialized with Python syntax highlighting, line numbers, cursor position indicators, and default editor configuration (4-space indentation, dark theme).
- **UX Highlights:** Familiar, industry-standard IDE layout with a collapsible sidebar and clean diagnostic panels.

### Step 3: Submit Python Code
- **User Action:** The user types code, pastes a snippet from an external source, or selects a sample script (e.g., standard algorithmic problem, buggy script template).
- **System State:** Real-time client-side bracket matching and syntax validation occur passively without blocking the user.
- **UX Highlights:** Responsive typing feel; line count and character counters displayed in the status bar.

### Step 4: Select an Operation
- **User Action:** The user chooses an action from the primary command bar:
  1. `Run Code` (Execute in Docker)
  2. `Review Code` (Deterministic static review + AI executive summary)
  3. `Debug & Fix` (Analyze exceptions, generate patch, display diff)
  4. `Explain Code` (Beginner, Intermediate, or Advanced walkthrough)
  5. `Analyze Quality` (Radon complexity, Bandit security, 0–100 quality score)
  6. `Generate Tests` (Synthesize and execute 5-partition Pytest suite)
- **System State:** The command bar enters an active processing state, updating visual badges to indicate progress across backend stages.

### Step 5: Analyze the Code
- **System Processing:**
  1. Fast-path deterministic tools (AST, Pylint, Radon, Bandit) execute concurrently and extract structural, style, complexity, and security metrics.
  2. The **Deterministic Scoring Service** computes the composite Code Quality Score ($Q \in [0, 100]$) using the formalized mathematical formula. The LLM never invents or calculates this numerical score.
  3. If execution or test verification is requested, the code is dispatched to the containerized CPython runner under strict resource constraints.
  4. The local LLM (Qwen2.5-Coder via Ollama) receives the source code, deterministic linter findings, and the calculated quality score to synthesize natural-language executive summaries, root-cause explanations, or refactoring advice.
- **System State:** Non-blocking loading states and streaming indicators inform the user of ongoing operations.

### Step 6: Display Results
- **System Response:** The results panel surfaces structured findings organized by module tabs:
  - *Code Review:* Severity-tagged issue cards, exact line references, and an AI executive summary.
  - *Debugging:* Root-cause explanation card, traceback highlighter, and corrected code proposal.
  - *Explanation:* Comprehension tier tabs (Beginner, Intermediate, Advanced) and line-by-line annotations.
  - *Quality:* Composite 0–100 score gauge, Maintainability Index, Cyclomatic Complexity table, and Bandit security flags.
  - *Tests:* Pass/fail cards, assertion diffs, execution timing, and coverage partitions.
- **UX Highlights:** Clear separation of deterministic facts vs. generative suggestions; zero clutter.

### Step 7: Generate and Compare Corrections
- **User Action:** When reviewing debugging or optimization findings, the user toggles the "Diff View".
- **System State:** Monaco Diff Editor opens side-by-side, displaying green highlights for additions and red highlights for deletions.
- **System Response:** A structured change summary outlines each modification with technical justification.

### Step 8: Verify Corrections via Automated Testing
- **User Action:** The user clicks "Verify Correction".
- **System Processing:** The backend automatically dispatches the syntax-validated patch suggestion along with the generated Pytest suite to the Docker sandbox. Automated patch verification evaluates the corrected implementation against the defined test suite, reports whether previously failing tests pass, and identifies regressions observed within the tested cases.
- **System Response:** The verification report details test outcome transitions and observed regressions within tested cases, explicitly disclaiming that passing tests do not establish complete mathematical correctness or guarantee the absence of all possible regressions.
- **User Action:** Upon reviewing verification outcomes, the user can click "Apply Patch to Editor" to update the active workspace buffer.

### Step 9: Interact with the Context-Aware AI Assistant
- **User Action:** The user opens the side assistant drawer and asks a contextual question:
  - *"Why did the empty-input test case fail?"*
  - *"Can you explain the time complexity of the inner while loop?"*
  - *"How can I refactor this function to reduce its cyclomatic complexity below 5?"*
- **System Processing:** The assistant builds an enriched context payload (source code, linter findings, execution traceback, quality score, test outcomes) and streams a grounded, accurate response.
- **System Response:** The assistant answers with exact line references and runnable code snippets without hallucinating context.

### Step 10: Save, History Review, and Progress Tracking
- **User Action:** The user opens the "Submission History" drawer to review previous iterations of their script.
- **System Response:** A timeline displays past submissions, quality score progression, executed test ratios, and timestamps.
- **User Action:** The user can restore any prior version into the editor with a single click.

---

## 3. Error and Recovery Workflows

1. **Syntax Error During Execution:**
   - *Trigger:* User clicks `Run Code` on code containing a syntax error (e.g., missing colon).
   - *System Action:* Sandboxed compiler captures `SyntaxError`; system immediately suggests transitioning to the `Debug & Fix` module with an automated patch ready.
2. **Infinite Loop or Timeout:**
   - *Trigger:* User executes code containing an infinite loop or long-running execution (e.g., `while True: pass`).
   - *System Action:* The execution supervisor timer fires at the **5.0-second soft timeout** and issues `SIGTERM`. If the process fails to terminate within a 500ms grace period, the supervisor issues `SIGKILL` at the **5.5-second total hard deadline**. The supervisor checks Docker container inspection metadata:
     - If `State.OOMKilled == true`, the event is classified as an **Out-Of-Memory termination**.
     - If `State.OOMKilled == false` and the supervisor timer fired, the event is classified as an **Application Timeout**.
   - *User Message:* Displays: *"Execution timed out: Your code exceeded the 5.0s execution limit (terminated at 5.5s hard deadline). Check loop termination conditions."*
3. **Out-of-Memory (OOM) Termination:**
   - *Trigger:* User script consumes memory exceeding the 256MB container cgroup limit.
   - *System Action:* The Linux kernel cgroup OOM killer terminates the container process. Docker container inspection records `State.OOMKilled == true` (exit code 137).
   - *User Message:* Displays: *"Execution halted: Process exceeded the 256MB memory limit (OOMKilled). Optimize data structures or check unbounded memory allocations."*
4. **Local LLM Engine Disconnect:**
   - *Trigger:* Ollama service becomes temporarily unreachable.
   - *System Action:* Deterministic tools (AST, Pylint, Radon, Bandit, Docker execution) continue operating normally. AI cards display: *"AI synthesis temporarily offline. Deterministic findings remain fully operational."* with a retry button.
