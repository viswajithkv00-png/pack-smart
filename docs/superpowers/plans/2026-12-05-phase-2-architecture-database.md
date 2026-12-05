# PackSmart Phase 2 Architecture and Database Implementation Plan

> **For agentic workers:** Native execution in this session. Follow tasks in order and verify each result before continuing.

**Goal:** Establish PackSmart's documented system/API/data architecture and a working PostgreSQL persistence foundation with versioned migrations.

**Architecture:** Keep editable project definitions normalized. Preserve each packing run as an immutable relational snapshot with per-container and per-item records; use explicit placement rows only for placed items. Keep the packing domain contracts independent from FastAPI and SQLAlchemy.

**Tech Stack:** Python 3.14, FastAPI, Pydantic Settings, SQLAlchemy 2.x, Alembic, Psycopg 3, PostgreSQL 17, Next.js 16.

**Spec:** Approved Phase 2 requirements in the user request; deliverable architecture at `docs/SYSTEM_ARCHITECTURE.md`.

## Global Constraints

- Do not implement complete authentication, CRUD endpoints, packing strategies, 3D rendering, or OpenAI integration.
- Use UUID primary keys, numeric dimensions, relational constraints, useful indexes, and transactional persistence.
- Preserve historical run results when projects or source definitions are edited or deleted.
- Keep secrets in environment configuration; no real credential is committed.
- Preserve the existing frontend and `/api/v1/health` behavior.
- Do not commit or push changes.

## Review Focus

- Invalid/non-positive dimensions, quantities, coordinates, and oriented dimensions must be rejected by PostgreSQL constraints.
- Source project/package/container deletion must preserve run snapshots and placements.
- Each run item may have at most one placement; unplaced items retain a reason and have no placement row.
- Missing or malformed database URLs must fail clearly without leaking credentials.
- Alembic upgrade must match model metadata and remain rerunnable.

---

### Task 1: Architecture and schema contracts

**Files:**
- Create: `docs/SYSTEM_ARCHITECTURE.md`
- Create: `docs/DATABASE_SCHEMA.md`
- Create: `docs/API_SPECIFICATION.md`
- Create: `docs/PACKING_ENGINE_DESIGN.md`
- Create: `docs/PROJECT_STRUCTURE.md`

- [x] Document module boundaries, flows, and Mermaid architecture diagram.
- [x] Document normalized source entities, run snapshots, constraints, indexes, deletion policy, and Mermaid ER diagram.
- [x] Specify the requested v1 API contracts and error/auth behavior without implementing routes.
- [x] Specify pure packing-engine contracts, coordinate and rotation rules, and metrics without implementing strategies.
- [x] Document the present and planned folder responsibilities.
- [x] Review the ER diagram against the six entity relationships and preservation rules in the approved design.

### Task 2: Configuration, ORM, and database session

**Files:**
- Create: `backend/app/core/config.py`
- Create: `backend/app/database/base.py`
- Create: `backend/app/database/session.py`
- Create: `backend/app/models/*.py`
- Create: `backend/app/models/__init__.py`
- Modify: `backend/app/main.py`
- Modify: `backend/requirements.txt`
- Modify: `.env.example`

- [x] Pin SQLAlchemy 2.x, Alembic, Psycopg 3 binary, and Pydantic Settings dependencies.
- [x] Define environment-backed settings and a redacted database credential representation.
- [x] Add typed declarative metadata with deterministic naming conventions.
- [x] Add normalized source models and immutable run/container/item/placement/metrics/report models with UUIDs, checks, indexes, and FK deletion behavior.
- [x] Add a synchronous SQLAlchemy engine, session factory, and request-scoped session dependency with rollback/close behavior.
- [x] Configure existing CORS from settings without changing health response.
- [x] Add a database readiness endpoint separate from the process health endpoint.
- [x] Verify imports, model metadata table inventory, and safe settings display.

### Task 3: Alembic migration and integration verification

**Files:**
- Create: `backend/alembic.ini`
- Create: `backend/alembic/env.py`
- Create: `backend/alembic/script.py.mako`
- Create: `backend/alembic/versions/<initial_schema>.py`
- Create: `backend/tests/test_database_integration.py`

- [x] Configure Alembic with application metadata and settings-based database URL.
- [x] Create the initial migration and verify it represents every model table and constraint.
- [x] Apply migration to a disposable local PostgreSQL 17.11 database and inspect revision/table state.
- [x] Exercise connection/session creation, check constraints, and source-delete snapshot retention using a rollback-safe integration test.
- [x] Verify process health and database readiness endpoints.

### Task 4: Phase report and project instructions

**Files:**
- Modify: `README.md`
- Create: `docs/PHASE_2_REPORT.md`

- [x] Update phase checklist, actual dependency versions, local configuration/migration commands, and remaining scope.
- [x] Report architecture decisions, files, exact verification outcomes, and unfinished work without claiming unrun checks.
- [x] Run frontend production build and lint, backend integration tests, migration checks, and a final secret/ignore/Git review.

## Self-review

- Schema coverage: users, projects, container/package definitions, immutable run inputs, run containers/items, placements, run/container metrics, and advisor report records are covered.
- Runtime coverage: settings, engine, sessions, health/readiness, Alembic upgrade, constraint checks, and snapshot retention are covered.
- Deferred features: user registration/login, CRUD routes, packing heuristics, frontend integrations, visualization, and advisor calls remain out of scope.
- No task stages or commits files; final Git state is reported only.

## Rulings

- Ruling: Add a required `owner_user_id` snapshot reference to each packing run, with `ON DELETE RESTRICT` — deleting a project clears the project link but must not make that user's retained history inaccessible or ambiguously owned — cost if wrong: hard-delete account policy is stricter until a future archival workflow exists.
- Ruling: Verify the migration and API against an isolated disposable PostgreSQL 17.11 instance because the existing persistent Compose volume rejects its current configured host password — preserves existing credentials and data while still testing real PostgreSQL behavior — cost if wrong: local use against the persistent container still requires matching `DATABASE_URL` configuration.
