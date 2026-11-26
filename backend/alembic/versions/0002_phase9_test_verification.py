"""phase9_test_verification_metadata

Revision ID: 0002_phase9_metadata
Revises: 0001_initial
Create Date: 2026-11-26 23:57:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0002_phase9_metadata"
down_revision: Union[str, Sequence[str], None] = "0001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "generated_test_suites",
        sa.Column("validation_status", sa.String(32), nullable=False, server_default="VALID"),
    )
    op.add_column(
        "generated_test_suites",
        sa.Column(
            "suite_metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
    )

    op.drop_constraint("chk_test_results_status", "test_results", type_="check")
    op.create_check_constraint(
        "chk_test_results_status",
        "test_results",
        "status IN ('PASSED', 'FAILED', 'ERROR', 'SKIPPED', 'TIMEOUT')",
    )

    op.add_column(
        "test_results",
        sa.Column("assertion_provenance", sa.String(32), nullable=False, server_default="DOCUMENTED"),
    )
    op.add_column(
        "test_results",
        sa.Column("is_inferred", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "test_results",
        sa.Column("is_user_confirmed", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column("test_results", sa.Column("expected_value", sa.Text(), nullable=True))
    op.add_column("test_results", sa.Column("actual_value", sa.Text(), nullable=True))
    op.add_column("test_results", sa.Column("source_line", sa.Integer(), nullable=True))
    op.add_column("test_results", sa.Column("traceback", sa.Text(), nullable=True))

    op.add_column(
        "patch_verification_runs",
        sa.Column(
            "verification_details",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
    )


def downgrade() -> None:
    op.drop_column("patch_verification_runs", "verification_details")

    op.drop_column("test_results", "traceback")
    op.drop_column("test_results", "source_line")
    op.drop_column("test_results", "actual_value")
    op.drop_column("test_results", "expected_value")
    op.drop_column("test_results", "is_user_confirmed")
    op.drop_column("test_results", "is_inferred")
    op.drop_column("test_results", "assertion_provenance")

    op.drop_constraint("chk_test_results_status", "test_results", type_="check")
    op.create_check_constraint(
        "chk_test_results_status",
        "test_results",
        "status IN ('PASSED', 'FAILED', 'ERROR', 'SKIPPED')",
    )

    op.drop_column("generated_test_suites", "suite_metadata")
    op.drop_column("generated_test_suites", "validation_status")
