# ARCHITECTURAL DECISION RECORD (ADR-001): DEPLOYMENT AND USER MODEL

**Document ID:** ADR-001  
**Project:** CodeSense — A Generative AI-Based Intelligent Code Review, Debugging and Explanation Assistant  
**Author:** Senior Software Architect, Database Architect & Backend Systems Designer  
**Decision Status:** **ACCEPTED** (Option A Approved by User)  
**Phase:** Phase 02 — System Architecture and Database Design  
**Date:** 2026-11-25  

---

## 1. Context and Problem Statement

During Phase 1 planning, a fundamental architectural fork was identified: Should CodeSense be built and released as:
- **Option A:** A **Single-User Local Application** running locally on developer/student workstations with zero authentication friction; or
- **Option B:** A **Multi-User Hosted Web Application** with user registration, password hashing, JWT/OAuth tokens, tenant-isolated schemas, and remote cloud infrastructure?

The decision affects the entire system: security attack surface, database schema complexity, Docker daemon isolation boundaries, local hardware constraints for LLM inference, deployment friction, and feasibility as an academic software engineering capstone.

### Baseline Invariant:
In accordance with `FR-005` and Phase 1 audit mandates, **PostgreSQL 15+ is maintained as the database engine across both options**. SQLite is explicitly rejected to guarantee relational schema consistency, JSONB indexing, and production data integrity regardless of the option chosen.

---

## 2. Option Descriptions

### Option A: Single-User Local Developer Workspace
- **Deployment Topology:** The application runs locally on `localhost` via Docker Compose (FastAPI backend + Vite/React frontend + PostgreSQL container + Ollama runtime).
- **Authentication Model:** Zero authentication overhead. No user registration, no login forms, no credential storage, and no session expiration tokens.
- **Data Model:** A single default workspace (`workspaces`) stores all historical code submissions, execution runs, test results, and chat threads.
- **LLM Inference:** Direct local communication with host Ollama daemon using local CPU/GPU acceleration with zero API subscription costs.
- **Target Audience:** Individual Python developers, students, researchers, and academic evaluation panels running the software locally.

### Option B: Multi-User Hosted Web Platform
- **Deployment Topology:** Hosted on cloud virtual machines or managed Kubernetes clusters with reverse proxy ingress (Nginx/Traefik), TLS termination, and separate hosted database.
- **Authentication Model:** Mandatory user registration, email verification, Argon2/bcrypt password hashing, JWT access/refresh token rotation, role-based access control (RBAC), and session revocation.
- **Data Model:** Full multi-tenant schema with `users` and `user_workspaces` tables; all submissions, runs, and chat threads maintain strict foreign key ownership and row-level tenant isolation.
- **LLM Inference:** Requires either hosted multi-GPU inference infrastructure (e.g., vLLM cluster) or expensive multi-tenant cloud LLM API proxying.
- **Sandbox Security:** Requires virtualization-grade sandboxing (e.g., Firecracker microVMs or gVisor) to defend against multi-tenant cross-container attacks on a shared cloud host.

---

## 3. Comprehensive Comparative Evaluation Matrix

The two architectural options were evaluated across twelve critical software engineering dimensions:

| Dimension | Option A: Single-User Local Application | Option B: Multi-User Hosted Web Platform | Architectural Assessment & Trade-Off |
|---|---|---|---|
| **1. Technical Complexity** | **Low-Moderate:** Straightforward routing, single-tenant state, no token refresh logic. | **High:** Complex auth flows, JWT rotation, session invalidation, RBAC, multi-tenant state. | Option A reduces architectural overhead by ~40%, allowing focus on core AI and static analysis features. |
| **2. Database Structure** | **Clean & Modular:** Tables use `workspace_id`. Schema remains relational and clean. | **Expanded:** Requires `users`, `roles`, `tokens`, `audit_logs` + composite multi-tenant FKs. | Both use PostgreSQL. Option A's schema easily extends to Option B via a single `user_id` FK addition later. |
| **3. Authentication & Authz** | **Zero Friction:** Instant startup with one command. No passwords to lose or reset. | **High Overhead:** Requires secure credential storage, password reset flows, CSRF protection. | For an academic project or local developer tool, auth adds zero domain value to code review and debugging. |
| **4. Data Ownership & Multi-Tenancy** | **Local Boundary:** User owns all local data on their machine. | **Strict Isolation:** Requires row-level tenant filters (`WHERE user_id = :uid`) on every query. | Option B introduces risk of data leakage between users if a tenant filter is omitted in an endpoint. |
| **5. Sandbox Isolation Security** | **Low-Risk Local Boundary:** User runs code in an unprivileged container on their workstation. Application binds strictly to `127.0.0.1` with Host/Origin validation and CSRF defenses. Claims of absolute security are disclaimed. | **Critical Shared Risk:** Hostile user code runs on a shared server alongside other users' data, requiring microVM hypervisors (Firecracker/gVisor). | Docker container isolation (`--network none`, `--read-only`, non-root) is appropriate for local single-user execution without claiming absolute kernel immunity. |
| **6. Privacy & Data Residency** | **Local Data Residency:** Source code resides on the developer's local machine and local PostgreSQL instance without cloud dispatch. Absolute privacy guarantees are disclaimed as local security depends on host machine permissions. | **Data Dispatched to Server:** Requires data privacy compliance (GDPR/FERPA), server hardening, and encryption at rest. | Option A offers superior privacy boundaries for local developer tools and academic evaluations since code remains offline. |
| **7. Deployment Friction** | **Zero-Cloud:** `docker compose up -d` launches everything locally. | **High Cloud Cost & Ingress:** Requires cloud VMs, domain names, SSL certs, DNS, and ingress controllers. | Option A enables 100% reproducible local demonstration during academic evaluations. |
| **8. Resource Requirements** | **Shared Machine:** Uses developer's RAM/VRAM. Dedicated 256MB container cap. | **High Server Burden:** Server must scale CPU/RAM for dozens of concurrent Docker containers and LLM streams. | Option B requires costly cloud GPU infrastructure (e.g., A10G/A100 instances) to host Qwen2.5-Coder for multiple concurrent users. |
| **9. Local LLM Integration** | **Native Ollama:** Direct localhost HTTP access to Ollama with zero token costs. | **Inference Bottleneck:** Multiple users concurrently hitting a single local model will queue or OOM the server. | Option A maps 1:1 between user and local LLM runtime, guaranteeing predictable latency. |
| **10. Scalability** | **Horizontal Client Scaling:** 1,000 developers run 1,000 independent local instances. | **Centralized Bottleneck:** Server must scale horizontal runners and GPU clusters. | Option A distributes compute cost to the edge (user machines). |
| **11. Academic Evaluation Feasibility** | **High Reliability:** Demonstrates offline, self-contained, independent of Internet or cloud outages. | **Fragile Demo:** Dependent on cloud connectivity, server uptime, and external hosting credits. | Option A eliminates live demo failures caused by cloud outages or expired cloud credits. |
| **12. Future Extension Cost** | **Low:** Data abstractions are built with workspace IDs; adding multi-user auth in the future is clean. | **High Initial Sunk Cost:** Hundreds of engineering hours spent on auth plumbing before core features work. | Option A delivers maximum value in Phases 3–10 while preserving clean upgradability. |

---

## 4. Weighted Decision Matrix

| Evaluation Criterion | Weight | Option A Score (1–5) | Option A Weighted | Option B Score (1–5) | Option B Weighted |
|---|---|---|---|---|---|
| Academic Feasibility & Demonstration Reliability | 20% | 5 | 1.00 | 2 | 0.40 |
| Privacy & Source Code Security | 15% | 5 | 0.75 | 3 | 0.45 |
| Implementation Complexity & Phase Feasibility | 15% | 5 | 0.75 | 2 | 0.30 |
| Execution Sandbox Safety & Risk Profile | 15% | 5 | 0.75 | 2 | 0.30 |
| Local LLM Performance & Latency | 10% | 5 | 0.50 | 2 | 0.20 |
| Deployment & Operational Simplicity | 10% | 5 | 0.50 | 2 | 0.20 |
| Extensibility to Multi-Tenant Cloud | 15% | 4 | 0.60 | 5 | 0.75 |
| **TOTAL WEIGHTED SCORE** | **100%** | **—** | **4.85 / 5.00** | **—** | **2.60 / 5.00** |

---

## 5. Architectural Recommendation

### Primary Recommendation: **Adopt Option A (Single-User Local Application) with Extensible Workspace Abstractions**

#### Core Rationale:
1. **Focus on Core Academic & Technical Value:** The defining innovation of CodeSense lies in its **six core engineering modules** (Intelligent Code Review, Exception Diagnosis & Patch Verification, Multi-Tiered Pedagogy, Deterministic Quality Scoring, Grounded Test Synthesis, and Sandbox Execution). Spending engineering budget building multi-user authentication (JWT, OAuth, password reset emails, tenant isolation) detracts from delivering exceptional code analysis and AI orchestration.
2. **Eliminates High-Risk Multi-Tenant Cloud Sandboxing:** Running untrusted code from arbitrary remote users on a shared cloud server represents a severe attack surface requiring microVM hypervisors (Firecracker/gVisor). In contrast, running untrusted student code inside a hardened Docker container on their own machine isolates the risk cleanly.
3. **Privacy and Zero Cloud Costs:** Students and developers retain 100% control over their code. No expensive cloud GPU servers or paid OpenAI/Anthropic API keys are required; Ollama runs directly on the user's hardware.
4. **Extensible Architecture (Zero Lock-In):** The database schema designed in `DATABASE_SCHEMA.md` already groups all submissions, runs, and chats under `workspaces` rather than hardcoding global state. If a multi-user hosted deployment is desired post-Phase 10, it requires simply:
   - Creating a `users` table.
   - Adding a nullable `user_id` foreign key to `workspaces`.
   - Adding JWT authentication middleware to the FastAPI gateway.
   The core static analysis, execution engine, scoring formula, and AI orchestration remain 100% untouched.

---

## 6. Decision Governance & Approval Record

- **Final Decision Status:** **ACCEPTED**
- **Approved Option:** **Option A — Single-User Local Application with Extensible Workspace Abstractions**
- **Approval Date:** 2026-11-26
- **Approved by:** Project Owner / Lead Evaluator (User)
- **Implementation Scope:** Local execution on `localhost` (`127.0.0.1`), zero-friction developer setup, local PostgreSQL 15+ relational database, local Ollama LLM runtime (`Qwen2.5-Coder`), and extensible schema utilizing `workspaces`. Phase 2 task `P2-07` is formally resolved and Phase 2 is closed as Completed.