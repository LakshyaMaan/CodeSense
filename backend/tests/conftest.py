import uuid
from datetime import datetime, timezone
from typing import AsyncGenerator, Dict, Any, List
import pytest
from httpx import AsyncClient, ASGITransport
from app.main import app
from app.db.session import get_db_session
from app.models.workspace import Workspace
from app.models.submission import CodeSubmission
from app.models.analysis import AnalysisRun, AnalyzerFinding
from app.models.quality import QualityScore
from app.models.chat import AIConversation, ChatMessage
from app.models.execution import ExecutionRun
from app.models.patch import CodePatch, PatchVerificationRun
from app.models.test_suite import GeneratedTestSuite, TestResult


class InMemoryDataStore:
    def __init__(self):
        self.reset()

    def reset(self):
        self.workspaces: Dict[uuid.UUID, Workspace] = {}
        self.submissions: Dict[uuid.UUID, CodeSubmission] = {}
        self.analysis_runs: Dict[uuid.UUID, AnalysisRun] = {}
        self.analyzer_findings: Dict[uuid.UUID, AnalyzerFinding] = {}
        self.quality_scores: Dict[uuid.UUID, QualityScore] = {}
        self.conversations: Dict[uuid.UUID, AIConversation] = {}
        self.chat_messages: Dict[uuid.UUID, ChatMessage] = {}
        self.execution_runs: Dict[uuid.UUID, ExecutionRun] = {}
        self.patches: Dict[uuid.UUID, CodePatch] = {}
        self.test_suites: Dict[uuid.UUID, GeneratedTestSuite] = {}
        self.test_results: Dict[uuid.UUID, TestResult] = {}
        self.patch_verifications: Dict[uuid.UUID, PatchVerificationRun] = {}

        # Default local workspace
        def_id = uuid.uuid4()
        now = datetime.now(timezone.utc)
        self.default_workspace = Workspace(
            id=def_id,
            name="Default Local Workspace",
            session_token="local-single-user-session-2026",
            created_at=now,
            updated_at=now,
        )
        self.default_workspace.submissions = []
        self.default_workspace.conversations = []
        self.workspaces[def_id] = self.default_workspace


global_store = InMemoryDataStore()


class MockResult:
    def __init__(self, items: List[Any], scalar_val: Any = None):
        self._items = items
        self._scalar_val = scalar_val

    def scalar(self):
        return self._scalar_val if self._scalar_val is not None else (self._items[0] if self._items else None)

    def scalar_one(self):
        if not self._items and self._scalar_val is None:
            raise Exception("No row found")
        return self._scalar_val if self._scalar_val is not None else self._items[0]

    def scalars(self):
        class ScalarsWrapper:
            def __init__(self, items):
                self._items = items

            def first(self):
                return self._items[0] if self._items else None

            def all(self):
                return list(self._items)

        return ScalarsWrapper(self._items)


class InMemoryAsyncSession:
    def __init__(self, store: InMemoryDataStore):
        self.store = store

    async def execute(self, stmt):
        stmt_str = str(stmt).lower()
        param_vals = set()
        try:
            compiled = stmt.compile()
            param_vals = {str(v) for v in compiled.params.values()}
        except Exception:
            pass

        # SELECT 1 health check
        if "select 1" in stmt_str:
            return MockResult([], scalar_val=1)

        # Workspaces queries
        if "from workspaces" in stmt_str:
            if "session_token" in stmt_str:
                for ws in self.store.workspaces.values():
                    if ws.session_token == "local-single-user-session-2026":
                        return MockResult([ws])
            return MockResult(list(self.store.workspaces.values()))

        # Code Submissions queries
        if "from code_submissions" in stmt_str:
            results = list(self.store.submissions.values())
            for sub in results:
                if str(sub.id) in stmt_str or str(sub.id) in param_vals:
                    return MockResult([sub])
            if "where code_submissions.id" in stmt_str:
                return MockResult([])
            return MockResult(results)

        # Analysis Runs queries
        if "from analysis_runs" in stmt_str:
            results = list(self.store.analysis_runs.values())
            for run in results:
                if str(run.id) in stmt_str or str(run.id) in param_vals:
                    return MockResult([run])
            matched = [r for r in results if str(r.submission_id) in stmt_str or str(r.submission_id) in param_vals]
            if matched or "where analysis_runs." in stmt_str:
                return MockResult(matched)
            return MockResult(results)

        # Analyzer Findings queries
        if "from analyzer_findings" in stmt_str:
            results = list(self.store.analyzer_findings.values())
            matched = [
                f for f in results
                if str(f.analysis_run_id) in stmt_str or str(f.analysis_run_id) in param_vals
            ]
            if "where analyzer_findings." in stmt_str:
                return MockResult(matched)
            return MockResult(results)

        # Quality Scores queries
        if "from quality_scores" in stmt_str:
            results = list(self.store.quality_scores.values())
            for qs in results:
                if (
                    str(qs.analysis_run_id) in stmt_str
                    or str(qs.analysis_run_id) in param_vals
                    or str(qs.id) in stmt_str
                    or str(qs.id) in param_vals
                ):
                    return MockResult([qs])
            # Join via submission_id
            for run in self.store.analysis_runs.values():
                if (str(run.submission_id) in stmt_str or str(run.submission_id) in param_vals) and run.quality_score is not None:
                    return MockResult([run.quality_score])
            if "where " in stmt_str:
                return MockResult([])
            return MockResult(results)

        # Conversations queries
        if "from ai_conversations" in stmt_str:
            results = list(self.store.conversations.values())
            for conv in results:
                if str(conv.id) in stmt_str or str(conv.id) in param_vals:
                    return MockResult([conv])
            if "where ai_conversations.id" in stmt_str:
                return MockResult([])
            return MockResult(results)

        # Execution Runs queries
        if "from execution_runs" in stmt_str:
            results = list(self.store.execution_runs.values())
            for run in results:
                if (
                    str(run.id) in stmt_str
                    or str(run.id) in param_vals
                    or str(run.submission_id) in stmt_str
                    or str(run.submission_id) in param_vals
                ):
                    return MockResult([run])
            if "where execution_runs." in stmt_str:
                return MockResult([])
            return MockResult(results)

        # Code Patches queries
        if "from code_patches" in stmt_str:
            results = list(self.store.patches.values())
            matched = [
                p for p in results
                if str(p.id) in param_vals or str(p.submission_id) in param_vals
            ]
            if "where code_patches." in stmt_str:
                return MockResult(matched)
            return MockResult(results)

        # Generated Test Suites queries
        if "from generated_test_suites" in stmt_str:
            results = list(self.store.test_suites.values())
            matched = [
                s for s in results
                if str(s.id) in param_vals or str(s.submission_id) in param_vals
            ]
            if "where generated_test_suites." in stmt_str:
                return MockResult(matched)
            return MockResult(results)

        # Test Results queries & deletes
        if stmt_str.startswith("delete from test_results"):
            to_del = [
                rid for rid, r in self.store.test_results.items()
                if str(r.test_suite_id) in param_vals
            ]
            for rid in to_del:
                self.store.test_results.pop(rid, None)
            return MockResult([])

        if "from test_results" in stmt_str:
            results = list(self.store.test_results.values())
            matched = [
                r for r in results
                if str(r.id) in param_vals
                or str(r.test_suite_id) in param_vals
                or (r.execution_run_id is not None and str(r.execution_run_id) in param_vals)
            ]
            if "where test_results." in stmt_str:
                return MockResult(matched)
            return MockResult(results)

        # Patch Verification Runs queries
        if "from patch_verification_runs" in stmt_str:
            results = list(self.store.patch_verifications.values())
            matched = [
                v for v in results
                if str(v.id) in param_vals
                or str(v.patch_id) in param_vals
                or str(v.test_suite_id) in param_vals
            ]
            if "where patch_verification_runs." in stmt_str:
                return MockResult(matched)
            return MockResult(results)

        # Fallback empty result
        return MockResult([])

    def add(self, instance: Any):
        if not hasattr(instance, "id") or instance.id is None:
            instance.id = uuid.uuid4()
        if not hasattr(instance, "created_at") or instance.created_at is None:
            instance.created_at = datetime.now(timezone.utc)
        if hasattr(instance, "updated_at") and instance.updated_at is None:
            instance.updated_at = datetime.now(timezone.utc)

        if isinstance(instance, Workspace):
            instance.submissions = []
            instance.conversations = []
            self.store.workspaces[instance.id] = instance
        elif isinstance(instance, CodeSubmission):
            instance.analysis_runs = []
            instance.execution_runs = []
            instance.test_suites = []
            instance.patches = []
            instance.chat_messages = []
            self.store.submissions[instance.id] = instance
        elif isinstance(instance, AnalysisRun):
            instance.findings = []
            instance.quality_score = None
            self.store.analysis_runs[instance.id] = instance
        elif isinstance(instance, AnalyzerFinding):
            self.store.analyzer_findings[instance.id] = instance
            if instance.analysis_run_id in self.store.analysis_runs:
                self.store.analysis_runs[instance.analysis_run_id].findings.append(instance)
        elif isinstance(instance, QualityScore):
            self.store.quality_scores[instance.id] = instance
            if instance.analysis_run_id in self.store.analysis_runs:
                self.store.analysis_runs[instance.analysis_run_id].quality_score = instance
        elif isinstance(instance, AIConversation):
            instance.messages = []
            self.store.conversations[instance.id] = instance
        elif isinstance(instance, ChatMessage):
            self.store.chat_messages[instance.id] = instance
            if instance.conversation_id in self.store.conversations:
                self.store.conversations[instance.conversation_id].messages.append(instance)
        elif isinstance(instance, ExecutionRun):
            self.store.execution_runs[instance.id] = instance
        elif isinstance(instance, CodePatch):
            self.store.patches[instance.id] = instance
        elif isinstance(instance, GeneratedTestSuite):
            instance.results = []
            instance.verification_runs = []
            self.store.test_suites[instance.id] = instance
        elif isinstance(instance, TestResult):
            self.store.test_results[instance.id] = instance
            if instance.test_suite_id in self.store.test_suites:
                self.store.test_suites[instance.test_suite_id].results.append(instance)
        elif isinstance(instance, PatchVerificationRun):
            self.store.patch_verifications[instance.id] = instance

    async def flush(self):
        pass

    async def commit(self):
        pass

    async def rollback(self):
        pass

    async def close(self):
        pass


@pytest.fixture(autouse=True)
def override_db_dependency():
    global_store.reset()

    async def _get_test_db() -> AsyncGenerator[InMemoryAsyncSession, None]:
        session = InMemoryAsyncSession(global_store)
        yield session

    app.dependency_overrides[get_db_session] = _get_test_db
    yield
    app.dependency_overrides.pop(get_db_session, None)


@pytest.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://127.0.0.1:8000") as ac:
        yield ac
