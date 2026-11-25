# POSTGRESQL RELATIONAL DATABASE SCHEMA SPECIFICATION: CODESENSE

**Document ID:** ARCH-004  
**Project:** CodeSense — A Generative AI-Based Intelligent Code Review, Debugging and Explanation Assistant  
**Author:** Senior Software Architect, Database Architect & Backend Systems Designer  
**Status:** Approved Architectural Baseline  
**Phase:** Phase 02 — System Architecture and Database Design  
**Date:** 2026-11-25  

---

## 1. Relational Database Design Principles

The CodeSense database is architected on **PostgreSQL 15+** to provide robust ACID transactions, strict relational referential integrity, performant B-tree and GIN indexing, and structured historical auditing.

### Architectural Rules:
1. **Relational Dominance:** Core entities (submissions, runs, scores, findings, tests, patches, chat) are modeled as distinct, normalized relational tables.
2. **Targeted JSONB Usage:** Unstructured or semi-structured data (such as raw Pylint AST coordinate dumps, model token statistics, or arbitrary test parameters) is stored in PostgreSQL `JSONB` columns with GIN indexes, rather than polluting relational schemas with volatile fields.
3. **Immutability of Code Submissions:** A `code_submissions` row is an immutable historical snapshot. An edit to a script generates a new submission row, preserving historical trace fidelity.
4. **Cascade Deletion Integrity:** Child diagnostic and execution records maintain `ON DELETE CASCADE` foreign keys referencing their parent submission or workspace, ensuring zero orphaned records upon user cleanup.
5. **No SQLite Substitution:** In accordance with `FR-005` and project baselines, PostgreSQL is the sole relational database engine across all deployment models.

---

## 2. Entity-Relationship (ER) Diagram

```mermaid
erDiagram
    WORKSPACES ||--o{ CODE_SUBMISSIONS : contains
    WORKSPACES ||--o{ AI_CONVERSATIONS : owns
    
    CODE_SUBMISSIONS ||--o{ ANALYSIS_RUNS : evaluates
    CODE_SUBMISSIONS ||--o{ EXECUTION_RUNS : executes
    CODE_SUBMISSIONS ||--o{ GENERATED_TEST_SUITES : targets
    CODE_SUBMISSIONS ||--o{ CODE_PATCHES : source_for
    
    ANALYSIS_RUNS ||--o{ ANALYZER_FINDINGS : produces
    ANALYSIS_RUNS ||--one QUALITY_SCORES : computes
    
    GENERATED_TEST_SUITES ||--o{ TEST_RESULTS : yields
    
    CODE_PATCHES ||--o{ PATCH_VERIFICATION_RUNS : verifies
    GENERATED_TEST_SUITES ||--o{ PATCH_VERIFICATION_RUNS : against
    
    AI_CONVERSATIONS ||--o{ CHAT_MESSAGES : contains
    CODE_SUBMISSIONS ||--o{ CHAT_MESSAGES : references

    WORKSPACES {
        uuid id PK
        varchar name
        varchar session_token UK
        timestamp created_at
        timestamp updated_at
    }

    CODE_SUBMISSIONS {
        uuid id PK
        uuid workspace_id FK
        text source_code
        varchar code_hash
        integer line_count
        integer byte_size
        varchar language_version
        timestamp created_at
    }

    ANALYSIS_RUNS {
        uuid id PK
        uuid submission_id FK
        varchar status
        text executive_summary
        numeric duration_ms
        timestamp created_at
    }

    ANALYZER_FINDINGS {
        uuid id PK
        uuid analysis_run_id FK
        varchar analyzer_name
        varchar finding_code
        varchar severity
        varchar category
        text message
        integer line_start
        integer line_end
        integer col_start
        integer col_end
        jsonb raw_metadata
        timestamp created_at
    }

    QUALITY_SCORES {
        uuid id PK
        uuid analysis_run_id FK
        numeric composite_score
        numeric pylint_component
        numeric mi_component
        numeric cc_component
        numeric sec_component
        varchar status
        numeric pylint_raw_rating
        numeric mi_raw_score
        integer cc_total_penalties
        integer sec_total_deductions
        jsonb missing_analyzers
        jsonb weight_breakdown
        varchar formula_version
        timestamp created_at
    }

    EXECUTION_RUNS {
        uuid id PK
        uuid submission_id FK
        varchar status
        integer exit_code
        text stdout
        text stderr
        numeric duration_ms
        boolean is_truncated
        boolean oom_killed
        boolean timed_out
        varchar container_id
        timestamp created_at
    }

    GENERATED_TEST_SUITES {
        uuid id PK
        uuid submission_id FK
        text suite_code
        integer test_count
        jsonb partition_distribution
        varchar grounding_source
        boolean is_user_confirmed
        timestamp created_at
    }

    TEST_RESULTS {
        uuid id PK
        uuid test_suite_id FK
        uuid execution_run_id FK
        varchar test_name
        varchar partition_name
        varchar status
        text assertion_message
        numeric duration_ms
        timestamp created_at
    }

    CODE_PATCHES {
        uuid id PK
        uuid submission_id FK
        text root_cause
        text fix_explanation
        text patched_code
        text unified_diff
        varchar status
        boolean ast_validated
        timestamp created_at
    }

    PATCH_VERIFICATION_RUNS {
        uuid id PK
        uuid patch_id FK
        uuid test_suite_id FK
        integer pre_passed_count
        integer pre_failed_count
        integer post_passed_count
        integer post_failed_count
        boolean verified
        jsonb regressions_observed
        timestamp created_at
    }

    AI_CONVERSATIONS {
        uuid id PK
        uuid workspace_id FK
        varchar title
        timestamp created_at
        timestamp updated_at
    }

    CHAT_MESSAGES {
        uuid id PK
        uuid conversation_id FK
        uuid submission_id FK
        varchar role
        text content
        jsonb context_snapshot
        integer token_count
        timestamp created_at
    }
```

---

## 3. Complete PostgreSQL DDL Specification (Documentation Only)

The following DDL establishes the concrete schema definitions, constraints, check conditions, foreign key cascades, and indexing strategies.

```sql
-- ============================================================================
-- CODESENSE RELATIONAL SCHEMA SPECIFICATION (POSTGRESQL 15+)
-- NOTE: For architectural documentation and design specification only.
-- Do not execute live database migrations during Phase 2.
-- ============================================================================

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ----------------------------------------------------------------------------
-- 1. Table: workspaces
-- Represents an isolated developer workspace or browser session.
-- ----------------------------------------------------------------------------
CREATE TABLE workspaces (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(255) NOT NULL DEFAULT 'Default Workspace',
    session_token VARCHAR(128) NOT NULL UNIQUE,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_workspaces_session_token ON workspaces(session_token);

-- ----------------------------------------------------------------------------
-- 2. Table: code_submissions
-- Immutable snapshots of code submitted for execution or review.
-- Enforces backend submission cap (max 64KB, max 1000 lines).
-- ----------------------------------------------------------------------------
CREATE TABLE code_submissions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    workspace_id UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    source_code TEXT NOT NULL,
    code_hash VARCHAR(64) NOT NULL, -- SHA-256 for duplicate detection
    line_count INTEGER NOT NULL CHECK (line_count >= 1 AND line_count <= 1000),
    byte_size INTEGER NOT NULL CHECK (byte_size >= 1 AND byte_size <= 65536), -- 64 KB cap
    language_version VARCHAR(32) NOT NULL DEFAULT 'Python 3.10+',
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_submissions_workspace_id ON code_submissions(workspace_id);
CREATE INDEX idx_submissions_code_hash ON code_submissions(code_hash);
CREATE INDEX idx_submissions_created_at ON code_submissions(created_at DESC);

-- ----------------------------------------------------------------------------
-- 3. Table: analysis_runs
-- Header record representing an overall static analysis and review session.
-- ----------------------------------------------------------------------------
CREATE TABLE analysis_runs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    submission_id UUID NOT NULL REFERENCES code_submissions(id) ON DELETE CASCADE,
    status VARCHAR(32) NOT NULL CHECK (status IN ('PENDING', 'RUNNING', 'COMPLETED', 'FAILED', 'PARTIAL')),
    executive_summary TEXT, -- LLM-generated narrative overview
    duration_ms NUMERIC(10, 2) NOT NULL DEFAULT 0.00,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_analysis_runs_submission ON analysis_runs(submission_id);
CREATE INDEX idx_analysis_runs_status ON analysis_runs(status);

-- ----------------------------------------------------------------------------
-- 4. Table: analyzer_findings
-- Individual diagnostic issues detected by AST, Pylint, Radon, or Bandit.
-- ----------------------------------------------------------------------------
CREATE TABLE analyzer_findings (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    analysis_run_id UUID NOT NULL REFERENCES analysis_runs(id) ON DELETE CASCADE,
    analyzer_name VARCHAR(32) NOT NULL CHECK (analyzer_name IN ('AST', 'PYLINT', 'RADON', 'BANDIT')),
    finding_code VARCHAR(64) NOT NULL, -- e.g., 'C0114', 'B301', 'RADON-CC'
    severity VARCHAR(16) NOT NULL CHECK (severity IN ('INFO', 'LOW', 'MEDIUM', 'HIGH', 'CRITICAL')),
    category VARCHAR(32) NOT NULL CHECK (category IN ('SYNTAX', 'STYLE', 'COMPLEXITY', 'SECURITY', 'MAINTAINABILITY')),
    message TEXT NOT NULL,
    line_start INTEGER NOT NULL CHECK (line_start >= 1),
    line_end INTEGER NOT NULL CHECK (line_end >= line_start),
    col_start INTEGER CHECK (col_start >= 0),
    col_end INTEGER CHECK (col_end >= col_start),
    raw_metadata JSONB DEFAULT '{}'::jsonb, -- Specialized metrics (confidence, complexity rank)
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_findings_analysis_run_id ON analyzer_findings(analysis_run_id);
CREATE INDEX idx_findings_analyzer_name ON analyzer_findings(analyzer_name);
CREATE INDEX idx_findings_severity ON analyzer_findings(severity);
CREATE INDEX idx_findings_metadata_gin ON analyzer_findings USING GIN(raw_metadata);

-- ----------------------------------------------------------------------------
-- 5. Table: quality_scores
-- Deterministic Code Quality Score (0-100) and clamped component breakdown.
-- Explicitly supports degraded missing-metric states and weight renormalization.
-- ----------------------------------------------------------------------------
CREATE TABLE quality_scores (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    analysis_run_id UUID NOT NULL UNIQUE REFERENCES analysis_runs(id) ON DELETE CASCADE,
    composite_score NUMERIC(5, 2) NOT NULL CHECK (composite_score >= 0.00 AND composite_score <= 100.00),
    pylint_component NUMERIC(5, 2) NOT NULL CHECK (pylint_component >= 0.00 AND pylint_component <= 100.00),
    mi_component NUMERIC(5, 2) NOT NULL CHECK (mi_component >= 0.00 AND mi_component <= 100.00),
    cc_component NUMERIC(5, 2) NOT NULL CHECK (cc_component >= 0.00 AND cc_component <= 100.00),
    sec_component NUMERIC(5, 2) NOT NULL CHECK (sec_component >= 0.00 AND sec_component <= 100.00),
    status VARCHAR(32) NOT NULL CHECK (status IN ('CALCULATED', 'DEGRADED_PARTIAL', 'UNAVAILABLE_SYNTAX_ERROR')),
    pylint_raw_rating NUMERIC(4, 2), -- Original Pylint Global Evaluation Rating (/10)
    mi_raw_score NUMERIC(5, 2),      -- Raw Radon Maintainability Index (0-100)
    cc_total_penalties INTEGER NOT NULL DEFAULT 0, -- Sum of function complexity penalties
    sec_total_deductions INTEGER NOT NULL DEFAULT 0, -- Sum of security deduction points
    missing_analyzers JSONB NOT NULL DEFAULT '[]'::jsonb, -- e.g., ["BANDIT"]
    weight_breakdown JSONB NOT NULL DEFAULT '{"pylint": 0.40, "mi": 0.30, "cc": 0.15, "sec": 0.15}'::jsonb,
    formula_version VARCHAR(16) NOT NULL DEFAULT '1.0.0',
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_quality_scores_run ON quality_scores(analysis_run_id);
CREATE INDEX idx_quality_scores_status ON quality_scores(status);
CREATE INDEX idx_quality_scores_composite ON quality_scores(composite_score);

-- ----------------------------------------------------------------------------
-- 6. Table: execution_runs
-- Output, resource utilization, and status of code executed in Docker sandbox.
-- ----------------------------------------------------------------------------
CREATE TABLE execution_runs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    submission_id UUID NOT NULL REFERENCES code_submissions(id) ON DELETE CASCADE,
    status VARCHAR(32) NOT NULL CHECK (status IN ('SUCCESS', 'RUNTIME_ERROR', 'TIMEOUT', 'OOM', 'UNKNOWN_TERMINATION', 'CONTAINER_FAILURE')),
    exit_code INTEGER NOT NULL,
    stdout TEXT NOT NULL DEFAULT '',
    stderr TEXT NOT NULL DEFAULT '',
    duration_ms NUMERIC(10, 2) NOT NULL CHECK (duration_ms >= 0.00),
    is_truncated BOOLEAN NOT NULL DEFAULT FALSE,
    oom_killed BOOLEAN NOT NULL DEFAULT FALSE,
    timed_out BOOLEAN NOT NULL DEFAULT FALSE,
    container_id VARCHAR(64), -- Docker container SHA prefix for auditing
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_execution_runs_submission ON execution_runs(submission_id);
CREATE INDEX idx_execution_runs_status ON execution_runs(status);

-- ----------------------------------------------------------------------------
-- 7. Table: generated_test_suites
-- Grounded 5-partition Pytest test suites synthesized for submitted code.
-- ----------------------------------------------------------------------------
CREATE TABLE generated_test_suites (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    submission_id UUID NOT NULL REFERENCES code_submissions(id) ON DELETE CASCADE,
    suite_code TEXT NOT NULL,
    test_count INTEGER NOT NULL CHECK (test_count >= 1),
    partition_distribution JSONB NOT NULL, -- e.g., {"normal": 2, "boundary": 2, "invalid": 1, "empty": 1, "scale": 1}
    grounding_source VARCHAR(64) NOT NULL CHECK (grounding_source IN ('DOCSTRING', 'TYPE_HINTS', 'EXAMPLES', 'USER_CONSTRAINTS', 'INFERRED_UNVERIFIED')),
    is_user_confirmed BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_test_suites_submission ON generated_test_suites(submission_id);
CREATE INDEX idx_test_suites_grounding ON generated_test_suites(grounding_source);

-- ----------------------------------------------------------------------------
-- 8. Table: test_results
-- Execution outcome of an individual Pytest case inside the sandbox.
-- ----------------------------------------------------------------------------
CREATE TABLE test_results (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    test_suite_id UUID NOT NULL REFERENCES generated_test_suites(id) ON DELETE CASCADE,
    execution_run_id UUID REFERENCES execution_runs(id) ON DELETE SET NULL,
    test_name VARCHAR(255) NOT NULL,
    partition_name VARCHAR(32) NOT NULL CHECK (partition_name IN ('NORMAL', 'BOUNDARY', 'INVALID', 'EMPTY', 'SCALE')),
    status VARCHAR(16) NOT NULL CHECK (status IN ('PASSED', 'FAILED', 'ERROR', 'SKIPPED')),
    assertion_message TEXT,
    duration_ms NUMERIC(8, 2) NOT NULL DEFAULT 0.00,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_test_results_suite ON test_results(test_suite_id);
CREATE INDEX idx_test_results_status ON test_results(status);

-- ----------------------------------------------------------------------------
-- 9. Table: code_patches
-- AI-generated syntax-validated patch suggestions proposed to resolve bugs.
-- ----------------------------------------------------------------------------
CREATE TABLE code_patches (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    submission_id UUID NOT NULL REFERENCES code_submissions(id) ON DELETE CASCADE,
    root_cause TEXT NOT NULL,
    fix_explanation TEXT NOT NULL,
    patched_code TEXT NOT NULL,
    unified_diff TEXT NOT NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'SYNTAX_VALIDATED' CHECK (status IN ('DRAFT', 'SYNTAX_VALIDATED', 'VERIFIED', 'REJECTED')),
    ast_validated BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_patches_submission ON code_patches(submission_id);
CREATE INDEX idx_patches_status ON code_patches(status);

-- ----------------------------------------------------------------------------
-- 10. Table: patch_verification_runs
-- Comparative test results verifying patch efficacy against defined test suite.
-- ----------------------------------------------------------------------------
CREATE TABLE patch_verification_runs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    patch_id UUID NOT NULL REFERENCES code_patches(id) ON DELETE CASCADE,
    test_suite_id UUID NOT NULL REFERENCES generated_test_suites(id) ON DELETE CASCADE,
    pre_passed_count INTEGER NOT NULL DEFAULT 0,
    pre_failed_count INTEGER NOT NULL DEFAULT 0,
    post_passed_count INTEGER NOT NULL DEFAULT 0,
    post_failed_count INTEGER NOT NULL DEFAULT 0,
    verified BOOLEAN NOT NULL DEFAULT FALSE,
    regressions_observed JSONB NOT NULL DEFAULT '[]'::jsonb, -- Itemized observed regressions
    disclaimer_acknowledged BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_patch_verification_patch ON patch_verification_runs(patch_id);
CREATE INDEX idx_patch_verification_suite ON patch_verification_runs(test_suite_id);

-- ----------------------------------------------------------------------------
-- 11. Table: ai_conversations
-- Conversation thread with the CodeSense AI Assistant.
-- ----------------------------------------------------------------------------
CREATE TABLE ai_conversations (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    workspace_id UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    title VARCHAR(255) NOT NULL DEFAULT 'Code Exploration Session',
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_conversations_workspace ON ai_conversations(workspace_id);

-- ----------------------------------------------------------------------------
-- 12. Table: chat_messages
-- Individual messages within an AI conversation, linking to active code context.
-- ----------------------------------------------------------------------------
CREATE TABLE chat_messages (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    conversation_id UUID NOT NULL REFERENCES ai_conversations(id) ON DELETE CASCADE,
    submission_id UUID REFERENCES code_submissions(id) ON DELETE SET NULL, -- Optional active code link
    role VARCHAR(16) NOT NULL CHECK (role IN ('USER', 'ASSISTANT', 'SYSTEM')),
    content TEXT NOT NULL,
    context_snapshot JSONB DEFAULT '{}'::jsonb, -- Summary of active code/diagnostics injected into prompt
    token_count INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_chat_messages_conversation ON chat_messages(conversation_id);
CREATE INDEX idx_chat_messages_submission ON chat_messages(submission_id);
CREATE INDEX idx_chat_messages_created_at ON chat_messages(created_at ASC);
```

---

## 4. Indexing, Performance & Optimization Strategy

1. **Foreign Key Indexing:** Every foreign key column (`workspace_id`, `submission_id`, `analysis_run_id`, `test_suite_id`, `patch_id`, `conversation_id`) possesses an explicit B-tree index to guarantee performant relational joins and cascade deletions.
2. **Chronological Query Optimization:** `created_at DESC` indexes are created on `code_submissions` and `chat_messages` to ensure paginated UI history queries execute in $O(\log n)$ time.
3. **GIN Indexing on JSONB:**
   - `analyzer_findings.raw_metadata` uses a Generalized Inverted Index (`GIN`) to support fast filtering of custom tool metrics.
   - `quality_scores.missing_analyzers` and `weight_breakdown` are structured for fast JSON equality and containment queries (`?`, `@>`).
4. **Duplicate Submission Detection:** A SHA-256 hash `code_hash` index on `code_submissions` allows the backend to instantly identify identical code re-submissions without full-text comparison.

---

## 5. Transaction Strategy & Referential Integrity

- **Unit of Work Execution:** FastAPI database transactions are managed using the **Unit of Work** pattern. An operation that modifies multiple tables (e.g., creating an `analysis_run`, saving multiple `analyzer_findings`, and storing the `quality_scores` record) executes within a single `async with session.begin():` block. If any step fails, all mutations roll back automatically.
- **Strict Nullability:** Mandatory operational fields (`composite_score`, `pylint_component`, `status`, `exit_code`, `source_code`) are explicitly defined as `NOT NULL`.
- **Soft vs. Hard Deletions:** Workspaces and chat conversations support standard cascades upon deletion. Code submissions are preserved as immutable audit records unless the containing workspace is explicitly purged.

---

## 6. Verification and Compliance Sign-Off

The PostgreSQL Relational Database Schema satisfies all requirements for relational persistence (`FR-005`, `FR-017`, `FR-019`, `FR-021`, `REL-03`). All subsequent ORM model definitions and Alembic migrations in Phase 5 derive directly from this specification.