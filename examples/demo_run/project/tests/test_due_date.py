"""Tests for the due date rule of HU-01 and HU-04 (no dates in the past)."""

from datetime import UTC, datetime, timedelta

import pytest


def today_plus(days: int) -> str:
    """ISO date relative to today (UTC), so the tests never expire."""
    return (datetime.now(UTC).date() + timedelta(days=days)).isoformat()


def test_create_rejects_past_due_date(client):
    response = client.post("/tasks", json={"title": "Late", "due_date": today_plus(-1)})
    assert response.status_code == 422
    assert "past" in response.text
    assert client.get("/tasks").json() == []


@pytest.mark.parametrize("offset", [0, 1, 365])
def test_create_accepts_today_and_future_due_dates(client, offset):
    response = client.post("/tasks", json={"title": "On time", "due_date": today_plus(offset)})
    assert response.status_code == 201
    assert response.json()["due_date"] == today_plus(offset)


def test_patch_rejects_past_due_date_and_keeps_task(client):
    created = client.post("/tasks", json={"title": "Plan"}).json()
    response = client.patch(f"/tasks/{created['id']}", json={"due_date": today_plus(-1)})
    assert response.status_code == 422
    assert client.get(f"/tasks/{created['id']}").json()["due_date"] is None


def test_patch_accepts_future_due_date(client):
    created = client.post("/tasks", json={"title": "Plan"}).json()
    response = client.patch(f"/tasks/{created['id']}", json={"due_date": today_plus(7)})
    assert response.status_code == 200
    assert response.json()["due_date"] == today_plus(7)
