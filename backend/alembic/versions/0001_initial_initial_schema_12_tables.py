"""initial_schema_12_tables

Revision ID: 0001_initial
Revises: None
Create Date: 2026-11-26 01:12:49.105019

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '0001_initial'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. workspaces
    op.create_table(
        'workspaces',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('name', sa.String(255), nullable=False, server_default='Default Workspace'),
        sa.Column('session_token', sa.String(128), nullable=False, unique=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('idx_workspaces_session_token', 'workspaces', ['session_token'])

    # 2. code_submissions
    op.create_table(
        'code_submissions',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('workspace_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('workspaces.id', ondelete='CASCADE'), nullable=False),
        sa.Column('source_code', sa.Text(), nullable=False),
        sa.Column('code_hash', sa.String(64), nullable=False),
        sa.Column('line_count', sa.Integer(), nullable=False),
        sa.Column('byte_size', sa.Integer(), nullable=False),
        sa.Column('language_version', sa.String(32), nullable=False, server_default='Python 3.10+'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint('line_count >= 1 AND line_count <= 1000', name='chk_submissions_line_count'),
        sa.CheckConstraint('byte_size >= 1 AND byte_size <= 65536', name='chk_submissions_byte_size'),
    )
    op.create_index('idx_submissions_workspace_id', 'code_submissions', ['workspace_id'])
    op.create_index('idx_submissions_code_hash', 'code_submissions', ['code_hash'])
    op.create_index('idx_submissions_created_at', 'code_submissions', ['created_at'])

    # 3. analysis_runs
    op.create_table(
        'analysis_runs',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('submission_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('code_submissions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('status', sa.String(32), nullable=False, server_default='PENDING'),
        sa.Column('executive_summary', sa.Text(), nullable=True),
        sa.Column('duration_ms', sa.Numeric(10, 2), nullable=False, server_default='0.00'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("status IN ('PENDING', 'RUNNING', 'COMPLETED', 'FAILED', 'PARTIAL')", name='chk_analysis_runs_status'),
    )
    op.create_index('idx_analysis_runs_submission', 'analysis_runs', ['submission_id'])
    op.create_index('idx_analysis_runs_status', 'analysis_runs', ['status'])

    # 4. analyzer_findings
    op.create_table(
        'analyzer_findings',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('analysis_run_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('analysis_runs.id', ondelete='CASCADE'), nullable=False),
        sa.Column('analyzer_name', sa.String(32), nullable=False),
        sa.Column('finding_code', sa.String(64), nullable=False),
        sa.Column('severity', sa.String(16), nullable=False),
        sa.Column('category', sa.String(32), nullable=False),
        sa.Column('message', sa.Text(), nullable=False),
        sa.Column('line_start', sa.Integer(), nullable=False),
        sa.Column('line_end', sa.Integer(), nullable=False),
        sa.Column('col_start', sa.Integer(), nullable=True),
        sa.Column('col_end', sa.Integer(), nullable=True),
        sa.Column('raw_metadata', postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("analyzer_name IN ('AST', 'PYLINT', 'RADON', 'BANDIT')", name='chk_findings_analyzer'),
        sa.CheckConstraint("severity IN ('INFO', 'LOW', 'MEDIUM', 'HIGH', 'CRITICAL')", name='chk_findings_severity'),
        sa.CheckConstraint("category IN ('SYNTAX', 'STYLE', 'COMPLEXITY', 'SECURITY', 'MAINTAINABILITY')", name='chk_findings_category'),
        sa.CheckConstraint('line_start >= 1', name='chk_findings_line_start'),
        sa.CheckConstraint('line_end >= line_start', name='chk_findings_line_end'),
    )
    op.create_index('idx_findings_analysis_run_id', 'analyzer_findings', ['analysis_run_id'])
    op.create_index('idx_findings_analyzer_name', 'analyzer_findings', ['analyzer_name'])
    op.create_index('idx_findings_severity', 'analyzer_findings', ['severity'])

    # 5. quality_scores
    op.create_table(
        'quality_scores',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('analysis_run_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('analysis_runs.id', ondelete='CASCADE'), nullable=False, unique=True),
        sa.Column('composite_score', sa.Numeric(5, 2), nullable=False),
        sa.Column('pylint_component', sa.Numeric(5, 2), nullable=False),
        sa.Column('mi_component', sa.Numeric(5, 2), nullable=False),
        sa.Column('cc_component', sa.Numeric(5, 2), nullable=False),
        sa.Column('sec_component', sa.Numeric(5, 2), nullable=False),
        sa.Column('status', sa.String(32), nullable=False, server_default='CALCULATED'),
        sa.Column('pylint_raw_rating', sa.Numeric(4, 2), nullable=True),
        sa.Column('mi_raw_score', sa.Numeric(5, 2), nullable=True),
        sa.Column('cc_total_penalties', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('sec_total_deductions', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('missing_analyzers', postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default='[]'),
        sa.Column('weight_breakdown', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('formula_version', sa.String(16), nullable=False, server_default='1.0.0'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint('composite_score >= 0.00 AND composite_score <= 100.00', name='chk_qs_composite_range'),
        sa.CheckConstraint('pylint_component >= 0.00 AND pylint_component <= 100.00', name='chk_qs_pylint_range'),
        sa.CheckConstraint('mi_component >= 0.00 AND mi_component <= 100.00', name='chk_qs_mi_range'),
        sa.CheckConstraint('cc_component >= 0.00 AND cc_component <= 100.00', name='chk_qs_cc_range'),
        sa.CheckConstraint('sec_component >= 0.00 AND sec_component <= 100.00', name='chk_qs_sec_range'),
        sa.CheckConstraint("status IN ('CALCULATED', 'DEGRADED_PARTIAL', 'UNAVAILABLE_SYNTAX_ERROR')", name='chk_qs_status'),
    )
    op.create_index('idx_quality_scores_run', 'quality_scores', ['analysis_run_id'])
    op.create_index('idx_quality_scores_status', 'quality_scores', ['status'])
    op.create_index('idx_quality_scores_composite', 'quality_scores', ['composite_score'])

    # 6. execution_runs
    op.create_table(
        'execution_runs',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('submission_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('code_submissions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('status', sa.String(32), nullable=False),
        sa.Column('exit_code', sa.Integer(), nullable=False),
        sa.Column('stdout', sa.Text(), nullable=False, server_default=''),
        sa.Column('stderr', sa.Text(), nullable=False, server_default=''),
        sa.Column('duration_ms', sa.Numeric(10, 2), nullable=False, server_default='0.00'),
        sa.Column('is_truncated', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('oom_killed', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('timed_out', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('container_id', sa.String(64), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("status IN ('SUCCESS', 'RUNTIME_ERROR', 'TIMEOUT', 'OOM', 'UNKNOWN_TERMINATION', 'CONTAINER_FAILURE')", name='chk_execution_runs_status'),
        sa.CheckConstraint('duration_ms >= 0.00', name='chk_execution_duration'),
    )
    op.create_index('idx_execution_runs_submission', 'execution_runs', ['submission_id'])
    op.create_index('idx_execution_runs_status', 'execution_runs', ['status'])

    # 7. generated_test_suites
    op.create_table(
        'generated_test_suites',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('submission_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('code_submissions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('suite_code', sa.Text(), nullable=False),
        sa.Column('test_count', sa.Integer(), nullable=False),
        sa.Column('partition_distribution', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('grounding_source', sa.String(64), nullable=False),
        sa.Column('is_user_confirmed', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint('test_count >= 1', name='chk_test_suites_count'),
        sa.CheckConstraint("grounding_source IN ('DOCSTRING', 'TYPE_HINTS', 'EXAMPLES', 'USER_CONSTRAINTS', 'INFERRED_UNVERIFIED')", name='chk_test_suites_grounding'),
    )
    op.create_index('idx_test_suites_submission', 'generated_test_suites', ['submission_id'])
    op.create_index('idx_test_suites_grounding', 'generated_test_suites', ['grounding_source'])

    # 8. test_results
    op.create_table(
        'test_results',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('test_suite_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('generated_test_suites.id', ondelete='CASCADE'), nullable=False),
        sa.Column('execution_run_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('execution_runs.id', ondelete='SET NULL'), nullable=True),
        sa.Column('test_name', sa.String(255), nullable=False),
        sa.Column('partition_name', sa.String(32), nullable=False),
        sa.Column('status', sa.String(16), nullable=False),
        sa.Column('assertion_message', sa.Text(), nullable=True),
        sa.Column('duration_ms', sa.Numeric(8, 2), nullable=False, server_default='0.00'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("partition_name IN ('NORMAL', 'BOUNDARY', 'INVALID', 'EMPTY', 'SCALE')", name='chk_test_results_partition'),
        sa.CheckConstraint("status IN ('PASSED', 'FAILED', 'ERROR', 'SKIPPED')", name='chk_test_results_status'),
    )
    op.create_index('idx_test_results_suite', 'test_results', ['test_suite_id'])
    op.create_index('idx_test_results_status', 'test_results', ['status'])

    # 9. code_patches
    op.create_table(
        'code_patches',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('submission_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('code_submissions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('root_cause', sa.Text(), nullable=False),
        sa.Column('fix_explanation', sa.Text(), nullable=False),
        sa.Column('patched_code', sa.Text(), nullable=False),
        sa.Column('unified_diff', sa.Text(), nullable=False),
        sa.Column('status', sa.String(32), nullable=False, server_default='SYNTAX_VALIDATED'),
        sa.Column('ast_validated', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("status IN ('DRAFT', 'SYNTAX_VALIDATED', 'VERIFIED', 'REJECTED')", name='chk_code_patches_status'),
    )
    op.create_index('idx_patches_submission', 'code_patches', ['submission_id'])
    op.create_index('idx_patches_status', 'code_patches', ['status'])

    # 10. patch_verification_runs
    op.create_table(
        'patch_verification_runs',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('patch_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('code_patches.id', ondelete='CASCADE'), nullable=False),
        sa.Column('test_suite_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('generated_test_suites.id', ondelete='CASCADE'), nullable=False),
        sa.Column('pre_passed_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('pre_failed_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('post_passed_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('post_failed_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('verified', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('regressions_observed', postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default='[]'),
        sa.Column('disclaimer_acknowledged', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('idx_patch_verification_patch', 'patch_verification_runs', ['patch_id'])
    op.create_index('idx_patch_verification_suite', 'patch_verification_runs', ['test_suite_id'])

    # 11. ai_conversations
    op.create_table(
        'ai_conversations',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('workspace_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('workspaces.id', ondelete='CASCADE'), nullable=False),
        sa.Column('title', sa.String(255), nullable=False, server_default='Code Exploration Session'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('idx_conversations_workspace', 'ai_conversations', ['workspace_id'])

    # 12. chat_messages
    op.create_table(
        'chat_messages',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('conversation_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('ai_conversations.id', ondelete='CASCADE'), nullable=False),
        sa.Column('submission_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('code_submissions.id', ondelete='SET NULL'), nullable=True),
        sa.Column('role', sa.String(16), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('context_snapshot', postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default='{}'),
        sa.Column('token_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("role IN ('USER', 'ASSISTANT', 'SYSTEM')", name='chk_chat_messages_role'),
    )
    op.create_index('idx_chat_messages_conversation', 'chat_messages', ['conversation_id'])
    op.create_index('idx_chat_messages_submission', 'chat_messages', ['submission_id'])
    op.create_index('idx_chat_messages_created_at', 'chat_messages', ['created_at'])


def downgrade() -> None:
    # Drop in reverse dependency order
    op.drop_table('chat_messages')
    op.drop_table('ai_conversations')
    op.drop_table('patch_verification_runs')
    op.drop_table('code_patches')
    op.drop_table('test_results')
    op.drop_table('generated_test_suites')
    op.drop_table('execution_runs')
    op.drop_table('quality_scores')
    op.drop_table('analyzer_findings')
    op.drop_table('analysis_runs')
    op.drop_table('code_submissions')
    op.drop_table('workspaces')
