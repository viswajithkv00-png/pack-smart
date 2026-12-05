# PackSmart Phase 3 Authentication and Projects Plan

> **For agentic workers:** Implement inline in this existing checkout. Do not commit or push.

**Goal:** Add secure register/login/current-user endpoints and authenticated owner-scoped project CRUD without changing existing tables.

**Architecture:** Keep FastAPI routes thin, put validation in Pydantic schemas, authentication/business rules in services, and password/JWT primitives in `core/security.py`. Reuse the existing SQLAlchemy models, unique email constraint, session dependency, and JWT settings. Use HS256 only, 15-minute access tokens, Argon2id, and fail closed for weak/missing signing keys; add no refresh-token behavior.

**Tech Stack:** FastAPI, Pydantic 2, SQLAlchemy 2, PostgreSQL 17, Argon2-cffi, PyJWT, email-validator, HTTPX TestClient.

**Spec:** User-provided PackSmart Phase 3 brief, approved HS256 decisions.

## Global Constraints

- Preserve Phase 1/2 architecture, source, schema, and migration history.
- Do not modify frontend files, use persistent PostgreSQL for tests, or implement unrelated APIs.
- Never log or return passwords, hashes, tokens in errors, or signing secrets.
- Do not commit, push, reset, or alter Git history.

## Review Focus

- Weak/missing JWT keys and non-HS256 tokens must fail closed.
- Missing, expired, malformed, wrong-subject, or incomplete-claim tokens must not authenticate.
- Case variants of email must normalize to one database identity under concurrent registration.
- Project IDs must remain owner-scoped for every read, update, and delete.
- Request failures must roll back database writes and avoid exposing persistence details.

## Tasks

### Task 1: Security and API regression tests

**Files:** Create `backend/tests/test_auth_and_projects.py`; modify no production code.

- [ ] Add PostgreSQL-backed TestClient cases for the requested auth and project behaviors, with an outer transaction rolled back after every test.
- [ ] Run the tests and verify expected failures because endpoints/security modules do not exist yet.

### Task 2: Security configuration and primitives

**Files:** Modify `backend/app/core/config.py`, `backend/requirements.txt`; create `backend/app/core/security.py`.

- [ ] Add tests for Argon2id verification, 256-bit URL-safe signing-key validation, HS256-only JWT claims, and production secret validation.
- [ ] Verify RED, implement settings/security helpers, then verify GREEN.

### Task 3: Authentication endpoints

**Files:** Create `backend/app/api/v1/endpoints/auth.py`, `backend/app/schemas/auth.py`, `backend/app/schemas/user.py`, `backend/app/services/auth_service.py`, `backend/app/core/dependencies.py`.

- [ ] Implement registration, login, bearer authentication, and `/me` with generic auth failures and public response schemas.
- [ ] Run focused auth tests, then the full backend suite.

### Task 4: Project CRUD endpoints

**Files:** Create `backend/app/api/v1/endpoints/projects.py`, `backend/app/schemas/project.py`, `backend/app/services/project_service.py`.

- [ ] Implement create/list/get/PATCH/delete using the authenticated UUID as owner and indistinguishable 404s for missing/non-owned projects.
- [ ] Run focused project tests, then the full backend suite.

### Task 5: API composition and request transaction lifecycle

**Files:** Create `backend/app/api/v1/router.py`; modify `backend/app/main.py`, `backend/app/database/session.py`.

- [ ] Mount only the approved auth/project routes and make each request commit once or roll back on failure.
- [ ] Verify health routes and the complete API suite.

### Task 6: Documentation and final verification

**Files:** Modify `docs/API_SPECIFICATION.md`, `docs/DATABASE_SCHEMA.md`, `docs/PROJECT_STRUCTURE.md`, `README.md`, `.env.example`.

- [ ] Document implemented contracts, JWT key generation/configuration, ownership, migrations, tests, and deferred features.
- [ ] Run all backend tests against disposable PostgreSQL, `alembic upgrade head`, `alembic check`, Python compilation, and frontend lint/build only if frontend files changed (they must not).
- [ ] Confirm no migration was added, persistent database identity is unchanged, and nothing is staged/committed.
