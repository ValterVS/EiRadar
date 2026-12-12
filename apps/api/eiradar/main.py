import json
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from time import perf_counter

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException

from eiradar.accounts.router import router
from eiradar.accounts.schemas import Status
from eiradar.config import settings
from eiradar.db import Database
from eiradar.evidence.router import router as evidence_router

logger = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings()
    yield


app = FastAPI(
    title="EiRadar",
    version="0.1.0",
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)
app.include_router(router)
app.include_router(evidence_router)


@app.middleware("http")
async def request_policy(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    started = perf_counter()
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    route = getattr(request.scope.get("route"), "path", None)
    logger.info(
        json.dumps(
            {
                "time": datetime.now(UTC).isoformat(),
                "event": "http_request",
                "method": request.method,
                "route": route,
                "status": response.status_code,
                "duration_ms": round((perf_counter() - started) * 1000, 1),
            }
        )
    )
    return response


@app.exception_handler(RequestValidationError)
async def invalid_input(request: Request, error: RequestValidationError) -> JSONResponse:
    return JSONResponse({"code": "invalid_input"}, status_code=422)


@app.exception_handler(HTTPException)
async def http_error(request: Request, error: HTTPException) -> JSONResponse:
    code = error.detail if isinstance(error.detail, str) else "request_failed"
    return JSONResponse({"code": code}, status_code=error.status_code, headers=error.headers)


@app.exception_handler(SQLAlchemyError)
async def database_error(request: Request, error: SQLAlchemyError) -> JSONResponse:
    logger.error(json.dumps({"event": "database_unavailable", "kind": type(error).__name__}))
    return JSONResponse({"code": "unavailable"}, status_code=503)


@app.get("/api/health", operation_id="liveness")
def health() -> Status:
    return Status(status="ok")


@app.get("/api/ready", operation_id="readiness", responses={503: {"model": Status}})
def ready(db: Database, response: Response) -> Status:
    try:
        db.execute(text("SELECT id FROM users LIMIT 1"))
        db.execute(text("SELECT id FROM sources LIMIT 1"))
        db.execute(text("SELECT id FROM processing_jobs LIMIT 1"))
    except SQLAlchemyError:
        response.status_code = 503
        return Status(status="unavailable")
    return Status(status="ok")
