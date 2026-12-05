# PackSmart Project Structure

## Existing foundation and planned boundaries

```text
PackSmart/
├── backend/
│   ├── alembic/                  # Versioned database migrations
│   │   ├── versions/
│   │   └── env.py
│   ├── app/
│   │   ├── api/v1/endpoints/     # Thin versioned HTTP adapters (future)
│   │   ├── algorithms/           # Pure deterministic packing domain (Phase 5)
│   │   ├── core/                 # Environment configuration/shared primitives
│   │   ├── database/             # Declarative base, engine, session lifecycle
│   │   ├── models/               # SQLAlchemy source and run-snapshot mappings
│   │   ├── repositories/         # Focused persistence queries (future)
│   │   ├── schemas/              # Pydantic request/response contracts (future)
│   │   ├── services/             # Transactions/use cases (future)
│   │   └── main.py               # FastAPI composition and health routes
│   ├── tests/                    # Unit and PostgreSQL integration tests
│   ├── .python-version
│   ├── alembic.ini
│   └── requirements.txt
├── docs/
│   ├── API_SPECIFICATION.md
│   ├── DATABASE_SCHEMA.md
│   ├── PACKING_ENGINE_DESIGN.md
│   ├── PHASE_2_REPORT.md
│   ├── PROJECT_STRUCTURE.md
│   ├── SYSTEM_ARCHITECTURE.md
│   └── superpowers/plans/        # Implementation plan notes
├── frontend/
│   ├── app/                      # Next.js App Router and current landing page
│   ├── components/               # Shared visual components (future)
│   ├── features/                 # Auth/projects/packing/results/advisor (future)
│   ├── hooks/                    # Shared React hooks (future)
│   ├── lib/                      # Client/runtime utilities (future)
│   ├── services/                 # Typed API integration (future)
│   ├── types/                    # Shared frontend contracts (future)
│   └── public/                   # Static frontend assets
├── .env.example                  # Placeholder-only local config template
├── .gitignore
├── docker-compose.yml            # Local PostgreSQL 17 service
└── README.md
```

## Directory responsibilities

### Backend

- `app/api/v1/endpoints`: translates HTTP requests and responses; no direct packing logic.
- `app/core`: typed settings, error handling, future auth primitives.
- `app/database`: engine, `Session` factory/dependency, metadata base.
- `app/models`: SQLAlchemy 2.x table mappings and relational constraints.
- `app/repositories`: database queries isolated from route code; add when use cases need them.
- `app/schemas`: Pydantic boundary contracts distinct from ORM models.
- `app/services`: ownership, transaction, and orchestration logic.
- `app/algorithms`: pure package contracts and independent deterministic strategies.
- `alembic`: schema history; migrations are explicit, reviewed, and never run automatically on API startup.
- `tests`: unit tests plus integration tests that require a configured PostgreSQL database.

### Frontend

- `app`: routes, root layout, global styling; the current landing page is an initialization indicator.
- `features`: modules for authentication, projects, containers, packages, packing, visualization, analytics, and advisor.
- `components`: reusable presentation components, grouped by purpose when they exist.
- `services`: one typed API client and feature service calls.
- `types`: API response/request types; placement values are consumed from backend results.
- `lib`/`hooks`: shared browser-safe utilities and React hooks.

Folders marked future are architecture boundaries, not claims that their functionality already exists.
