"""Tests for the Task Manager API (HU-01 to HU-06)."""

import pytest
from fastapi.testclient import TestClient


def create_task(client: TestClient, **fields: object) -> dict:
    """Create a task through the API and return its JSON."""
    response = client.post("/tasks", json={"title": "Write report", **fields})
    assert response.status_code == 201, response.text
    return response.json()


# --- HU-06: health ---------------------------------------------------------------------


def test_health_returns_ok(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


# --- HU-01: create ---------------------------------------------------------------------


def test_create_task_applies_defaults(client):
    task = create_task(client)
    assert task["id"] == 1
    assert task["status"] == "todo"
    assert task["priority"] == 3
    assert task["description"] is None
    assert task["due_date"] is None
    assert task["created_at"] == task["updated_at"]


def test_create_task_with_all_fields(client):
    task = create_task(
        client,
        description="Quarterly numbers",
        status="in_progress",
        priority=5,
        due_date="2999-12-31",
    )
    assert task["description"] == "Quarterly numbers"
    assert task["status"] == "in_progress"
    assert task["priority"] == 5
    assert task["due_date"] == "2999-12-31"


def test_create_task_strips_title_whitespace(client):
    assert create_task(client, title="  Pay rent  ")["title"] == "Pay rent"


def test_ids_are_sequential_and_not_reused(client):
    first = create_task(client)
    create_task(client)
    client.delete(f"/tasks/{first['id']}")
    assert create_task(client)["id"] == 3


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"title": ""},
        {"title": "   "},
        {"title": "x" * 101},
        {"title": "ok", "priority": 0},
        {"title": "ok", "priority": 6},
        {"title": "ok", "status": "blocked"},
        {"title": "ok", "description": "d" * 501},
    ],
)
def test_create_task_rejects_invalid_payload(client, payload):
    response = client.post("/tasks", json=payload)
    assert response.status_code == 422
    assert client.get("/tasks").json() == []


# --- HU-02: list and filter ------------------------------------------------------------


def test_list_is_empty_without_tasks(client):
    response = client.get("/tasks")
    assert response.status_code == 200
    assert response.json() == []


def test_list_returns_tasks_ordered_by_id(client):
    create_task(client, title="First")
    create_task(client, title="Second")
    create_task(client, title="Third")
    ids = [task["id"] for task in client.get("/tasks").json()]
    assert ids == [1, 2, 3]


def test_list_filters_by_status(client):
    create_task(client, title="Todo")
    create_task(client, title="Done", status="done")
    tasks = client.get("/tasks", params={"status": "done"}).json()
    assert [task["title"] for task in tasks] == ["Done"]


def test_list_filters_by_priority(client):
    create_task(client, title="Low", priority=1)
    create_task(client, title="Urgent", priority=5)
    tasks = client.get("/tasks", params={"priority": 5}).json()
    assert [task["title"] for task in tasks] == ["Urgent"]


def test_list_combines_filters(client):
    create_task(client, title="A", status="done", priority=5)
    create_task(client, title="B", status="done", priority=1)
    create_task(client, title="C", status="todo", priority=5)
    tasks = client.get("/tasks", params={"status": "done", "priority": 5}).json()
    assert [task["title"] for task in tasks] == ["A"]


@pytest.mark.parametrize("query", ["status=blocked", "priority=0", "priority=6", "priority=abc"])
def test_list_rejects_invalid_filters(client, query):
    assert client.get(f"/tasks?{query}").status_code == 422


# --- HU-03: get ------------------------------------------------------------------------


def test_get_existing_task_returns_all_fields(client):
    created = create_task(client, description="Details")
    response = client.get(f"/tasks/{created['id']}")
    assert response.status_code == 200
    body = response.json()
    assert body == created
    assert {"created_at", "updated_at"} <= body.keys()


def test_get_missing_task_returns_404(client):
    response = client.get("/tasks/99")
    assert response.status_code == 404
    assert response.json() == {"detail": "Task 99 not found"}


# --- HU-04: partial update -------------------------------------------------------------


def test_patch_updates_only_given_fields(client):
    created = create_task(client, description="Keep me", priority=2)
    response = client.patch(f"/tasks/{created['id']}", json={"status": "done"})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "done"
    assert body["priority"] == 2
    assert body["description"] == "Keep me"
    assert body["title"] == created["title"]
    assert body["created_at"] == created["created_at"]
    assert body["updated_at"] >= created["updated_at"]


def test_patch_can_clear_optional_fields(client):
    created = create_task(client, description="Temp", due_date="2999-01-01")
    response = client.patch(f"/tasks/{created['id']}", json={"description": None, "due_date": None})
    assert response.status_code == 200
    assert response.json()["description"] is None
    assert response.json()["due_date"] is None


@pytest.mark.parametrize(
    "payload",
    [
        {"title": ""},
        {"title": None},
        {"priority": 9},
        {"priority": None},
        {"status": "blocked"},
        {"status": None},
        {"unknown_field": 1},
    ],
)
def test_patch_rejects_invalid_payload_and_keeps_task(client, payload):
    created = create_task(client)
    response = client.patch(f"/tasks/{created['id']}", json=payload)
    assert response.status_code == 422
    assert client.get(f"/tasks/{created['id']}").json() == created


def test_patch_missing_task_returns_404(client):
    response = client.patch("/tasks/99", json={"title": "Nope"})
    assert response.status_code == 404


# --- HU-05: delete ---------------------------------------------------------------------


def test_delete_removes_task(client):
    created = create_task(client)
    response = client.delete(f"/tasks/{created['id']}")
    assert response.status_code == 204
    assert response.content == b""
    assert client.get(f"/tasks/{created['id']}").status_code == 404
    assert client.get("/tasks").json() == []


def test_delete_missing_task_returns_404(client):
    assert client.delete("/tasks/99").status_code == 404
