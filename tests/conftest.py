"""Shared pytest fixtures for the closed-loop end-to-end suite."""
from __future__ import annotations

import os
import sys

import pytest

# The /_test/* helpers are gated behind ENABLE_TEST_ENDPOINTS for safety; the
# test suite must explicitly opt in before importing the app.
os.environ.setdefault("ENABLE_TEST_ENDPOINTS", "true")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.store import store  # noqa: E402


@pytest.fixture()
def client():
    store.reset()
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def seeded(client):
    resp = client.post("/api/v1/_test/seed")
    assert resp.status_code == 200
    ids = resp.json()["recommendation_ids"]
    return {"rec_a": ids[0], "rec_b": ids[1]}
