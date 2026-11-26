import subprocess
import pytest

def test_alembic_upgrade_sql_compiles():
    """Verify that Alembic upgrade head produces syntactically valid PostgreSQL DDL."""
    result = subprocess.run(
        [".venv\\Scripts\\alembic", "upgrade", "head", "--sql"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0
    sql = result.stdout
    assert "CREATE TABLE workspaces" in sql
    assert "CREATE TABLE code_submissions" in sql
    assert "CREATE TABLE analysis_runs" in sql
    assert "CREATE TABLE analyzer_findings" in sql
    assert "CREATE TABLE quality_scores" in sql
    assert "CREATE TABLE execution_runs" in sql
    assert "CREATE TABLE generated_test_suites" in sql
    assert "CREATE TABLE test_results" in sql
    assert "CREATE TABLE code_patches" in sql
    assert "CREATE TABLE patch_verification_runs" in sql
    assert "CREATE TABLE ai_conversations" in sql
    assert "CREATE TABLE chat_messages" in sql

def test_alembic_downgrade_sql_compiles():
    """Verify that Alembic downgrade to base produces valid DROP TABLE statements."""
    result = subprocess.run(
        [".venv\\Scripts\\alembic", "downgrade", "0001_initial:base", "--sql"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0
    sql = result.stdout
    assert "DROP TABLE chat_messages;" in sql
    assert "DROP TABLE workspaces;" in sql
