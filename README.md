# PackSmart

**PackSmart – Interactive 3D Package Arrangement and Space Utilization System** is an MCA final-year project for planning package arrangements inside rectangular containers.

This repository is being built one phase at a time. Phase 1 establishes and verifies the frontend, API, and database development foundation. Packing logic, accounts, 3D rendering, metrics, and AI recommendations are intentionally not implemented yet.

## Phase checklist

- [x] Phase 1 – Project initialization foundation
- [x] Phase 1 – Verify frontend, backend, and PostgreSQL startup in the local environment
- [ ] Phase 2 – Architecture and database schema
- [ ] Phase 3 – Authentication and project management
- [ ] Phase 4 – Container and package management
- [ ] Phase 5 – Packing algorithm engine
- [ ] Phase 6 – Three-dimensional visualization
- [ ] Phase 7 – Metrics and strategy comparison
- [ ] Phase 8 – AI packing advisor
- [ ] Phase 9 – Testing and finalization

**Phase 1 verification note:** Frontend, backend, and PostgreSQL have each been started and tested independently. FastAPI has not yet been connected to PostgreSQL. Database integration is a future implementation task.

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
| Git               | 2.52.0                             |
| Docker            | 29.7.2                             |
| Docker Compose    | 5.5.0                              |
| PostgreSQL        | 17.11 (Docker image `postgres:17`) |

## Project structure

```text
PackSmart/
├── backend/
│   ├── app/
│   │   └── main.py
│   ├── .python-version
│   ├── requirements.txt
│   └── .venv/
├── frontend/
│   ├── app/
│   ├── package.json
│   └── package-lock.json
├── .env.example
├── .gitignore
├── docker-compose.yml
└── README.md
```

## Windows 11 setup (PowerShell)

Open PowerShell in the repository root (`D:\pack smart`).

Copy the environment template once if a local `.env` file does not already exist:

```powershell
Copy-Item .env.example .env
```

The example password is only for local development. Keep `.env` private; it is ignored by Git. Never commit real credentials or API keys.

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

### Start the backend

The project uses Python 3.14.3. The backend virtual environment and dependencies have already been created and installed in the verified development environment.

From a new PowerShell terminal:

```powershell
Set-Location 'D:\pack smart\backend'
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Visit:

- API health: `http://127.0.0.1:8000/api/v1/health`
- API documentation: `http://127.0.0.1:8000/docs`

Expected health response:

```json
{
  "status": "ok",
  "service": "packsmart-api"
}
```

The health endpoint reports API process availability only. It does not check PostgreSQL connectivity.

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

### Verification boundary

Frontend, backend, and PostgreSQL have been verified as independent services. **FastAPI-to-PostgreSQL connectivity has not yet been implemented or tested.**

The `DATABASE_URL` in `.env.example` is currently a configuration template. The backend does not use it yet. Database configuration and integration are planned for a later phase.

## Development notes

- API routes are versioned under `/api/v1` from the first endpoint.
- The current health endpoint reports API process availability only.
- Database connectivity and database health checks will be implemented when backend database configuration is introduced.
- The packing engine will remain deterministic heuristic code.
- AI will only advise using computed results in a later phase; it must not invent package coordinates or utilization metrics.
- Never put secrets in frontend variables or commit a real `.env` file.
- Complete and verify each development phase before proceeding to the next one.
