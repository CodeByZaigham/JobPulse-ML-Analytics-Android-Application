"""Run from the repository root with python -m uvicorn backend.app.main:app."""
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from src.config import ROOT

from . import schemas as s
from .api import Data, ERRORS, router
from .repository import load_snapshot
from .services import Problem

LOG = logging.getLogger("uvicorn.error")


def error(status, detail, headers=None):
    return JSONResponse(s.ErrorResponse(error=detail).model_dump(mode="json"), status_code=status,
                        headers={"Cache-Control": "no-store", **(headers or {})})


def create_app(root: Path = ROOT) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app):
        app.state.snapshot = None
        try:
            app.state.snapshot = load_snapshot(root)
        except Exception:
            # Keep /health and /ready reachable. Details only belong in local server logs.
            LOG.exception("JobPulse data unavailable. Check the export and restart the server.")
        try:
            yield
        finally:
            app.state.snapshot = None

    application = FastAPI(
        title="JobPulse API", version="1.0.0", lifespan=lifespan, debug=False,
        description="Read-only Canada Job Bank analytics and saved one-day vacancy forecasts. "
                    "Start with /api/v1/metadata. Dates describe the exported dataset.",
        swagger_ui_parameters={"persistAuthorization": False, "displayRequestDuration": True},
        generate_unique_id_function=lambda route: route.name,
    )

    @application.exception_handler(Problem)
    async def problem(request: Request, exc: Problem):
        return error(exc.status, exc.detail)

    @application.exception_handler(RequestValidationError)
    async def invalid(request: Request, exc: RequestValidationError):
        # Never echo arbitrary values or unknown keys into the error payload.
        fields = sorted({str(e["loc"][1]) for e in exc.errors()
                         if len(e["loc"]) >= 2 and e["type"] != "extra_forbidden"})
        return error(422, s.ErrorDetail(code="invalid_parameters", fields=fields,
                                       message="Check parameter names, allowed values and date format."))

    @application.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException):
        code, message = {404: ("not_found", "The requested resource does not exist."),
                         405: ("method_not_allowed", "This method is not supported.")}.get(
                             exc.status_code, ("http_error", "The request could not be completed."))
        return error(exc.status_code, s.ErrorDetail(code=code, message=message, fields=[]), exc.headers)

    @application.exception_handler(Exception)
    async def unexpected(request: Request, exc: Exception):
        LOG.exception("JobPulse request failed")
        return error(500, s.ErrorDetail(code="internal_error", message="Unexpected server error.",
                                        fields=[]))

    @application.get("/health", tags=["System"])
    async def health() -> s.Status:
        """The HTTP service can respond, independent of its input files."""
        return s.Status(status="ok")

    @application.get("/ready", tags=["System"], responses={503: ERRORS[503]})
    async def ready(data: Data) -> s.Status:
        """Every required file passed startup checks."""
        return s.Status(status="ready")

    application.include_router(router)
    return application


app = create_app()
