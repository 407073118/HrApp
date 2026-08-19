# Herun Backend Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:test-driven-development for every behavior-bearing task.

**Goal:** Build a production-oriented FastAPI modular monolith for the Herun internal investment-research mobile app.

**Architecture:** One API process and one worker entry share typed domain modules and an async SQLAlchemy persistence layer. Production uses PostgreSQL/pgvector; tests use isolated SQLite. External AI and cache systems are hidden behind injectable providers so the test suite never depends on live credentials.

**Tech Stack:** Python 3.12, FastAPI, Pydantic, SQLAlchemy async, Alembic, PostgreSQL/pgvector, PyJWT, OpenAI SDK, Pytest, Ruff, MyPy, Bandit

---

### Task 1: Project foundation and database core

**Files:**
- Create: `backend/pyproject.toml`
- Create: `backend/app/core/*`
- Create: `backend/app/db/*`
- Create: `backend/tests/conftest.py`
- Create: `backend/tests/test_health.py`

**Acceptance:** Environment-based settings, structured logging, async sessions, UTC timestamps, request IDs, health/readiness endpoints and isolated test database work with Chinese documentation.

### Task 2: Authentication and RBAC

**Files:**
- Create: `backend/app/modules/auth/*`
- Create: `backend/tests/auth/*`

**Acceptance:** Internal user creation service, Argon2 password hashing, access/refresh tokens, hashed refresh-token persistence, rotation, logout/revocation, current-user endpoint, role permissions and inactive-user rejection are covered by tests.

### Task 3: Timeline, briefs and reports

**Files:**
- Create: `backend/app/modules/timeline/*`
- Create: `backend/app/modules/briefs/*`
- Create: `backend/app/modules/reports/*`
- Create: `backend/tests/content/*`

**Acceptance:** Published timeline reads, report/brief detail, draft-review-publish workflow, classification filtering, pagination, tags and search are covered by tests. The 2026-08-19 report can be seeded as structured JSON.

### Task 4: Documents, RAG and Chat streaming

**Files:**
- Create: `backend/app/modules/documents/*`
- Create: `backend/app/modules/chat/*`
- Create: `backend/tests/chat/*`

**Acceptance:** HTML/PDF extraction, deterministic chunking, permission-aware retrieval, session/message persistence, citations, provider injection, no-key failure behavior and correctly framed SSE events are covered by tests.

### Task 5: API integration, auditing and rate limits

**Files:**
- Create: `backend/app/main.py`
- Create: `backend/app/api/router.py`
- Create: `backend/app/modules/audit/*`
- Create: `backend/tests/integration/*`

**Acceptance:** Versioned routing, common error envelope, security headers, request ID propagation, audit records, per-user rate limits, OpenAPI metadata and full mobile flows work end to end.

### Task 6: Migration, seed, worker and deployment

**Files:**
- Create: `backend/alembic/*`
- Create: `backend/scripts/*`
- Create: `backend/Dockerfile`
- Create: `backend/compose.yaml`
- Create: `backend/deploy/systemd/*`
- Create: `backend/.env.example`
- Create: `backend/README.md`

**Acceptance:** Initial migration, bootstrap admin, morning-report seed, API/worker entrypoints, non-root container, health checks, persistent database, backup commands and systemd alternative are documented in Chinese.

### Task 7: Quality and security gates

Run:

```bash
pytest --cov=app --cov-report=term-missing
ruff check .
ruff format --check .
mypy app
bandit -q -r app
python -m compileall app
```

Then run a focused security review for authentication, permission filtering, file parsing, secrets, logging and streaming cancellation.
