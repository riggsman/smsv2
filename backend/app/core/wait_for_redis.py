"""Block container startup until the shared Redis server accepts connections.

The API and Celery containers join the external ``platform_network`` and use
``platform-redis`` as their broker. Redis is owned by another compose project,
so ``depends_on`` cannot express that dependency. Running this module before
bootstrap/uvicorn/celery makes the dependency explicit and prevents startup
errors when Redis is restarted after the backend.

Usage (container command):
    python -m app.core.wait_for_redis
"""

from __future__ import annotations

import os
import socket
import sys
import time
from urllib.parse import urlparse

from app.core.config import settings


def redis_address(url: str) -> tuple[str, int]:
    parsed = urlparse(url)
    return parsed.hostname or "localhost", parsed.port or 6379


def wait_for_redis(
    *, timeout: float | None = None, interval: float = 2.0, connect_timeout: float = 5.0
) -> bool:
    if timeout is None:
        timeout = float(os.environ.get("REDIS_WAIT_TIMEOUT", "120"))

    host, port = redis_address(settings.REDIS_URL)
    deadline = time.monotonic() + timeout
    attempt = 0
    while True:
        attempt += 1
        try:
            with socket.create_connection((host, port), timeout=connect_timeout):
                print(f"Redis is reachable at {host}:{port}.")
                return True
        except OSError:
            if attempt == 1:
                print(f"Waiting for Redis at {host}:{port}...")
            if time.monotonic() >= deadline:
                print(
                    f"Redis at {host}:{port} did not become reachable "
                    f"within {timeout:g}s.",
                    file=sys.stderr,
                )
                return False
            time.sleep(interval)


def main() -> int:
    return 0 if wait_for_redis() else 1


if __name__ == "__main__":
    raise SystemExit(main())
