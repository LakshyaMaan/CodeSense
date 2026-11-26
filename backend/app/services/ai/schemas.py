import uuid
from typing import Optional, List, Literal, Dict, Any
from pydantic import BaseModel, Field


class AIProvenance(BaseModel):
    """Explicit provenance and context-boundary metadata attached to every AI response."""
    is_ai_generated: bool = True
    model: str
    context_scope: Literal["FULL_SOURCE", "PARTIAL_SLICED", "EMPTY", "NO_CODE"] = "FULL_SOURCE"
    analyzed_line_range: Optional[List[int]] = None
    total_submission_lines: int = 0
    omitted_line_count: int = 0
    provenance_notice: str
    degraded_analyzers: List[str] = Field(default_factory=list)
    missing_context: List[str] = Field(default_factory=list)
    tokens_estimated: int = 0


# --- Module 1: AI Code Review ---

class AIRefactoringRecommendation(BaseModel):
    category: str = Field(..., min_length=2, max_length=64)
    title: str = Field(..., min_length=3, max_length=120)
    description: str = Field(..., min_length=5)
    rationale: str = Field(..., min_length=5)


class AIReviewLLMOutput(BaseModel):
    """Strict structured JSON schema validated on raw LLM response."""
    executive_summary: str = Field(..., min_length=10)
    key_observations: List[str] = Field(default_factory=list)
    high_priority_explanations: List[str] = Field(default_factory=list)
    recommendations: List[AIRefactoringRecommendation] = Field(default_factory=list)
    readability_notes: List[str] = Field(default_factory=list)


class AIReviewResponse(BaseModel):
    available: bool = True
    submission_id: Optional[uuid.UUID] = None
    executive_summary: str
    key_observations: List[str] = Field(default_factory=list)
    high_priority_explanations: List[str] = Field(default_factory=list)
    recommendations: List[AIRefactoringRecommendation] = Field(default_factory=list)
    readability_notes: List[str] = Field(default_factory=list)
    deterministic_score_readonly: Optional[float] = None
    provenance: AIProvenance
    error_detail: Optional[str] = None


# --- Module 2: AI Root-Cause Debugging & AST-Validated Patch Generation ---

class AIDebugPatchLLMOutput(BaseModel):
    """Strict structured JSON schema for diagnosis and patch synthesis."""
    what_happened: str = Field(..., min_length=5)
    root_cause: str = Field(..., min_length=5)
    failing_location: str = Field(default="Unknown location")
    python_concept: str = Field(default="Runtime/Logical behavior")
    fix_explanation: str = Field(..., min_length=5)
    changes_summary: List[str] = Field(default_factory=list)
    patched_code: str = Field(..., min_length=1)


class AIDebugPatchResponse(BaseModel):
    available: bool = True
    patch_id: Optional[uuid.UUID] = None
    submission_id: Optional[uuid.UUID] = None
    has_error_context: bool = True
    what_happened: str
    root_cause: str
    failing_location: str
    python_concept: str
    fix_explanation: str
    changes_summary: List[str] = Field(default_factory=list)
    original_code: str
    patched_code: Optional[str] = None
    unified_diff: Optional[str] = None
    validation_status: Literal["AST_VALIDATED", "AST_VALIDATION_FAILED", "GENERATION_FAILED"]
    ast_validated: bool = False
    ast_error_detail: Optional[str] = None
    disclaimer: str = (
        "An AST_VALIDATED patch has passed Python syntax parsing only. "
        "It is not a verified bug fix until executed against tests in Phase 9."
    )
    provenance: AIProvenance
    error_detail: Optional[str] = None


# --- Module 3: Multi-Tier Code Explanations & Optimization ---

class LineAnnotation(BaseModel):
    line_number: int = Field(..., ge=1)
    explanation: str


class AIExplanationLLMOutput(BaseModel):
    """Structured explanation validated for Beginner, Intermediate, or Advanced tier."""
    summary: str = Field(..., min_length=10)
    overview: str = Field(..., min_length=10)
    time_complexity: str = Field(default="Undetermined without runtime profiling")
    time_rationale: str = Field(default="Theoretical asymptotic bound based on structure.")
    space_complexity: str = Field(default="Undetermined")
    space_rationale: str = Field(default="Theoretical auxiliary memory footprint.")
    key_points: List[str] = Field(default_factory=list)
    bullet_highlights: List[str] = Field(default_factory=list)
    line_annotations: List[LineAnnotation] = Field(default_factory=list)


class AIExplanationResponse(BaseModel):
    available: bool = True
    level: Literal["beginner", "intermediate", "advanced"]
    summary: str
    overview: str
    complexity: Dict[str, str]
    key_points: List[str] = Field(default_factory=list)
    bullet_highlights: List[str] = Field(default_factory=list)
    line_annotations: List[LineAnnotation] = Field(default_factory=list)
    measured_metrics: Dict[str, Any] = Field(default_factory=dict)
    provenance: AIProvenance
    error_detail: Optional[str] = None


class AIOptimizationLLMOutput(BaseModel):
    summary: str = Field(..., min_length=5)
    recommendations: List[AIRefactoringRecommendation] = Field(default_factory=list)
    caution_note: str = Field(
        default="Theoretical suggestions are not benchmarked runtime speedups; measure empirically."
    )


class AIOptimizationResponse(BaseModel):
    available: bool = True
    summary: str
    recommendations: List[AIRefactoringRecommendation] = Field(default_factory=list)
    measured_metrics: Dict[str, Any] = Field(default_factory=dict)
    caution_note: str
    provenance: AIProvenance
    error_detail: Optional[str] = None


# --- Request DTOs ---

class AIExecutionContextInput(BaseModel):
    status: Optional[str] = None
    exit_code: Optional[int] = None
    stdout: Optional[str] = ""
    stderr: Optional[str] = ""
    duration_ms: Optional[float] = None


class AIRequest(BaseModel):
    submission_id: Optional[uuid.UUID] = None
    source_code: Optional[str] = None
    focus_line: Optional[int] = Field(default=None, ge=1)
    selected_start_line: Optional[int] = Field(default=None, ge=1)
    selected_end_line: Optional[int] = Field(default=None, ge=1)
    explanation_level: Literal["beginner", "intermediate", "advanced"] = "intermediate"
    expected_behavior: Optional[str] = Field(default=None, max_length=2000)
    execution_context: Optional[AIExecutionContextInput] = None
    include_static_analysis: bool = True


class AssistantChatRequest(BaseModel):
    conversation_id: Optional[uuid.UUID] = None
    workspace_id: Optional[uuid.UUID] = None
    submission_id: Optional[uuid.UUID] = None
    source_code: Optional[str] = None
    selected_code: Optional[str] = None
    focus_line: Optional[int] = Field(default=None, ge=1)
    selected_start_line: Optional[int] = Field(default=None, ge=1)
    selected_end_line: Optional[int] = Field(default=None, ge=1)
    message: str = Field(..., min_length=1, max_length=4000)
    execution_context: Optional[AIExecutionContextInput] = None
    review_issues: Optional[List[Dict[str, Any]]] = None
    quality_summary: Optional[Dict[str, Any]] = None
