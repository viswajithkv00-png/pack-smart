# PackSmart System Architecture

## Purpose and boundaries

PackSmart is a web application for defining rectangular containers and package types, running deterministic packing heuristics, inspecting computed layouts in 3D, and comparing space utilization. Phase 5 implements the packing engine and synchronous owner-scoped run persistence. The engine owns coordinates, orientations, fit decisions, and geometric validation. Visualization, utilization metrics, strategy comparisons, and the AI advisor remain future phases; they must not create or alter placements.

Phases 2–5 provide PostgreSQL persistence, SQLAlchemy models, Alembic migrations, database readiness, registration/login, owner-scoped project and definition APIs, a pure deterministic packing engine, and atomic packing-run persistence. Visualization, utilization metrics/strategy comparisons, and AI calls remain future work.

## Logical architecture

```mermaid
flowchart LR
  Browser[Browser: Next.js / React / TypeScript]
  API[FastAPI REST API /api/v1]
  Auth[Authentication and ownership policy]
  Project[Project and source-definition services]
  Run[Run orchestration service]
  Engine[Pure packing engine]
  Results[Validated placement persistence]
  Advisor[AI advisor service]
  Repo[SQLAlchemy repositories / unit of work]
  DB[(PostgreSQL 17)]
  OpenAI[OpenAI API]
  Three[Three.js viewer]

  Browser -->|JSON over HTTPS; bearer access token later| API
  API --> Auth
  API --> Project
  API --> Run
  Project --> Repo
  Run --> Repo
  Run -->|typed immutable millimeter input| Engine
  Engine -->|independently validated result; no persistence imports| Results
  Results --> Repo
  Repo -->|SQLAlchemy 2.x / Psycopg 3| DB
  Advisor -->|computed run and metrics only| OpenAI
  API --> Advisor
  API -->|placements and dimensions| Browser
  Browser --> Three
```

## Module responsibilities

| Module | Responsibility | Must not do |
| --- | --- | --- |
| Next.js app and feature UI | Collect project inputs, display API state, render returned placements and metrics | Calculate alternate placements or hold backend secrets |
| Versioned FastAPI routes | Parse HTTP input, apply authentication dependencies, map domain outcomes to HTTP responses | Own business rules or packing calculations |
| Pydantic schemas | Validate and serialize API contracts | Replace database constraints |
| Configuration | Load typed environment settings and redact secrets in representations | Put secrets in `NEXT_PUBLIC_*` variables |
| SQLAlchemy models / repositories | Persist normalized definitions and immutable run snapshots | Implement placement heuristics |
| Services / transaction boundary | Enforce ownership, atomically create/update records, coordinate engine calls | Return partially persisted runs |
| Packing engine | Pure deterministic calculation using plain typed input and output values | Import FastAPI, SQLAlchemy, or database sessions |
| Metrics | Derive volumes/utilization from actual placements | Infer physical fit from volume alone |
| 3D viewer | Display backend coordinates, oriented dimensions, and container bounds | Recompute package placement |
| AI advisor | Explain computed strategy results and trade-offs | Invent coordinates, dimensions, or metrics |

## Backend structure and boundaries

`api/v1/endpoints` contains thin HTTP adapters. `schemas` defines request/response validation. `models` and `database` own persistence mappings and sessions. `repositories` provide focused data access; `services` own transactions and use cases. `packing` is a pure package with immutable contracts, geometry, orientation, free-space handling, validation, and strategies, and no database dependency. `core` holds configuration, errors, security primitives, and unit conversion. `alembic` contains versioned schema changes. `tests` holds unit and PostgreSQL integration tests.

## Frontend communication

The browser calls the versioned API through a single frontend service/client configured from `NEXT_PUBLIC_API_BASE_URL`. This variable is an endpoint URL, not a secret. API response types live under `frontend/types` and feature-specific request code lives under `frontend/services` or `frontend/features`. The 3D scene consumes the placement response as-is. Future authentication uses a short-lived access token sent in the `Authorization: Bearer` header; refresh credentials should be held in secure, HTTP-only cookies rather than browser local storage.

## Backend/database communication

FastAPI dependencies obtain a request-scoped SQLAlchemy `Session` from the session factory. A service owns the transaction boundary: begin, perform all writes for a use case, commit once, and rollback on any exception. Alembic is the only mechanism for changing deployed schema. Runtime startup does not call `create_all` and does not silently migrate a database.

The current implementation uses synchronous SQLAlchemy with the synchronous Psycopg 3 driver. Existing endpoints are synchronous and Phase 2 needs straightforward transaction semantics. Async I/O can be evaluated later if measured workload justifies the extra session/migration complexity.

## Authentication flow (future contract)

```mermaid
sequenceDiagram
  actor User
  participant UI as Next.js
  participant API as FastAPI auth routes
  participant DB as PostgreSQL
  User->>UI: Submit registration/login form
  UI->>API: HTTPS request with validated credentials
  API->>API: Validate fields and rate-limit auth attempt
  API->>DB: Read user / insert password hash
  DB-->>API: User record
  API->>API: Verify hash and issue short-lived access token
  API-->>UI: Access token + secure refresh cookie
  UI->>API: Protected request with Bearer token
  API->>API: Validate token and bind current user
  API->>DB: Scope every project query to current user
```

Passwords are stored only as slow password hashes. Project ownership checks are mandatory in services/repositories even when IDs are unguessable UUIDs. A user with projects is protected from hard deletion by a database `RESTRICT` relationship until an explicit archive/deletion workflow exists.

## Packing execution flow (Phase 5 implemented)

```mermaid
sequenceDiagram
  actor User
  participant UI as Next.js
  participant API as FastAPI
  participant Service as Packing run service
  participant DB as PostgreSQL
  participant Engine as Pure heuristic engine
  User->>UI: Request a packing run and choose strategy
  UI->>API: POST /api/v1/projects/{project_id}/packing-runs
  API->>API: Validate bounds and authorize project owner
  API->>Service: Create run request
  Service->>DB: Read current definitions in transaction
  Service->>Service: Freeze dimensions, quantities, units, strategy/config
  Service->>Engine: Typed immutable input snapshot
  Engine->>Engine: Independently validate bounds, collisions, weight and accounting
  Engine-->>Service: Placed/unplaced instances and per-container weight status
  Service->>DB: Persist run, run containers, run items and placements
  Service->>DB: Commit all records atomically
  API-->>UI: Completed run, placements and unplaced instances
```

The engine is deterministic for identical inputs, strategy version, and configuration. It reports unplaced instances and does not claim optimality. Coordinates use canonical millimeters (X=length, Y=width, Z=height); source dimensions and units stay in run snapshots. Weights are kilograms, and unknown weights produce an `unknown` payload status rather than a zero estimate. Each run and its snapshots/results commit in one transaction. No utilization metrics are computed in Phase 5.

## AI advisor data flow (future)

The API loads completed run summaries and results already stored by the algorithm engine. The advisor service sends a minimized structured comparison (strategy names, computed utilization, unused volume, unplaced counts, and computed constraints) to the OpenAI API. The model returns a recommendation and explanation only. A response schema validates that the recommendation names an available strategy and references metrics present in the input; no AI response is allowed to mutate placements. If the service is unavailable, computed packing results remain available and advisor requests return a controlled service-unavailable response.

## Validation and error handling

Validate each request at the HTTP/Pydantic boundary, enforce ownership and business invariants in services, and enforce durable invariants again with database `CHECK`, `UNIQUE`, and foreign-key constraints. Validation errors return `422`; unauthenticated/unauthorized access returns `401`/`403`; missing owned resources return `404`; conflicts return `409`; unavailable database/advisor services return a sanitized `503`; unexpected errors return a correlation ID and generic `500` response. Roll back the current transaction on every failed use case. Never include database URLs, credentials, SQL parameters, or provider secrets in responses/logs.

## Phase 2 implementation notes

- `GET /api/v1/health` remains a process liveness check.
- `GET /api/v1/health/database` executes `SELECT 1` and reports database readiness without exposing connection details.
- Alembic migration is explicit and operator-run.
- Phase 2 creates schema/models/configuration only; full auth, CRUD, algorithms, frontend integration, 3D, and AI are deferred.
