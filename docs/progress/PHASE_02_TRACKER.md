# PHASE 02 – SYSTEM ARCHITECTURE AND DATABASE DESIGN

## Phase Information

- **Status:** Completed
- **Start Date:** 2026-11-25
- **Completion Date:** 2026-11-26

---

## Objectives

1. Design the high-level decoupled three-tier system architecture (Frontend, FastAPI Orchestrator, Analysis & Execution Services).
2. Specify the containerized Docker execution harness architecture and sandbox boundaries.
3. Formulate the complete PostgreSQL relational schema (tables, constraints, foreign keys, indexes), explicitly modeling quality score records, individual analyzer findings, metric breakdowns, and degraded score states.
4. Specify the RESTful API and WebSocket / SSE contracts with OpenAPI schemas.
5. Define the Generative AI orchestration pipeline and prompt template specifications.
6. Design the transparent Code Quality scoring engine data models.
7. Define the context assembly pipeline for the conversational AI Assistant.
8. Analyze and resolve ADR-01: Deployment and User Model (Single-user local vs. Multi-user hosted application with authentication), documenting architectural trade-offs, implications, and recommendations.

---

## Task Tracking

| Task ID | Task Description | Status | Evidence |
|---|---|---|---|
| P2-01 | High-Level System Architecture Specification | Completed | Verified: Authored `SYSTEM_ARCHITECTURE.md` and `COMPONENT_ARCHITECTURE.md` with 8 sequence, structural, and context Mermaid diagrams. |
| P2-02 | Docker Execution Engine Architecture & Sandbox Security Design | Completed | Verified: Authored `DOCKER_EXECUTION_ARCHITECTURE.md` detailing multi-layered sandbox controls (loopback retained, no external connectivity), 5.0s/5.5s timeout, UNKNOWN_TERMINATION state for unexplained exit 137, Docker daemon socket protection, and 127.0.0.1 local binding. |
| P2-03 | PostgreSQL Relational Schema Design & Entity-Relationship Modeling (including quality scores, analyzer findings, metric breakdowns, and degraded score states) | Completed | Verified: Authored `DATABASE_SCHEMA.md` and `DATABASE_DATA_DICTIONARY.md` with 12 normalized tables, full DDL, constraints (including UNKNOWN_TERMINATION status), indexes, and Mermaid ER diagram. |
| P2-04 | API Contracts Specification (RESTful Endpoints & SSE Streaming) | Completed | Verified: Authored `API_CONTRACTS.md` with versioned `/api/v1/` REST endpoints, Pydantic DTOs, RFC 9457 Problem Details error models, UNKNOWN_TERMINATION response, and SSE event streaming protocol. |
| P2-05 | AI Prompt Engineering & Context Assembly Pipeline Design | Completed | Verified: Authored `AI_ORCHESTRATION_DESIGN.md` and `QUALITY_SCORING_DATA_MODEL.md` with Ollama client specs, prompt registries, AST-guided structural slicing, model-specific context profiles, partial-review provenance, and clamped scoring model. |
| P2-06 | Architecture Documentation Review & Exit Criteria Verification | Completed | Verified: Comprehensive cross-document consistency audit across all 9 architecture documents; zero contradictions identified. |
| P2-07 | Resolve ADR-01: Deployment and User Model (Analyze Single-user local vs. Multi-user hosted with auth; evaluate implications for authentication, database schema, user/session management, data ownership, access control, and deployment configuration; record formal ADR) | Completed | Verified: Comparative evaluation completed in `ADR-001-DEPLOYMENT-USER-MODEL.md`. Option A (Single-User Local Application with Extensible Workspace Abstractions) explicitly approved by user; marked ACCEPTED. |

---

## Work Completed

- Designed the comprehensive decoupled three-tier system architecture, trust boundaries, failure handling, and 8 architectural sequence and structural diagrams (`SYSTEM_ARCHITECTURE.md`, `COMPONENT_ARCHITECTURE.md`).
- Designed the containerized Docker execution engine and sandbox security architecture, detailing `--network none`, `--read-only`, non-root UID 1000, 32 PIDs, 256MB RAM, 0.5 CPU, 32MB tmpfs, two-stage timeouts (5.0s soft / 500ms grace / 5.5s hard deadline), and container state OOM inspection (`DOCKER_EXECUTION_ARCHITECTURE.md`).
- Formulated the 12-table PostgreSQL relational database schema, comprehensive data dictionary, and ER diagram, explicitly modeling quality scores, metric breakdowns, degraded states, analyzer findings, tests, patches, and chat threads (`DATABASE_SCHEMA.md`, `DATABASE_DATA_DICTIONARY.md`).
- Specified the versioned `/api/v1/` RESTful API contracts, Pydantic request/response schemas, standardized error structures, and Server-Sent Events (SSE) streaming protocol (`API_CONTRACTS.md`).
- Formulated the local Generative AI integration pipeline with Ollama and Qwen2.5-Coder, prompt registries, 3,000-token context budgeting, untrusted data isolation, and graceful degradation (`AI_ORCHESTRATION_DESIGN.md`).
- Formalized the mathematical Code Quality Scoring data model ($Q \in [0, 100]$), component clamping, penalty scales, and proportional weight renormalization for degraded states (`QUALITY_SCORING_DATA_MODEL.md`).
- Conducted the formal comparative analysis for ADR-01 across 12 dimensions with a weighted decision matrix, presenting Option A (Single-User Local Application) with extensible workspace abstractions. User explicitly authorized and approved Option A; ADR-001 marked ACCEPTED.

---

## Files Created or Modified

1. `docs/architecture/SYSTEM_ARCHITECTURE.md` (New Architecture Specification)
2. `docs/architecture/COMPONENT_ARCHITECTURE.md` (New Architecture Specification)
3. `docs/architecture/DOCKER_EXECUTION_ARCHITECTURE.md` (New Architecture Specification)
4. `docs/architecture/DATABASE_SCHEMA.md` (New Architecture Specification)
5. `docs/architecture/DATABASE_DATA_DICTIONARY.md` (New Architecture Specification)
6. `docs/architecture/API_CONTRACTS.md` (New Architecture Specification)
7. `docs/architecture/AI_ORCHESTRATION_DESIGN.md` (New Architecture Specification)
8. `docs/architecture/QUALITY_SCORING_DATA_MODEL.md` (New Architecture Specification)
9. `docs/architecture/ADR-001-DEPLOYMENT-USER-MODEL.md` (Architectural Decision Record - ACCEPTED)
10. `docs/progress/PHASE_02_TRACKER.md` (Updated Phase Tracker)
11. `PROJECT_PROGRESS.md` (Updated Master Progress Tracker)

---

## Verification and Testing

- Verified that all 9 required architecture documents exist in `docs/architecture/`.
- Verified that all 8 required Mermaid diagrams in `SYSTEM_ARCHITECTURE.md` compile and adhere to supported syntax (`flowchart`, `sequenceDiagram`, `stateDiagram-v2`, `erDiagram`).
- Verified that Docker timeout semantics strictly enforce 5.0s soft timeout (`SIGTERM`) and 5.5s hard total deadline (`SIGKILL` only when necessary), with exit code 137 disambiguated via `State.OOMKilled` vs supervisor timer vs `UNKNOWN_TERMINATION`.
- Verified that PostgreSQL is the sole relational database engine across all models (no SQLite substitution).
- Verified that Code Quality scoring formula ($0 \le Q \le 100$) is mathematically bounded and handles tool outages via `DEGRADED (Partial)` status without guessing.
- Verified that user submission caps (64 KB / 1,000 lines backend vs 10,000 lines frontend) are enforced across schemas and API validation.
- Verified ADR-001 explicit user approval recorded; marked ACCEPTED.

---

## Issues Encountered

- None.

---

## Decisions Made

- ADR-001 officially approved: Option A (Single-User Local Application) with extensible multi-tenant workspace abstractions, local PostgreSQL 15+, and local Ollama inference.

---

## Pending Tasks

- None. Phase 2 is closed and Phase 3 is authorized.

---

## Evidence

- Complete architectural specifications, ER diagrams, data dictionary tables, Pydantic contracts, and DDL documentation in `docs/architecture/`.

---

## Git Information

- Branch: main (to be initialized in Phase 3 P3-01)
- Commit ID: Pending P3-01

---

## Phase Exit Criteria

- [x] Complete system architecture diagrams and component specifications documented.
- [x] Docker sandbox security model fully specified.
- [x] PostgreSQL DDL schemas and ER diagrams approved, explicitly including quality score records, analyzer findings, metric breakdowns, and degraded score states.
- [x] OpenAPI 3.0 REST endpoints and SSE schemas finalized.
- [x] AI prompt registry and context injection models specified.
- [x] ADR-01 (Deployment and User Model) formally analyzed, evaluated, and recorded; explicitly approved by user.
- [x] Phase 2 tracker updated and verified.

---

## Final Phase Status

**Completed**
