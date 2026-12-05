# PackSmart

**PackSmart – Interactive 3D Package Arrangement and Space Utilization System** is an MCA final-year project for planning package arrangements inside rectangular containers.

This repository is being built one phase at a time. Phases 1–5 establish the frontend, API, PostgreSQL persistence, authentication, project and source-definition APIs, and a deterministic packing engine with synchronous packing-run persistence. 3D rendering, utilization metrics, strategy comparisons, and AI recommendations remain deferred.

## Phase checklist

- [x] Phase 1 – Project initialization foundation
- [x] Phase 1 – Verify frontend, backend, and PostgreSQL startup in the local environment
- [x] Phase 2 – Architecture, normalized schema, SQLAlchemy models, Alembic migration, and PostgreSQL integration verification
- [x] Phase 3 – Authentication and project management
- [x] Phase 4 – Container and package management
- [x] Phase 5 – Deterministic packing engine, independent validation, and packing-run API
- [ ] Phase 6 – Three-dimensional visualization
- [ ] Phase 7 – Metrics and strategy comparison
- [ ] Phase 8 – AI packing advisor
- [ ] Phase 9 – Testing and finalization

**Phase 1 verification note:** Frontend, backend, and PostgreSQL startup were verified independently. Later phases added and tested FastAPI/PostgreSQL integration against disposable PostgreSQL databases. The persistent development database remains separate and was not used for destructive verification.

## Technology versions

Versions below are pinned in the frontend package metadata/lockfile or backend requirements, or verified in the local development environment.

| Component         | Version                            |
| ----------------- | ---------------------------------- |
| Operating System  | Windows 11                         |
| Node.js           | 24.14.0                            |
| npm               | 11.9.0                             |
| Next.js           | 16.5.0                             |
| React / React DOM | 19.3.1                             |
| TypeScript        | 5.x                                |
| Tailwind CSS      | 4.3.3                              |
| Python            | 3.14.3                             |
| FastAPI           | 0.135.2                            |
| Uvicorn           | 0.42.0                             |
| Pydantic          | 2.12.5                             |
| SQLAlchemy        | 2.0.58                             |
| Alembic           | 1.20.1                             |
| Psycopg            | 3.3.9 (binary extra)               |
| Pydantic Settings | 2.16.4                             |
| python-dotenv      | 1.2.4                              |
| argon2-cffi        | 25.1.0                             |
| PyJWT              | 2.15.1                             |
| email-validator    | 2.4.0                              |
| HTTPX2 (tests)     | 2.18.0                             |
| Git               | 2.52.0                             |
| Docker            | 29.7.2                             |
| Docker Compose    | 5.5.0                              |
| PostgreSQL        | 17.11 (Docker image `postgres:17`) |

## Project structure

```text
PackSmart/
├── backend/
│   ├── app/
│   │   ├── api/v1/endpoints/ (auth, projects, containers, packages, packing_runs)
│   │   ├── core/ (config, security, dependencies, units)
│   │   ├── database/{base,session}.py
│   │   ├── models/
│   │   ├── packing/ (pure Decimal engine, geometry, free space, validation, strategies)
│   │   ├── schemas/ (auth, user, project, container, package, packing)
│   │   ├── services/ (auth, projects, containers, packages, packing)
│   │   └── main.py
│   ├── alembic/
│   │   ├── env.py
│   │   └── versions/
│   ├── tests/
│   ├── .python-version
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   └── .venv/
├── frontend/
│   ├── app/
│   ├── package.json
│   └── package-lock.json
├── .env.example
├── .gitignore
├── docker-compose.yml
├── docs/
│   ├── SYSTEM_ARCHITECTURE.md
│   ├── DATABASE_SCHEMA.md
│   ├── API_SPECIFICATION.md
│   ├── PACKING_ENGINE_DESIGN.md
│   ├── PROJECT_STRUCTURE.md
│   ├── PHASE_2_REPORT.md
│   └── PHASE_5_REPORT.md
└── README.md
```

## Windows 11 setup (PowerShell)

Open PowerShell in the repository root (`D:\pack smart`).

Copy the environment template once if a local `.env` file does not already exist:

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

The example password is only for local development. Keep `.env` private; it is ignored by Git. Never commit real credentials or API keys.

Generate a local JWT signing secret from 32 cryptographically random bytes and add it to the ignored `.env` as `JWT_SECRET_KEY`:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Use the generated value only in `.env`; do not commit or share it. The example placeholder is rejected for token signing. Production startup also fails when the secret is missing, weak, or not URL-safe base64 encoding at least 256 bits.

### Start PostgreSQL

Start Docker Desktop, then run these commands from the repository root:

```powershell
docker compose up -d db
docker compose ps
```

Wait until the database health status shows `healthy`.

To check PostgreSQL readiness:

```powershell
docker exec packsmart-postgres pg_isready -U packsmart -d packsmart
```

The database uses a named Docker volume so its data survives container restarts.
If a persistent volume was initialized with a different database password, changing the container's `POSTGRES_PASSWORD` environment setting does not update the password already stored in PostgreSQL. Set `DATABASE_URL` in the ignored `.env` to the volume's existing credential, or deliberately rotate the database role password. Do not delete the volume to resolve an authentication mismatch.

### Start the backend

The project uses Python 3.14.3. The backend virtual environment and dependencies have already been created and installed in the verified development environment.

From a new PowerShell terminal:

```powershell
Set-Location 'D:\pack smart\backend'
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt -r requirements-dev.txt
alembic upgrade head
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Visit:

- API health: `http://127.0.0.1:8000/api/v1/health`
- Database readiness: `http://127.0.0.1:8000/api/v1/health/database`
- API documentation: `http://127.0.0.1:8000/docs`

Expected health response:

```json
{
  "status": "ok",
  "service": "packsmart-api"
}
```

The health endpoint reports process liveness only. The database readiness route executes `SELECT 1` and returns a sanitized `503` when the database is unavailable.

### Run backend integration checks

With `DATABASE_URL` configured for a disposable PostgreSQL database in the root `.env` (or the environment) and never pointed at a database whose data must be preserved:

```powershell
Set-Location 'D:\pack smart\backend'
alembic upgrade head
alembic current
alembic check
python -m unittest discover -s tests -v
```

These checks use the existing Phase 2 schema; Phase 3 adds no tables or migration. The full backend suite also exercises registration, login, bearer-token validation, and owner-scoped project routes. Run it against a disposable PostgreSQL database for isolated verification; never point verification at a database you intend to preserve.

### Authentication and project API

Registration normalizes email to lowercase and stores an Argon2id password hash. Login returns a 15-minute HS256 access token. Send it as `Authorization: Bearer <access-token>`; project endpoints derive ownership from the verified token subject. Phase 3 has no refresh-token, OAuth, or social-login endpoints.

PowerShell examples (replace the sample password with a private test value):

```powershell
$registered = Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8000/api/v1/auth/register' -ContentType 'application/json' -Body (@{ name = 'Asha'; email = 'asha@example.com'; password = 'replace-with-a-private-password' } | ConvertTo-Json)
$login = Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8000/api/v1/auth/login' -ContentType 'application/json' -Body (@{ email = 'asha@example.com'; password = 'replace-with-a-private-password' } | ConvertTo-Json)
$headers = @{ Authorization = "Bearer $($login.access_token)" }
Invoke-RestMethod -Method Get -Uri 'http://127.0.0.1:8000/api/v1/auth/me' -Headers $headers
$project = Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8000/api/v1/projects' -Headers $headers -ContentType 'application/json' -Body (@{ project_name = 'Warehouse A'; description = 'Local sample' } | ConvertTo-Json)
Invoke-RestMethod -Method Patch -Uri "http://127.0.0.1:8000/api/v1/projects/$($project.id)" -Headers $headers -ContentType 'application/json' -Body (@{ status = 'archived' } | ConvertTo-Json)
```

Project routes are `POST/GET /api/v1/projects`, `GET/PATCH/DELETE /api/v1/projects/{project_id}`. Missing and non-owned project IDs both return `404`. Registration returns `409` for duplicate normalized email; invalid credentials return the same generic `401` response. Validation errors omit submitted inputs.

### Container and package API

Phase 4 adds authenticated CRUD at `/api/v1/projects/{project_id}/containers` and `/api/v1/projects/{project_id}/packages`, with item routes ending in `/{container_id}` or `/{package_id}`. All operations verify project ownership and that nested resources belong to that project. Missing and inaccessible resources return `404`.

Source dimensions and units are preserved. Supported units are `mm`, `cm`, `m`, and `in`; API responses also include `canonical_dimensions_mm`, derived with Decimal factors `1`, `10`, `1000`, and `25.4`. Stored dimensions and optional weights must be positive finite values representable by `Numeric(12, 3)` (up to `999999999.999`, at most three meaningful fractional places); invalid precision is rejected instead of rounded. Package quantity is a positive 32-bit integer. Container `quantity_available` is optional or a positive 32-bit integer.

PATCH requires at least one known field. Omitted values stay unchanged. Nullable weights, priorities, and container availability can be cleared with `null`; required fields cannot. Changing a unit requires all three dimensions in the same PATCH. Source edits and deletion do not change historical run snapshots.

Using the `$headers` and `$project` variables from the authentication example:

```powershell
$base = 'http://127.0.0.1:8000/api/v1/projects/' + $project.id
$container = Invoke-RestMethod -Method Post -Uri "$base/containers" -Headers $headers -ContentType 'application/json' -Body (@{ container_name = 'Pallet'; length = 100; width = 50; height = 30; unit = 'cm'; quantity_available = 2 } | ConvertTo-Json)
$package = Invoke-RestMethod -Method Post -Uri "$base/packages" -Headers $headers -ContentType 'application/json' -Body (@{ package_name = 'Carton A'; length = 20; width = 15; height = 10; unit = 'cm'; quantity = 4; rotation_allowed = $true } | ConvertTo-Json)
Invoke-RestMethod -Method Patch -Uri "$base/containers/$($container.id)" -Headers $headers -ContentType 'application/json' -Body (@{ length = 110; width = 50; height = 30; unit = 'cm' } | ConvertTo-Json)
```

### Packing runs (Phase 5)

`POST /api/v1/projects/{project_id}/packing-runs` accepts selected container and package definition UUID arrays and one of `first_fit_decreasing`, `best_fit_decreasing`, `largest_volume_first`, or `space_aware`. Each physical package and container is expanded from its source quantity; `quantity_available: null` means one container. Requests are limited to 1,000 package instances and 50 container instances. The four deterministic heuristics return placements and separately identified unplaced instances; they do not guarantee an optimal arrangement.

The engine receives all dimensions in canonical millimeters, while source values and units remain in historical snapshots. Package/container weights are interpreted as kilograms. Missing package weight is unknown: placement may still happen in a capped container, but its payload validation status is `unknown` and actual total weight is null. `CAPACITY_EXHAUSTED` is used only when all physical instances are used, no current free-space candidate remains, and the package fits an empty container of an available type; heuristic failure does not claim geometric impossibility. Every run and its physical snapshots, placements, and unplaced reasons are persisted atomically. This phase does not calculate utilization metrics or expose run-history/metrics endpoints.

See [the API specification](docs/API_SPECIFICATION.md) and [packing engine design](docs/PACKING_ENGINE_DESIGN.md) for request/response details and strategy policies.

### Start the frontend

Open another PowerShell terminal:

```powershell
Set-Location 'D:\pack smart\frontend'
npm.cmd run dev
```

Open `http://localhost:3000` in your browser.

The landing page is a frontend startup indicator. Backend communication will be added in a later phase.

## Current environment verification

The following checks have been completed successfully in the local Windows development environment.

### Frontend

- Node.js and npm are installed and working.
- Frontend dependencies are installed.
- ESLint completed with no errors or warnings.
- Next.js production build completed successfully.
- TypeScript checks passed during the production build.
- Frontend development server started successfully at `http://localhost:3000`.
- Landing page was opened and verified in the browser.

### Backend

- Python 3.14.3 is installed and available.
- Backend virtual environment was created successfully.
- Backend requirements were installed successfully.
- FastAPI started successfully using Uvicorn at `http://127.0.0.1:8000`.
- `GET /api/v1/health` returned the expected health response.
- FastAPI documentation was made available at `/docs`.

### PostgreSQL

- Docker Desktop and Docker Engine are running.
- PostgreSQL 17 container started successfully.
- Container health status reported `healthy`.
- PostgreSQL accepted connections.
- A SQL query successfully returned the database name, database user, and PostgreSQL version.
- Phase 2 migration and integration tests used an isolated disposable PostgreSQL 17.11 container and then removed it.

### Verification boundary

FastAPI-to-PostgreSQL configuration, session management, a database readiness route, and the Alembic migration are implemented and were verified against the disposable PostgreSQL test database. The persistent `packsmart-postgres` container is healthy, but its host-side login rejected the documented placeholder password during this Phase 2 session, indicating its stored role credential differs from its current container environment. The existing persistent database was not modified. Configure `.env` with the credential that matches that volume before using the app against it.

## Development notes

- API routes are versioned under `/api/v1` from the first endpoint.
- `/api/v1/health` reports process liveness; `/api/v1/health/database` checks a real database connection.
- Alembic migrations are applied explicitly and are not run automatically at API startup.
- FastAPI uses request-scoped SQLAlchemy sessions that commit once after successful requests and roll back on failures; services flush changes within that request transaction.
- Current integration tests passed against an isolated PostgreSQL 17.11 instance. The pre-existing persistent Compose volume needs a matching `.env` database credential before connecting from the host.
- Phase 3 implements registration, login, current-user lookup, and owner-scoped project create/list/get/PATCH/delete routes. Access tokens use HS256 and the existing `access_token_minutes` setting; refresh tokens and authentication integrations remain future work.
- Phase 3 verification: the complete backend suite passed 32 tests against a disposable PostgreSQL 17 database; `alembic upgrade head`, `alembic check`, Python compilation, and both health endpoints passed. No Phase 3 migration was needed because the existing user/project schema already supports these routes.
- Phase 4 adds owner-scoped container/package CRUD, exact Decimal conversion to millimeters, strict `Numeric(12, 3)` input validation, and migration `20261205_03` rejecting NaN source dimensions and optional weights. The full backend suite passed 46 tests against a disposable PostgreSQL 17 database; a fresh migration reached `20261205_03 (head)`, `alembic check` detected no drift, and Python compilation passed. The persistent database was not used.
- Phase 5 adds a pure Decimal packing engine, four selectable deterministic heuristics, independent geometry/accounting/weight validation, and an owner-scoped synchronous packing-run endpoint. Source inputs are snapshotted and all run records are persisted in one transaction. The Phase 5 QA pass corrected unplaced-reason classification and verified the full backend suite: 101 tests against disposable PostgreSQL 17. A fresh migration and `alembic check` passed with no new migration/schema changes. Details are in `docs/PHASE_5_REPORT.md`.
- AI will only advise using computed results in a later phase; it must not invent package coordinates or utilization metrics.
- Never put secrets in frontend variables or commit a real `.env` file.
- Complete and verify each development phase before proceeding to the next one.
