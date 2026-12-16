"""Shared fixtures for the Task Manager API tests."""

import pytest
from fastapi.testclient import TestClient

from app.main import app, repository


@pytest.fixture(autouse=True)
def clean_repository():
    """Start and finish every test with an empty repository."""
    repository.clear()
    yield
    repository.clear()


@pytest.fixture
def client() -> TestClient:
    """HTTP client bound to the FastAPI app."""
    return TestClient(app)
