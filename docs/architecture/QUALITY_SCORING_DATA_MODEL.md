# CODE QUALITY SCORING DATA MODEL SPECIFICATION

**Document ID:** ARCH-008  
**Project:** CodeSense — A Generative AI-Based Intelligent Code Review, Debugging and Explanation Assistant  
**Author:** Senior Software Architect, Database Architect & Backend Systems Designer  
**Status:** Approved Architectural Baseline  
**Phase:** Phase 02 — System Architecture and Database Design  
**Date:** 2026-11-25  

---

## 1. Mathematical Scoring Model Overview

CodeSense calculates a transparent, deterministic, and fully reproducible **Code Quality Score ($Q \in [0, 100]$)** synthesized from four independent static analysis dimensions:
1. **Style & Conformance (Pylint):** 40% weight ($w_{\text{pylint}} = 0.40$).
2. **Structural Maintainability (Radon MI):** 30% weight ($w_{\text{mi}} = 0.30$).
3. **Cyclomatic Complexity (Radon CC):** 15% weight ($w_{\text{cc}} = 0.15$).
4. **Static Security Risk (Bandit):** 15% weight ($w_{\text{sec}} = 0.15$).

$$\sum_{i} w_i = 0.40 + 0.30 + 0.15 + 0.15 = 1.00$$

### Non-Negotiable Scoring Invariants:
- **No LLM Interference:** The Generative AI model is strictly prohibited from inventing, calculating, or modifying the numerical quality score.
- **Component Clamping:** Every component score is clamped to $[0, 100]$ prior to composite synthesis:
  $$\text{clamp}(x, 0, 100) = \max(0, \min(100, x))$$
- **Missing Metric Transparency:** Missing or failed analyzer metrics trigger an explicit `DEGRADED (Partial)` status and proportional weight renormalization. The system will **never** guess or substitute arbitrary default numbers (e.g., assuming zero or 100 for a broken tool).

---

## 2. Formalized Mathematical Component Formulas

```mermaid
flowchart LR
    subgraph Deterministic_Analyzers["Deterministic Analyzers"]
        Pylint["Pylint Runner\nGlobal Rating (/10)"]
        RadonMI["Radon MI Engine\nMaintainability Index (0-100)"]
        RadonCC["Radon CC Engine\nCyclomatic Complexity per Func"]
        Bandit["Bandit Security Scanner\nSeverity & Confidence"]
    end

    subgraph Clamped_Components["Clamped Component Scores [0, 100]"]
        Spylint["S_pylint = clamp(Rating * 10, 0, 100)\nWeight: 40%"]
        Smi["S_mi = clamp(MI, 0, 100)\nWeight: 30%"]
        Scc["S_cc = clamp(100 - Total Penalties, 0, 100)\nWeight: 15%"]
        Ssec["S_sec = clamp(100 - Total Deductions, 0, 100)\nWeight: 15%"]
    end

    subgraph Composite_Synthesis["Composite Quality Score Synthesis"]
        Formula["Q = 0.40*S_pylint + 0.30*S_mi + 0.15*S_cc + 0.15*S_sec\nBounded Bounded to [0, 100]"]
    end

    Pylint --> Spylint
    RadonMI --> Smi
    RadonCC --> Scc
    Bandit --> Ssec

    Spylint --> Formula
    Smi --> Formula
    Scc --> Formula
    Ssec --> Formula
```

### 2.1 Pylint Component Score ($S_{\text{pylint}}$)
Derived directly from the **Pylint Global Evaluation Rating (/10)**, which reflects standard PEP 8 conventions, naming rules, unused variables, and code duplication:
$$S_{\text{pylint}} = \text{clamp}\left(\text{Pylint Global Evaluation Rating} \times 10, \, 0, \, 100\right)$$
- If Pylint outputs a rating of $8.50 / 10.00$, then $S_{\text{pylint}} = \text{clamp}(8.50 \times 10, 0, 100) = 85.00$.
- If severe linting errors cause Pylint's evaluation formula to produce a negative score (e.g., $-2.50$), clamping bounds $S_{\text{pylint}}$ safely at $0.00$.

### 2.2 Maintainability Index Component Score ($S_{\text{mi}}$)
Derived from the Radon Maintainability Index calculation, incorporating Halstead volume, cyclomatic complexity, and lines of code:
$$S_{\text{mi}} = \text{clamp}\left(\text{Maintainability Index}, \, 0, \, 100\right)$$
- Values $\ge 80$: Highly maintainable (Rank A).
- Values $60 \le MI < 80$: Moderate maintainability (Rank B).
- Values $< 60$: Poor maintainability (Rank C).

### 2.3 Cyclomatic Complexity Component Score ($S_{\text{cc}}$)
Derived from per-function McCabe Cyclomatic Complexity ($CC$). Complexity deductions are accumulated across all functions:
$$S_{\text{cc}} = \text{clamp}\left(100 - \sum_{f \in \text{functions}} \text{Penalty}(CC_f), \, 0, \, 100\right)$$

#### Table 2.1: Cyclomatic Complexity Penalty Scale
| Radon Rank | CC Range | Risk Assessment | Penalty per Function |
|---|---|---|---|
| **Rank A** | $CC \le 5$ | Simple, low-risk, easily testable | $0$ points |
| **Rank B** | $6 \le CC \le 10$ | Moderate complexity, low risk | $5$ points |
| **Rank C** | $11 \le CC \le 20$ | Complex, moderate risk | $10$ points |
| **Rank D** | $21 \le CC \le 30$ | High complexity, high risk | $20$ points |
| **Rank E** | $31 \le CC \le 40$ | Very complex, hard to test | $30$ points |
| **Rank F** | $CC > 40$ | Untestable, extreme risk | $40$ points |

*Note: For scripts containing top-level module code outside functions, the module-level cyclomatic complexity is evaluated as a single unit using the same scale.*

### 2.4 Security Component Score ($S_{\text{sec}}$)
Derived from static vulnerability detection via Bandit. Deductions are scaled by issue severity and detection confidence:
$$S_{\text{sec}} = \text{clamp}\left(100 - \sum_{v \in \text{vulnerabilities}} \left(\text{BaseDeduction}(\text{Severity}_v) \times \text{Multiplier}(\text{Confidence}_v)\right), \, 0, \, 100\right)$$

#### Table 2.2: Security Severity & Confidence Scaling
| Issue Severity | Base Deduction | Confidence Level | Confidence Multiplier | Effective Deduction |
|---|---|---|---|---|
| **Low** | $10$ points | High ($1.0\times$) | $1.0$ | $10.0$ points |
| **Low** | $10$ points | Medium ($0.8\times$) | $0.8$ | $8.0$ points |
| **Low** | $10$ points | Low ($0.5\times$) | $0.5$ | $5.0$ points |
| **Medium** | $25$ points | High ($1.0\times$) | $1.0$ | $25.0$ points |
| **Medium** | $25$ points | Medium ($0.8\times$) | $0.8$ | $20.0$ points |
| **Medium** | $25$ points | Low ($0.5\times$) | $0.5$ | $12.5$ points |
| **High** | $50$ points | High ($1.0\times$) | $1.0$ | $50.0$ points |
| **High** | $50$ points | Medium ($0.8\times$) | $0.8$ | $40.0$ points |
| **High** | $50$ points | Low ($0.5\times$) | $0.5$ | $25.0$ points |

---

## 3. Analyzer Failure & Graceful Degradation Handling

The scoring engine handles tool outages and unparseable code through strict state transitions:

```mermaid
flowchart TD
    StartCheck["Trigger Code Quality Computation"] --> SyntaxCheck{"ast.parse(code)\ncompiles cleanly?"}
    
    SyntaxCheck -- "No (SyntaxError)" --> SyntaxBlocked["Status: UNAVAILABLE (Syntax Error Present)\n- Bounded score cannot be computed\n- Blocks scoring until syntax resolved in Module 2\n- Composite Score: null\n- Warning: 'Code contains syntax errors.'"]
    
    SyntaxCheck -- "Yes" --> ToolExec["Execute Pylint, Radon, Bandit"]
    
    ToolExec --> ToolHealthCheck{"Did all 3 tools\ncomplete successfully?"}
    
    ToolHealthCheck -- "Yes" --> NormalScore["Status: CALCULATED\n- Standard formula applied\n- Weights: 0.40, 0.30, 0.15, 0.15\n- Q bounded [0, 100]"]
    
    ToolHealthCheck -- "No (Tool Failure/Timeout)" --> DegradedScore["Status: DEGRADED (Partial)\n- Identify failed tools in missing_analyzers\n- Renormalize weights across available tools\n- Q_degraded = sum(w_i * S_i) / sum(w_i)\n- Warning banner rendered in UI"]
```

### Proportional Weight Renormalization Formula
When a tool fails or times out, its weight is removed from the denominator and remaining component weights are scaled proportionally to sum exactly to $1.0$:

$$Q_{\text{degraded}} = \frac{\sum_{i \in \text{available}} w_i S_i}{\sum_{i \in \text{available}} w_i}$$

#### Example: Bandit Outage
If Bandit is unavailable, the available set is $\text{available} = \{\text{pylint}, \text{mi}, \text{cc}\}$:
- Total available weight: $W_{\text{avail}} = 0.40 + 0.30 + 0.15 = 0.85$.
- Normalized weights:
  - $w'_{\text{pylint}} = \frac{0.40}{0.85} \approx 0.4706$
  - $w'_{\text{mi}} = \frac{0.30}{0.85} \approx 0.3529$
  - $w'_{\text{cc}} = \frac{0.15}{0.85} \approx 0.1765$
- The resulting composite score is marked `status = "DEGRADED_PARTIAL"` with `missing_analyzers = ["BANDIT"]` and an explicit user-facing banner.

---

## 4. Concrete Scoring Calculation Walkthrough

### Scenario: Sample Student Python Script
A student submits an implementation of selection sort containing an unused variable and an insecure `assert` statement:
- **Pylint Global Evaluation Rating:** $8.20 / 10.00$
  $$S_{\text{pylint}} = \text{clamp}(8.20 \times 10, 0, 100) = 82.00$$
- **Maintainability Index:** $74.50$
  $$S_{\text{mi}} = \text{clamp}(74.50, 0, 100) = 74.50$$
- **Radon CC:** 1 function with $CC = 7$ (Rank B, 5 penalty points)
  $$S_{\text{cc}} = \text{clamp}(100 - 5, 0, 100) = 95.00$$
- **Bandit:** 1 Low-Severity vulnerability (`B101: assert_used`, High Confidence $1.0\times = 10\text{ points}$)
  $$S_{\text{sec}} = \text{clamp}(100 - 10, 0, 100) = 90.00$$

### Composite Score Synthesis:
$$Q = (0.40 \times 82.00) + (0.30 \times 74.50) + (0.15 \times 95.00) + (0.15 \times 90.00)$$
$$Q = 32.80 + 22.35 + 14.25 + 13.50 = 82.90$$

**Final Verified Result:** $Q = 82.90$ (Rank B: Good Quality).

---

## 5. Pydantic Domain Schema

```python
from enum import Enum
from typing import List, Optional, Dict
from pydantic import BaseModel, Field

class ScoringStatusEnum(str, Enum):
    CALCULATED = "CALCULATED"
    DEGRADED_PARTIAL = "DEGRADED_PARTIAL"
    UNAVAILABLE_SYNTAX_ERROR = "UNAVAILABLE_SYNTAX_ERROR"

class ComponentScoreDTO(BaseModel):
    score: float = Field(ge=0.0, le=100.0, description="Clamped component score [0, 100]")
    raw_metric: Optional[float] = Field(default=None, description="Raw metric value from tool")
    weight: float = Field(ge=0.0, le=1.0, description="Normalized weight applied in formula")
    weighted_contribution: float = Field(ge=0.0, le=100.0, description="Score * weight contribution")

class QualityScoreResponse(BaseModel):
    composite_score: Optional[float] = Field(default=None, ge=0.0, le=100.0, description="Final Code Quality Score Q")
    status: ScoringStatusEnum
    formula_version: str = Field(default="1.0.0")
    components: Dict[str, ComponentScoreDTO]
    missing_analyzers: List[str] = Field(default_factory=list)
    warning_banner: Optional[str] = Field(default=None)
```

---

## 6. Verification and Compliance Sign-Off

The Quality Scoring Data Model Specification satisfies all requirements for transparent, deterministic code evaluation (`FR-015`, `FR-016`, `FR-017`, `NFR-REL-01`). All scoring engine implementations in Phase 7 derive directly from this mathematical specification.