import uuid
from typing import Dict, List
from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ValidationException
from app.db.session import get_db_session
from app.services.testing.schemas import (
    ClarifyAmbiguityRequest,
    ConfirmExpectationsRequest,
    PatchVerificationRequest,
    PatchVerificationResponse,
    TestExecutionRequest,
    TestExecutionResponse,
    TestGenerationRequest,
    TestSuiteResponse,
    TestSuiteValidateRequest,
    TestValidationReport,
)
from app.services.testing.service import testing_service
from app.services.testing.verifier import patch_verification_service

router = APIRouter(tags=["Automated Testing & Patch Verification"])


def _validate_inline_source(req: TestGenerationRequest) -> None:
    if req.submission_id is None and (req.source_code is None or not req.source_code.strip()):
        raise ValidationException("Either 'submission_id' or non-empty 'source_code' must be provided.")
    if req.source_code is not None:
        if len(req.source_code.encode("utf-8")) > 65536:
            raise ValidationException("Source code exceeds 64KB maximum limit.")
        if len(req.source_code.splitlines()) > 1000:
            raise ValidationException("Source code exceeds 1,000-line maximum limit.")


@router.post(
    "/tests/generate",
    response_model=TestSuiteResponse,
    status_code=status.HTTP_200_OK,
    summary="Generate Grounded 5-Partition Pytest Suite",
)
async def generate_tests(
    payload: TestGenerationRequest,
    session: AsyncSession = Depends(get_db_session),
) -> TestSuiteResponse:
    _validate_inline_source(payload)
    return await testing_service.generate_test_suite(payload, session)


@router.get(
    "/tests/suites/{submission_id}",
    response_model=List[TestSuiteResponse],
    status_code=status.HTTP_200_OK,
    summary="List Generated Test Suites for Submission",
)
async def list_submission_test_suites(
    submission_id: uuid.UUID,
    session: AsyncSession = Depends(get_db_session),
) -> List[TestSuiteResponse]:
    return await testing_service.list_suites_for_submission(submission_id, session)


@router.get(
    "/tests/{suite_id}",
    response_model=TestSuiteResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve Generated Test Suite",
)
async def get_test_suite(
    suite_id: uuid.UUID,
    session: AsyncSession = Depends(get_db_session),
) -> TestSuiteResponse:
    return await testing_service.get_suite(suite_id, session)


@router.post(
    "/tests/{suite_id}/validate",
    response_model=TestValidationReport,
    status_code=status.HTTP_200_OK,
    summary="Validate Generated Pytest Suite via AST & Tautology Filter",
)
async def validate_test_suite(
    suite_id: uuid.UUID,
    payload: TestSuiteValidateRequest = TestSuiteValidateRequest(),
    session: AsyncSession = Depends(get_db_session),
) -> TestValidationReport:
    return await testing_service.validate_suite(suite_id, payload.suite_code, session)


@router.post(
    "/tests/{suite_id}/clarify",
    response_model=TestSuiteResponse,
    status_code=status.HTTP_200_OK,
    summary="Identify Ambiguous Expectations and Generate Clarification Questions",
)
async def clarify_suite_ambiguities(
    suite_id: uuid.UUID,
    payload: ClarifyAmbiguityRequest = ClarifyAmbiguityRequest(),
    session: AsyncSession = Depends(get_db_session),
) -> TestSuiteResponse:
    return await testing_service.clarify_ambiguities(suite_id, payload, session)


@router.post(
    "/tests/{suite_id}/confirm",
    response_model=TestSuiteResponse,
    status_code=status.HTTP_200_OK,
    summary="Confirm Inferred Expectations & Resolve Ambiguities",
)
async def confirm_suite_expectations(
    suite_id: uuid.UUID,
    payload: ConfirmExpectationsRequest,
    session: AsyncSession = Depends(get_db_session),
) -> TestSuiteResponse:
    return await testing_service.confirm_expectations(suite_id, payload, session)


@router.post(
    "/tests/execute",
    response_model=TestExecutionResponse,
    status_code=status.HTTP_200_OK,
    summary="Execute Validated Pytest Suite Inside Docker Sandbox",
)
async def execute_test_suite(
    payload: TestExecutionRequest,
    session: AsyncSession = Depends(get_db_session),
) -> TestExecutionResponse:
    return await testing_service.execute_test_suite(payload, session)


@router.get(
    "/tests/{suite_id}/results",
    response_model=List[Dict[str, object]],
    status_code=status.HTTP_200_OK,
    summary="Retrieve Individual Test Results for a Suite",
)
async def get_test_suite_results(
    suite_id: uuid.UUID,
    session: AsyncSession = Depends(get_db_session),
) -> List[Dict[str, object]]:
    return await testing_service.get_suite_results(suite_id, session)


@router.post(
    "/patches/verify",
    response_model=PatchVerificationResponse,
    status_code=status.HTTP_200_OK,
    summary="Verify AI Patch Against Defined Test Suite in Sandbox",
)
async def verify_code_patch(
    payload: PatchVerificationRequest,
    session: AsyncSession = Depends(get_db_session),
) -> PatchVerificationResponse:
    return await patch_verification_service.verify_patch(payload, session)


@router.get(
    "/patches/{patch_id}/verifications",
    response_model=List[PatchVerificationResponse],
    status_code=status.HTTP_200_OK,
    summary="Retrieve Patch Verification Reports",
)
async def list_patch_verifications(
    patch_id: uuid.UUID,
    session: AsyncSession = Depends(get_db_session),
) -> List[PatchVerificationResponse]:
    return await patch_verification_service.list_verifications_for_patch(patch_id, session)
