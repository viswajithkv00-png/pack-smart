from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.responses import JSONResponse

from app.api.v1.router import router as api_v1_router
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

app.include_router(api_v1_router, prefix="/api/v1")


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
    """Return validation locations/messages without echoing submitted values."""
    safe_errors = [
        {key: value for key, value in error.items() if key not in {"input", "ctx"}}
        for error in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": safe_errors})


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
        session.rollback()
        return JSONResponse(
            status_code=503,
            content={"status": "unavailable", "service": "packsmart-api", "database": "unavailable"},
        )
    return {"status": "ok", "service": "packsmart-api", "database": "ok"}
