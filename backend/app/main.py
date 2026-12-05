from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.responses import JSONResponse

from app.core.config import settings
from app.database.session import get_db_session

app = FastAPI(
    title="PackSmart API",
    version="0.1.0",
    description="API foundation for the PackSmart packing workspace.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


@app.get("/api/v1/health", tags=["health"])
def health_check() -> dict[str, str]:
    """Report that the API process is responding."""
    return {"status": "ok", "service": "packsmart-api"}


@app.get("/api/v1/health/database", tags=["health"])
def database_health_check(session: Session = Depends(get_db_session)) -> dict[str, str]:
    """Report database readiness without exposing connection details."""
    try:
        session.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return JSONResponse(
            status_code=503,
            content={"status": "unavailable", "service": "packsmart-api", "database": "unavailable"},
        )
    return {"status": "ok", "service": "packsmart-api", "database": "ok"}
