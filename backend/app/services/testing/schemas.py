import uuid
from datetime import datetime
from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field

from app.services.ai.schemas import AIProvenance

CanonicalPartition = Literal["NORMAL", "BOUNDARY", "INVALID", "EMPTY_NULL", "LARGE_INPUT"]
DBPartition = Literal["NORMAL", "BOUNDARY", "INVALID", "EMPTY", "SCALE"]
AssertionProvenanceType = Literal["DOCUMENTED", "INFERRED / UNVERIFIED", "USER_CONFIRMED"]
GroundingBasisType = Literal["DOCSTRING", "TYPE_HINTS", "EXAMPLES", "USER_CONSTRAINTS", "INFERRED"]
TestExecutionStatusType = Literal["PASSED", "FAILED", "ERROR", "SKIPPED", "TIMEOUT"]

PATCH_VERIFICATION_DEFINITION = (
    "Automated patch verification evaluates the corrected implementation against the defined test suite, "
    "reports whether previously failing tests pass, and identifies regressions observed within the tested cases."
)

PATCH_VERIFICATION_LIMITATIONS: List[str] = [
    "Passing tests do not establish complete mathematical correctness.",
    "Passing tests do not guarantee the absence of all regressions.",
    "Findings are bounded by the test suite and tested inputs.",
]


def to_db_partition(partition: str) -> DBPartition:
    p = (partition or "NORMAL").strip().upper()
    if p in ("EMPTY_NULL", "EMPTY"):
        return "EMPTY"
    if p in ("LARGE_INPUT", "SCALE", "LARGE"):
        return "SCALE"
    if p in ("NORMAL", "BOUNDARY", "INVALID"):
        return p  # type: ignore[return-value]
    return "NORMAL"


def to_api_partition(partition: str) -> CanonicalPartition:
    p = (partition or "NORMAL").strip().upper()
    if p in ("EMPTY", "EMPTY_NULL"):
        return "EMPTY_NULL"
    if p in ("SCALE", "LARGE_INPUT", "LARGE"):
        return "LARGE_INPUT"
    if p in ("NORMAL", "BOUNDARY", "INVALID"):
        return p  # type: ignore[return-value]
    return "NORMAL"


class TestValidationFinding(BaseModel):
    rule_id: str
    line: int = 1
    severity: Literal["ERROR", "WARNING", "INFO"] = "ERROR"
    message: str
    recommended_action: str


class TestValidationReport(BaseModel):
    status: Literal["VALID", "REJECTED", "WARNING"]
    is_valid: bool
    ast_parsed: bool = False
    tautologies_detected: int = 0
    security_violations: int = 0
    empty_tests_detected: int = 0
    validated_test_names: List[str] = Field(default_factory=list)
    findings: List[TestValidationFinding] = Field(default_factory=list)


class GeneratedTestCaseSpec(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    partition: CanonicalPartition = "NORMAL"
    target_function: str = "module"
    input_description: str = ""
    expected_behavior: str = ""
    description: str = ""
    grounding_basis: GroundingBasisType = "INFERRED"
    grounding_reference: str = "Inferred from implementation structure"
    provenance: AssertionProvenanceType = "INFERRED / UNVERIFIED"
    is_inferred: bool = True
    is_user_confirmed: bool = False
    line_number: Optional[int] = None


class InapplicablePartitionNotice(BaseModel):
    partition: CanonicalPartition
    reason: str


class AmbiguousBehaviorItem(BaseModel):
    id: str = Field(default_factory=lambda: f"amb-{uuid.uuid4().hex[:8]}")
    target_function: str = "module"
    ambiguity_description: str
    clarification_question: str
    inferred_expectation: str
    affected_test_names: List[str] = Field(default_factory=list)
    resolved: bool = False
    confirmed_expectation: Optional[str] = None


class LLMGeneratedCaseItem(BaseModel):
    name: str
    partition: str = "NORMAL"
    target_function: str = "module"
    input_description: str = ""
    expected_behavior: str = ""
    description: str = ""
    grounding_basis: str = "INFERRED"
    grounding_reference: str = ""
    is_inferred: bool = True


class LLMInapplicablePartitionItem(BaseModel):
    partition: str
    reason: str


class LLMAmbiguityItem(BaseModel):
    target_function: str = "module"
    ambiguity_description: str
    clarification_question: str
    inferred_expectation: str
    affected_test_names: List[str] = Field(default_factory=list)


class TestGenerateLLMOutput(BaseModel):
    __test__ = False
    test_code: str
    cases: List[LLMGeneratedCaseItem] = Field(default_factory=list)
    inapplicable_partitions: List[LLMInapplicablePartitionItem] = Field(default_factory=list)
    ambiguities: List[LLMAmbiguityItem] = Field(default_factory=list)
    grounding_summary: str = ""


class LLMClarificationOutput(BaseModel):
    ambiguities: List[LLMAmbiguityItem] = Field(default_factory=list)


class TestGenerationRequest(BaseModel):
    submission_id: Optional[uuid.UUID] = None
    source_code: Optional[str] = None
    user_constraints: Optional[str] = Field(default=None, max_length=4000)
    focus_line: Optional[int] = None


class TestSuiteValidateRequest(BaseModel):
    suite_code: Optional[str] = None


class ClarifyAmbiguityRequest(BaseModel):
    source_code: Optional[str] = None
    user_context: Optional[str] = None


class ConfirmExpectationsRequest(BaseModel):
    confirm_all_inferred: bool = False
    confirmed_test_names: List[str] = Field(default_factory=list)
    clarification_answers: Dict[str, str] = Field(default_factory=dict)
    updated_user_constraints: Optional[str] = Field(default=None, max_length=4000)


class TestSuiteResponse(BaseModel):
    suite_id: uuid.UUID
    submission_id: uuid.UUID
    suite_code: str
    test_count: int
    partition_distribution: Dict[str, int]
    grounding_source: str
    grounding_summary: str = ""
    user_constraints: Optional[str] = None
    is_user_confirmed: bool = False
    requires_user_review: bool = False
    validation: TestValidationReport
    cases: List[GeneratedTestCaseSpec] = Field(default_factory=list)
    inapplicable_partitions: List[InapplicablePartitionNotice] = Field(default_factory=list)
    ambiguities: List[AmbiguousBehaviorItem] = Field(default_factory=list)
    provenance: AIProvenance
    ai_available: bool = True
    error_detail: Optional[str] = None
    created_at: datetime


class TestExecutionRequest(BaseModel):
    suite_id: uuid.UUID
    submission_id: Optional[uuid.UUID] = None
    source_code: Optional[str] = None
    timeout_seconds: Optional[float] = Field(default=None, ge=0.5, le=15.0)
    memory_limit: Optional[str] = None


class TestCaseExecutionResult(BaseModel):
    id: str
    test_name: str
    partition: CanonicalPartition
    status: TestExecutionStatusType
    duration_ms: float = 0.0
    source_line: Optional[int] = None
    failure_reason: Optional[str] = None
    expected_value: Optional[str] = None
    actual_value: Optional[str] = None
    traceback: Optional[str] = None
    assertion_provenance: AssertionProvenanceType = "DOCUMENTED"
    is_inferred: bool = False
    is_user_confirmed: bool = False


class TestExecutionResponse(BaseModel):
    execution_id: uuid.UUID
    suite_id: uuid.UUID
    submission_id: uuid.UUID
    status: Literal[
        "COMPLETED",
        "COLLECTION_ERROR",
        "IMPORT_ERROR",
        "SYNTAX_ERROR",
        "TIMEOUT",
        "OOM",
        "UNKNOWN_TERMINATION",
        "INFRASTRUCTURE_ERROR",
    ]
    total_tests: int = 0
    passed_tests: int = 0
    failed_tests: int = 0
    error_tests: int = 0
    skipped_tests: int = 0
    timeout_tests: int = 0
    duration_ms: float = 0.0
    stdout: str = ""
    stderr: str = ""
    is_truncated: bool = False
    timed_out: bool = False
    oom_killed: bool = False
    infrastructure_or_collection_error: Optional[str] = None
    results: List[TestCaseExecutionResult] = Field(default_factory=list)
    sandbox_details: Dict[str, object] = Field(default_factory=dict)
    created_at: datetime


class PatchVerificationRequest(BaseModel):
    patch_id: Optional[uuid.UUID] = None
    submission_id: Optional[uuid.UUID] = None
    patched_code: Optional[str] = None
    test_suite_id: uuid.UUID


class TestTransitionRecord(BaseModel):
    test_name: str
    partition: CanonicalPartition
    pre_status: str
    post_status: str
    transition_type: Literal["FIXED", "REGRESSION", "STILL_FAILING", "STILL_PASSING", "ERROR_CHANGED"]
    provenance: AssertionProvenanceType = "DOCUMENTED"
    is_inferred: bool = False


class PatchVerificationSummaryCounts(BaseModel):
    passed: int = 0
    failed: int = 0
    errors: int = 0
    skipped: int = 0
    timeouts: int = 0
    total: int = 0


class RegressionObservation(BaseModel):
    test_name: str
    partition: CanonicalPartition
    pre_status: str
    post_status: str
    failure_reason: Optional[str] = None


class PatchVerificationResponse(BaseModel):
    verification_id: uuid.UUID
    patch_id: uuid.UUID
    test_suite_id: uuid.UUID
    verified: bool
    pre_patch_results: PatchVerificationSummaryCounts
    post_patch_results: PatchVerificationSummaryCounts
    pre_execution_id: uuid.UUID
    post_execution_id: uuid.UUID
    pre_executed_at: datetime
    post_executed_at: datetime
    newly_passing_tests: List[str] = Field(default_factory=list)
    newly_failing_tests: List[str] = Field(default_factory=list)
    persistent_failures: List[str] = Field(default_factory=list)
    regressions_observed: List[RegressionObservation] = Field(default_factory=list)
    transitions: List[TestTransitionRecord] = Field(default_factory=list)
    has_unconfirmed_inferred_expectations: bool = False
    disclaimer: str = PATCH_VERIFICATION_DEFINITION
    limitations: List[str] = Field(default_factory=lambda: list(PATCH_VERIFICATION_LIMITATIONS))
    created_at: datetime
