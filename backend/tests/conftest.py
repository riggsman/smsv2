"""Pytest configuration and fixtures for CBS backend tests.

The client is session-scoped: the async database engine keeps pooled
connections bound to the event loop that created them, so every test must
share one app instance and one loop.
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="session")
def client():
    """Create a test client for the FastAPI app."""
    with TestClient(app) as ac:
        yield ac
