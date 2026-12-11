"""Request log: every call that reaches the API, and every failure.

SQL is not written here. Lines go to logs/requests.log and stay off the console.
"""

import logging
import time
from logging.handlers import RotatingFileHandler
from pathlib import Path

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

_LOG_DIR = Path(__file__).resolve().parents[2] / "logs"
_REQUEST_LOG = _LOG_DIR / "requests.log"


def _build_logger() -> logging.Logger:
    _LOG_DIR.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("app.requests")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    if not any(getattr(handler, "baseFilename", None) == str(_REQUEST_LOG) for handler in logger.handlers):
        handler = RotatingFileHandler(
            _REQUEST_LOG,
            maxBytes=5_000_000,
            backupCount=5,
            encoding="utf-8",
        )
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        logger.addHandler(handler)
    return logger


request_logger = _build_logger()


def failure_text(exc: BaseException) -> str:
    """A short failure reason that does not include SQL text."""
    original = getattr(exc, "orig", None)
    message = str(original if original is not None else exc).split("\n", 1)[0].strip()
    return f"{type(exc).__name__}: {message}"[:500]


def remember_failure(request: Request, exc: BaseException) -> None:
    request.state.failure = failure_text(exc)


class RequestLogMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        started = time.perf_counter()
        client = request.client.host if request.client else "-"
        try:
            response = await call_next(request)
        except Exception as exc:
            elapsed = int((time.perf_counter() - started) * 1000)
            request_logger.error(
                "%s %s failed after %sms client=%s %s",
                request.method,
                request.url.path,
                elapsed,
                client,
                failure_text(exc),
            )
            raise
        elapsed = int((time.perf_counter() - started) * 1000)
        failure = getattr(request.state, "failure", None)
        line = "%s %s %s %sms client=%s" % (
            request.method,
            request.url.path,
            response.status_code,
            elapsed,
            client,
        )
        if response.status_code >= 400 or failure:
            request_logger.error("%s %s", line, failure or "request failed")
        else:
            request_logger.info(line)
        return response
