from dataclasses import dataclass, field
from decimal import Decimal
from typing import Optional, List, Dict, Any


@dataclass
class FindingItem:
    analyzer_name: str  # 'AST', 'PYLINT', 'RADON', 'BANDIT'
    finding_code: str
    severity: str  # 'INFO', 'LOW', 'MEDIUM', 'HIGH', 'CRITICAL'
    category: str  # 'SYNTAX', 'STYLE', 'COMPLEXITY', 'SECURITY', 'MAINTAINABILITY'
    message: str
    line_start: int
    line_end: int
    col_start: Optional[int] = None
    col_end: Optional[int] = None
    snippet: Optional[str] = None
    raw_metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class FunctionComplexity:
    name: str
    complexity: int
    rank: str  # 'A', 'B', 'C', 'D', 'E', 'F'
    line_start: int
    line_end: int
    penalty: int = 0


@dataclass
class RadonMetrics:
    cyclomatic_complexity: float
    max_complexity: int
    max_rank: str
    maintainability_index: float
    function_complexities: List[FunctionComplexity] = field(default_factory=list)
    loc: int = 0
    sloc: int = 0
    comments: int = 0
    comment_ratio: float = 0.0
    halstead: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PylintMetrics:
    global_rating: float  # /10
    messages: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class BanditIssue:
    test_id: str
    issue_text: str
    severity: str
    confidence: str
    line_number: int
    code_snippet: str
    cwe: Optional[str] = None
    deduction: int = 0


@dataclass
class BanditMetrics:
    total_deductions: int
    issues: List[BanditIssue] = field(default_factory=list)


@dataclass
class AnalysisResult:
    status: str  # 'COMPLETED', 'DEGRADED_PARTIAL', 'UNAVAILABLE_SYNTAX_ERROR'
    syntax_valid: bool
    syntax_error: Optional[str] = None
    syntax_line: Optional[int] = None
    syntax_col: Optional[int] = None
    findings: List[FindingItem] = field(default_factory=list)
    ast_details: Dict[str, Any] = field(default_factory=dict)
    pylint_metrics: Optional[PylintMetrics] = None
    radon_metrics: Optional[RadonMetrics] = None
    bandit_metrics: Optional[BanditMetrics] = None
    missing_analyzers: List[str] = field(default_factory=list)
    duration_ms: Decimal = Decimal("0.00")
