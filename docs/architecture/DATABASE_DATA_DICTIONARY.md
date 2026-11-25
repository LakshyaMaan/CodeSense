# DATABASE DATA DICTIONARY: CODESENSE

**Document ID:** ARCH-005  
**Project:** CodeSense — A Generative AI-Based Intelligent Code Review, Debugging and Explanation Assistant  
**Author:** Senior Software Architect, Database Architect & Backend Systems Designer  
**Status:** Approved Architectural Baseline  
**Phase:** Phase 02 — System Architecture and Database Design  
**Date:** 2026-11-25  

---

## 1. Data Dictionary Overview

This data dictionary provides an exhaustive, column-by-column reference for all 12 relational tables comprising the CodeSense PostgreSQL database schema. It documents exact data types, constraints, default values, index associations, and operational semantics.

---

## 2. Table Specifications

### 2.1 Table: `workspaces`
Represents an isolated developer workspace, student account context, or browser session.

| Column Name | PostgreSQL Data Type | PK/FK | Nullable | Default Value | Constraints & Indexes | Description & Business Purpose | Sample Value |
|---|---|---|---|---|---|---|---|
| `id` | `UUID` | PK | No | `uuid_generate_v4()` | Primary Key | Unique immutable workspace identifier. | `a0eebc99-9c0b-4ef8-bb6d-6bb9bd380a11` |
| `name` | `VARCHAR(255)` | - | No | `'Default Workspace'` | None | Human-readable name assigned to the workspace. | `Python CS101 Lab 3` |
| `session_token` | `VARCHAR(128)` | - | No | None | Unique, Index (`idx_workspaces_session_token`) | Secret token generated for client session binding. | `sess_9f83ab41c8e742...` |
| `created_at` | `TIMESTAMPTZ` | - | No | `CURRENT_TIMESTAMP` | None | Timestamp of workspace initialization. | `2026-11-25 14:30:00+00` |
| `updated_at` | `TIMESTAMPTZ` | - | No | `CURRENT_TIMESTAMP` | None | Timestamp of latest workspace update. | `2026-11-25 14:35:12+00` |

---

### 2.2 Table: `code_submissions`
Immutable historical snapshot of Python source code submitted for execution, static review, or test generation.

| Column Name | PostgreSQL Data Type | PK/FK | Nullable | Default Value | Constraints & Indexes | Description & Business Purpose | Sample Value |
|---|---|---|---|---|---|---|---|
| `id` | `UUID` | PK | No | `uuid_generate_v4()` | Primary Key | Unique submission identifier. | `b1eebc99-9c0b-4ef8-bb6d-6bb9bd380a22` |
| `workspace_id` | `UUID` | FK | No | None | FK to `workspaces(id)` ON DELETE CASCADE, Index | Parent workspace ownership. | `a0eebc99-9c0b-4ef8-bb6d-6bb9bd380a11` |
| `source_code` | `TEXT` | - | No | None | None | Full Python source code submitted by user. | `def add(a, b):\n    return a + b` |
| `code_hash` | `VARCHAR(64)` | - | No | None | Index (`idx_submissions_code_hash`) | SHA-256 digest of `source_code` for duplicate detection. | `e3b0c44298fc1c149afb...` |
| `line_count` | `INTEGER` | - | No | None | `CHECK (line_count BETWEEN 1 AND 1000)` | Number of lines of code submitted (max 1,000 cap). | `42` |
| `byte_size` | `INTEGER` | - | No | None | `CHECK (byte_size BETWEEN 1 AND 65536)` | Total payload size in bytes (max 64 KB cap). | `1420` |
| `language_version` | `VARCHAR(32)` | - | No | `'Python 3.10+'` | None | Target Python runtime version. | `Python 3.10+` |
| `created_at` | `TIMESTAMPTZ` | - | No | `CURRENT_TIMESTAMP` | Index (`idx_submissions_created_at DESC`) | Submission timestamp for timeline ordering. | `2026-11-25 14:31:00+00` |

---

### 2.3 Table: `analysis_runs`
Header record representing an overall static code review and quality analysis execution.

| Column Name | PostgreSQL Data Type | PK/FK | Nullable | Default Value | Constraints & Indexes | Description & Business Purpose | Sample Value |
|---|---|---|---|---|---|---|---|
| `id` | `UUID` | PK | No | `uuid_generate_v4()` | Primary Key | Unique analysis run identifier. | `c2eebc99-9c0b-4ef8-bb6d-6bb9bd380a33` |
| `submission_id` | `UUID` | FK | No | None | FK to `code_submissions(id)` ON DELETE CASCADE, Index | Analyzed code submission snapshot. | `b1eebc99-9c0b-4ef8-bb6d-6bb9bd380a22` |
| `status` | `VARCHAR(32)` | - | No | None | `CHECK (status IN ('PENDING', 'RUNNING', 'COMPLETED', 'FAILED', 'PARTIAL'))`, Index | Lifecycle execution state of analysis orchestrator. | `COMPLETED` |
| `executive_summary`| `TEXT` | - | Yes | None | None | Generative AI-synthesized qualitative review summary. | `The code implements a binary search...` |
| `duration_ms` | `NUMERIC(10, 2)` | - | No | `0.00` | None | Total static analysis wall-clock duration in milliseconds. | `452.30` |
| `created_at` | `TIMESTAMPTZ` | - | No | `CURRENT_TIMESTAMP` | None | Timestamp when analysis commenced. | `2026-11-25 14:31:02+00` |

---

### 2.4 Table: `analyzer_findings`
Discrete diagnostic issues identified by AST, Pylint, Radon, or Bandit with line/column coordinates.

| Column Name | PostgreSQL Data Type | PK/FK | Nullable | Default Value | Constraints & Indexes | Description & Business Purpose | Sample Value |
|---|---|---|---|---|---|---|---|
| `id` | `UUID` | PK | No | `uuid_generate_v4()` | Primary Key | Unique diagnostic finding identifier. | `d3eebc99-9c0b-4ef8-bb6d-6bb9bd380a44` |
| `analysis_run_id` | `UUID` | FK | No | None | FK to `analysis_runs(id)` ON DELETE CASCADE, Index | Associated analysis execution run. | `c2eebc99-9c0b-4ef8-bb6d-6bb9bd380a33` |
| `analyzer_name` | `VARCHAR(32)` | - | No | None | `CHECK (analyzer_name IN ('AST', 'PYLINT', 'RADON', 'BANDIT'))`, Index | Deterministic tool that detected the finding. | `PYLINT` |
| `finding_code` | `VARCHAR(64)` | - | No | None | None | Standard linter diagnostic code or rule ID. | `W0612` (unused-variable) |
| `severity` | `VARCHAR(16)` | - | No | None | `CHECK (severity IN ('INFO', 'LOW', 'MEDIUM', 'HIGH', 'CRITICAL'))`, Index | Finding severity rating. | `MEDIUM` |
| `category` | `VARCHAR(32)` | - | No | None | `CHECK (category IN ('SYNTAX', 'STYLE', 'COMPLEXITY', 'SECURITY', 'MAINTAINABILITY'))` | Categorical classification for UI grouping. | `STYLE` |
| `message` | `TEXT` | - | No | None | None | Human-readable explanation of the issue. | `Unused variable 'temp_result'` |
| `line_start` | `INTEGER` | - | No | None | `CHECK (line_start >= 1)` | Starting line coordinate in source code. | `14` |
| `line_end` | `INTEGER` | - | No | None | `CHECK (line_end >= line_start)` | Ending line coordinate in source code. | `14` |
| `col_start` | `INTEGER` | - | Yes | None | `CHECK (col_start >= 0)` | Starting column offset. | `4` |
| `col_end` | `INTEGER` | - | Yes | None | `CHECK (col_end >= col_start)` | Ending column offset. | `15` |
| `raw_metadata` | `JSONB` | - | Yes | `'{}'::jsonb` | GIN Index (`idx_findings_metadata_gin`) | Flexible tool metadata (e.g., confidence, CC rank). | `{"confidence": "HIGH"}` |
| `created_at` | `TIMESTAMPTZ` | - | No | `CURRENT_TIMESTAMP` | None | Timestamp of issue detection. | `2026-11-25 14:31:03+00` |

---

### 2.5 Table: `quality_scores`
Deterministic Code Quality Score ($Q \in [0, 100]$), component breakdown, and degraded status logging.

| Column Name | PostgreSQL Data Type | PK/FK | Nullable | Default Value | Constraints & Indexes | Description & Business Purpose | Sample Value |
|---|---|---|---|---|---|---|---|
| `id` | `UUID` | PK | No | `uuid_generate_v4()` | Primary Key | Unique quality score record identifier. | `e4eebc99-9c0b-4ef8-bb6d-6bb9bd380a55` |
| `analysis_run_id` | `UUID` | FK | No | None | FK to `analysis_runs(id)` ON DELETE CASCADE, Unique, Index | One-to-one relationship with analysis run. | `c2eebc99-9c0b-4ef8-bb6d-6bb9bd380a33` |
| `composite_score` | `NUMERIC(5, 2)` | - | No | None | `CHECK (composite_score BETWEEN 0.00 AND 100.00)`, Index | Final bounded Code Quality Score ($Q$). | `84.50` |
| `pylint_component`| `NUMERIC(5, 2)` | - | No | None | `CHECK (pylint_component BETWEEN 0.00 AND 100.00)` | Clamped Pylint score ($S_{\text{pylint}}$). | `88.00` |
| `mi_component` | `NUMERIC(5, 2)` | - | No | None | `CHECK (mi_component BETWEEN 0.00 AND 100.00)` | Clamped Maintainability Index ($S_{\text{mi}}$). | `76.50` |
| `cc_component` | `NUMERIC(5, 2)` | - | No | None | `CHECK (cc_component BETWEEN 0.00 AND 100.00)` | Clamped Complexity score ($S_{\text{cc}}$). | `90.00` |
| `sec_component` | `NUMERIC(5, 2)` | - | No | None | `CHECK (sec_component BETWEEN 0.00 AND 100.00)` | Clamped Security score ($S_{\text{sec}}$). | `100.00` |
| `status` | `VARCHAR(32)` | - | No | None | `CHECK (status IN ('CALCULATED', 'DEGRADED_PARTIAL', 'UNAVAILABLE_SYNTAX_ERROR'))`, Index | State indicating whether score is normal or degraded. | `CALCULATED` |
| `pylint_raw_rating`| `NUMERIC(4, 2)`| - | Yes | None | None | Raw Pylint Global Evaluation Rating (/10). | `8.80` |
| `mi_raw_score` | `NUMERIC(5, 2)` | - | Yes | None | None | Raw Radon Maintainability Index (0–100 scale). | `76.50` |
| `cc_total_penalties`| `INTEGER` | - | No | `0` | None | Total complexity penalty points deducted. | `10` |
| `sec_total_deductions`| `INTEGER` | - | No | `0` | None | Total security deduction points deducted. | `0` |
| `missing_analyzers`| `JSONB` | - | No | `'[]'::jsonb` | None | List of failed analyzers triggering degraded state. | `[]` |
| `weight_breakdown`| `JSONB` | - | No | Standard weights JSON | None | Normalized weights used for computation. | `{"pylint": 0.4, "mi": 0.3...}` |
| `formula_version` | `VARCHAR(16)` | - | No | `'1.0.0'` | None | Version of published mathematical formula. | `1.0.0` |
| `created_at` | `TIMESTAMPTZ` | - | No | `CURRENT_TIMESTAMP` | None | Timestamp of score computation. | `2026-11-25 14:31:03+00` |

---

### 2.6 Table: `execution_runs`
Runtime execution traces, outputs, and exit classifications from Docker execution containers.

| Column Name | PostgreSQL Data Type | PK/FK | Nullable | Default Value | Constraints & Indexes | Description & Business Purpose | Sample Value |
|---|---|---|---|---|---|---|---|
| `id` | `UUID` | PK | No | `uuid_generate_v4()` | Primary Key | Unique execution run identifier. | `f5eebc99-9c0b-4ef8-bb6d-6bb9bd380a66` |
| `submission_id` | `UUID` | FK | No | None | FK to `code_submissions(id)` ON DELETE CASCADE, Index | Code submission that was executed. | `b1eebc99-9c0b-4ef8-bb6d-6bb9bd380a22` |
| `status` | `VARCHAR(32)` | - | No | None | `CHECK (status IN ('SUCCESS', 'RUNTIME_ERROR', 'TIMEOUT', 'OOM', 'UNKNOWN_TERMINATION', 'CONTAINER_FAILURE'))`, Index | Verified operational termination status. | `SUCCESS` |
| `exit_code` | `INTEGER` | - | No | None | None | Linux process exit code returned by container. | `0` |
| `stdout` | `TEXT` | - | No | `''` | None | Captured standard output stream (capped at 64 KB). | `Result: 42\n` |
| `stderr` | `TEXT` | - | No | `''` | None | Captured standard error stream (traceback). | `''` |
| `duration_ms` | `NUMERIC(10, 2)` | - | No | None | `CHECK (duration_ms >= 0.00)` | Wall-clock execution duration in milliseconds. | `312.45` |
| `is_truncated` | `BOOLEAN` | - | No | `FALSE` | None | True if stdout/stderr exceeded 64 KB and was truncated. | `false` |
| `oom_killed` | `BOOLEAN` | - | No | `FALSE` | None | True if Docker `State.OOMKilled == true`. | `false` |
| `timed_out` | `BOOLEAN` | - | No | `FALSE` | None | True if supervisor timer exceeded 5.0s / 5.5s. | `false` |
| `container_id` | `VARCHAR(64)` | - | Yes | None | None | Ephemeral Docker container ID SHA prefix. | `a82fbc19c012...` |
| `created_at` | `TIMESTAMPTZ` | - | No | `CURRENT_TIMESTAMP` | None | Timestamp when container execution was dispatched. | `2026-11-25 14:32:00+00` |

---

### 2.7 Table: `generated_test_suites`
Structured Pytest unit test suites generated for submitted Python code.

| Column Name | PostgreSQL Data Type | PK/FK | Nullable | Default Value | Constraints & Indexes | Description & Business Purpose | Sample Value |
|---|---|---|---|---|---|---|---|
| `id` | `UUID` | PK | No | `uuid_generate_v4()` | Primary Key | Unique test suite identifier. | `06eebc99-9c0b-4ef8-bb6d-6bb9bd380a77` |
| `submission_id` | `UUID` | FK | No | None | FK to `code_submissions(id)` ON DELETE CASCADE, Index | Code submission targeted by the tests. | `b1eebc99-9c0b-4ef8-bb6d-6bb9bd380a22` |
| `suite_code` | `TEXT` | - | No | None | None | Full Python source code of the Pytest suite. | `import pytest\nfrom script import add...` |
| `test_count` | `INTEGER` | - | No | None | `CHECK (test_count >= 1)` | Total number of test functions in the suite. | `5` |
| `partition_distribution` | `JSONB` | - | No | None | None | Distribution of tests across the 5 partitions. | `{"normal": 2, "boundary": 1...}` |
| `grounding_source` | `VARCHAR(64)` | - | No | None | `CHECK (grounding_source IN ('DOCSTRING', 'TYPE_HINTS', 'EXAMPLES', 'USER_CONSTRAINTS', 'INFERRED_UNVERIFIED'))`, Index | Primary grounding source used for expected outputs. | `DOCSTRING` |
| `is_user_confirmed` | `BOOLEAN` | - | No | `FALSE` | None | True if user explicitly confirmed inferred tests. | `true` |
| `created_at` | `TIMESTAMPTZ` | - | No | `CURRENT_TIMESTAMP` | None | Timestamp of test suite generation. | `2026-11-25 14:33:00+00` |

---

### 2.8 Table: `test_results`
Individual test case execution outcomes inside the Docker sandbox.

| Column Name | PostgreSQL Data Type | PK/FK | Nullable | Default Value | Constraints & Indexes | Description & Business Purpose | Sample Value |
|---|---|---|---|---|---|---|---|
| `id` | `UUID` | PK | No | `uuid_generate_v4()` | Primary Key | Unique test result identifier. | `17eebc99-9c0b-4ef8-bb6d-6bb9bd380a88` |
| `test_suite_id` | `UUID` | FK | No | None | FK to `generated_test_suites(id)` ON DELETE CASCADE, Index | Associated parent test suite. | `06eebc99-9c0b-4ef8-bb6d-6bb9bd380a77` |
| `execution_run_id` | `UUID` | FK | Yes | None | FK to `execution_runs(id)` ON DELETE SET NULL | Associated execution container run. | `f5eebc99-9c0b-4ef8-bb6d-6bb9bd380a66` |
| `test_name` | `VARCHAR(255)` | - | No | None | None | Name of the test function. | `test_add_normal_values` |
| `partition_name` | `VARCHAR(32)` | - | No | None | `CHECK (partition_name IN ('NORMAL', 'BOUNDARY', 'INVALID', 'EMPTY', 'SCALE'))` | Input partition category of the test case. | `NORMAL` |
| `status` | `VARCHAR(16)` | - | No | None | `CHECK (status IN ('PASSED', 'FAILED', 'ERROR', 'SKIPPED'))`, Index | Individual test outcome. | `PASSED` |
| `assertion_message`| `TEXT` | - | Yes | None | None | Captured diff/assertion failure message if failed. | `assert 5 == 6` |
| `duration_ms` | `NUMERIC(8, 2)` | - | No | `0.00` | None | Execution duration of the single test in ms. | `12.50` |
| `created_at` | `TIMESTAMPTZ` | - | No | `CURRENT_TIMESTAMP` | None | Timestamp of result recording. | `2026-11-25 14:33:15+00` |

---

### 2.9 Table: `code_patches`
AI-generated, syntax-validated replacement patch suggestions.

| Column Name | PostgreSQL Data Type | PK/FK | Nullable | Default Value | Constraints & Indexes | Description & Business Purpose | Sample Value |
|---|---|---|---|---|---|---|---|
| `id` | `UUID` | PK | No | `uuid_generate_v4()` | Primary Key | Unique patch proposal identifier. | `28eebc99-9c0b-4ef8-bb6d-6bb9bd380a99` |
| `submission_id` | `UUID` | FK | No | None | FK to `code_submissions(id)` ON DELETE CASCADE, Index | Target buggy submission snapshot. | `b1eebc99-9c0b-4ef8-bb6d-6bb9bd380a22` |
| `root_cause` | `TEXT` | - | No | None | None | Explanation of identified exception or flaw. | `IndexError caused by off-by-one loop limit.` |
| `fix_explanation` | `TEXT` | - | No | None | None | Narrative describing changes made in patch. | `Adjusted range(len(arr) + 1) to range(len(arr)).` |
| `patched_code` | `TEXT` | - | No | None | None | Full replacement Python source code. | `def search(arr):\n    for i in range(len(arr)):...` |
| `unified_diff` | `TEXT` | - | No | None | None | Standard unified diff representation. | `--- a/script.py\n+++ b/script.py...` |
| `status` | `VARCHAR(32)` | - | No | `'SYNTAX_VALIDATED'` | `CHECK (status IN ('DRAFT', 'SYNTAX_VALIDATED', 'VERIFIED', 'REJECTED'))`, Index | Verification status of the patch. | `SYNTAX_VALIDATED` |
| `ast_validated` | `BOOLEAN` | - | No | `TRUE` | None | True if `ast.parse(patched_code)` succeeded. | `true` |
| `created_at` | `TIMESTAMPTZ` | - | No | `CURRENT_TIMESTAMP` | None | Timestamp when patch was generated. | `2026-11-25 14:34:00+00` |

---

### 2.10 Table: `patch_verification_runs`
Comparative test evaluation records comparing pre-patch and post-patch test satisfaction.

| Column Name | PostgreSQL Data Type | PK/FK | Nullable | Default Value | Constraints & Indexes | Description & Business Purpose | Sample Value |
|---|---|---|---|---|---|---|---|
| `id` | `UUID` | PK | No | `uuid_generate_v4()` | Primary Key | Unique verification run identifier. | `39eebc99-9c0b-4ef8-bb6d-6bb9bd380aaa` |
| `patch_id` | `UUID` | FK | No | None | FK to `code_patches(id)` ON DELETE CASCADE, Index | Code patch evaluated. | `28eebc99-9c0b-4ef8-bb6d-6bb9bd380a99` |
| `test_suite_id` | `UUID` | FK | No | None | FK to `generated_test_suites(id)` ON DELETE CASCADE, Index | Test suite executed for evaluation. | `06eebc99-9c0b-4ef8-bb6d-6bb9bd380a77` |
| `pre_passed_count` | `INTEGER` | - | No | `0` | None | Tests passing prior to patch application. | `2` |
| `pre_failed_count` | `INTEGER` | - | No | `0` | None | Tests failing prior to patch application. | `1` |
| `post_passed_count`| `INTEGER` | - | No | `0` | None | Tests passing after patch application. | `3` |
| `post_failed_count`| `INTEGER` | - | No | `0` | None | Tests failing after patch application. | `0` |
| `verified` | `BOOLEAN` | - | No | `FALSE` | None | True if previously failing tests now pass. | `true` |
| `regressions_observed` | `JSONB` | - | No | `'[]'::jsonb` | None | Itemized list of previously passing tests that failed. | `[]` |
| `disclaimer_acknowledged`| `BOOLEAN` | - | No | `TRUE` | None | System flag acknowledging empirical test limitations. | `true` |
| `created_at` | `TIMESTAMPTZ` | - | No | `CURRENT_TIMESTAMP` | None | Timestamp of patch verification. | `2026-11-25 14:34:30+00` |

---

### 2.11 Table: `ai_conversations`
Persistent conversation threads between the developer and the CodeSense AI Assistant.

| Column Name | PostgreSQL Data Type | PK/FK | Nullable | Default Value | Constraints & Indexes | Description & Business Purpose | Sample Value |
|---|---|---|---|---|---|---|---|
| `id` | `UUID` | PK | No | `uuid_generate_v4()` | Primary Key | Unique conversation identifier. | `4aeebc99-9c0b-4ef8-bb6d-6bb9bd380abb` |
| `workspace_id` | `UUID` | FK | No | None | FK to `workspaces(id)` ON DELETE CASCADE, Index | Workspace context for this conversation. | `a0eebc99-9c0b-4ef8-bb6d-6bb9bd380a11` |
| `title` | `VARCHAR(255)` | - | No | `'Code Exploration Session'` | None | Auto-generated or user-assigned thread title. | `Debugging Index Error in quicksort` |
| `created_at` | `TIMESTAMPTZ` | - | No | `CURRENT_TIMESTAMP` | None | Timestamp when chat thread was created. | `2026-11-25 14:35:00+00` |
| `updated_at` | `TIMESTAMPTZ` | - | No | `CURRENT_TIMESTAMP` | None | Timestamp of latest message in thread. | `2026-11-25 14:36:10+00` |

---

### 2.12 Table: `chat_messages`
Individual conversational messages with metadata linking them to active code snapshots.

| Column Name | PostgreSQL Data Type | PK/FK | Nullable | Default Value | Constraints & Indexes | Description & Business Purpose | Sample Value |
|---|---|---|---|---|---|---|---|
| `id` | `UUID` | PK | No | `uuid_generate_v4()` | Primary Key | Unique message identifier. | `5beebc99-9c0b-4ef8-bb6d-6bb9bd380acc` |
| `conversation_id` | `UUID` | FK | No | None | FK to `ai_conversations(id)` ON DELETE CASCADE, Index | Parent conversation thread. | `4aeebc99-9c0b-4ef8-bb6d-6bb9bd380abb` |
| `submission_id` | `UUID` | FK | Yes | None | FK to `code_submissions(id)` ON DELETE SET NULL, Index | Active code submission snapshot referenced by prompt. | `b1eebc99-9c0b-4ef8-bb6d-6bb9bd380a22` |
| `role` | `VARCHAR(16)` | - | No | None | `CHECK (role IN ('USER', 'ASSISTANT', 'SYSTEM'))` | Speaker role in dialogue. | `USER` |
| `content` | `TEXT` | - | No | None | None | Message content text (Markdown format). | `Why does line 12 raise an IndexError?` |
| `context_snapshot`| `JSONB` | - | Yes | `'{}'::jsonb` | None | Snapshot of injected context tokens for reproducibility. | `{"selected_lines": [12, 13]}` |
| `token_count` | `INTEGER` | - | No | `0` | None | Approximate token count of message. | `18` |
| `created_at` | `TIMESTAMPTZ` | - | No | `CURRENT_TIMESTAMP` | Index (`idx_chat_messages_created_at ASC`) | Message timestamp for chronological rendering. | `2026-11-25 14:35:05+00` |

---

## 3. Data Dictionary Integrity and Consistency Verification

1. **Foreign Key Integrity:** All relationships between parent entities (`workspaces`, `code_submissions`, `analysis_runs`, `generated_test_suites`, `code_patches`, `ai_conversations`) and child records are strictly mapped with explicit `ON DELETE CASCADE` or `ON DELETE SET NULL` semantics.
2. **Deterministic Quality Score Mapping:** The `quality_scores` table explicitly preserves all four component scores, raw analyzer ratings, penalty deductions, missing metric flags, and formula versions.
3. **Execution Diagnostics Mapping:** The `execution_runs` table explicitly preserves status, exit codes, durations, truncation flags, OOM flags, and timeout flags.
4. **Boundary Compliance:** Line count and payload size limits are enforced via check constraints (`CHECK (line_count <= 1000)` and `CHECK (byte_size <= 65536)`).

This data dictionary serves as the authoritative technical reference for all database implementations in Phase 5.