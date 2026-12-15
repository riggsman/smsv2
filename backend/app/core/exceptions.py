"""Custom exception handlers for standardized error responses."""

from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError

from app.core.config import settings
from app.core.request_log import remember_failure


def add_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        detail = exc.detail
        if isinstance(detail, dict) and "code" in detail and "message" in detail:
            error_code = str(detail["code"])
            message = str(detail["message"])
            details = detail.get("details")
        else:
            error_code = detail if isinstance(detail, str) else "ERROR"
            message = str(detail)
            details = None
        remember_failure(request, exc)
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "success": False,
                "data": None,
                "meta": None,
                "error": {
                    "code": error_code,
                    "message": message,
                    "details": details,
                },
            },
            headers=getattr(exc, "headers", None),
        )

    @app.exception_handler(IntegrityError)
    async def integrity_error_handler(request: Request, exc: IntegrityError):
        remember_failure(request, exc)
        return JSONResponse(
            status_code=409,
            content={
                "success": False,
                "data": None,
                "meta": None,
                "error": {
                    "code": "INTEGRITY_ERROR",
                    "message": "Database integrity constraint violation",
                    "details": str(exc.orig),
                },
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        remember_failure(request, exc)
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "data": None,
                "meta": None,
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "An unexpected error occurred",
                    "details": None if not settings.DEBUG else str(exc),
                },
            },
        )
