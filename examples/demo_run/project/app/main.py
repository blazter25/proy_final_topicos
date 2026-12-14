"""FastAPI application exposing the Task Manager API."""

from typing import Annotated

from fastapi import FastAPI, HTTPException, Query, Response

from app.models import Status, Task, TaskCreate, TaskUpdate
from app.repository import TaskRepository

app = FastAPI(
    title="Task Manager API",
    version="1.0.0",
    description="Create, list, update and delete personal tasks stored in memory.",
)
repository = TaskRepository()


def _get_or_404(task_id: int) -> Task:
    """Return the task or raise a 404 error with a clear message."""
    task = repository.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")
    return task


@app.get("/health")
def health() -> dict[str, str]:
    """Liveness check."""
    return {"status": "ok"}


@app.post("/tasks", response_model=Task, status_code=201)
def create_task(data: TaskCreate) -> Task:
    """Create a task."""
    return repository.create(data)


@app.get("/tasks", response_model=list[Task])
def list_tasks(
    status: Status | None = None,
    priority: Annotated[int | None, Query(ge=1, le=5)] = None,
) -> list[Task]:
    """List tasks, optionally filtered by status and priority."""
    return repository.list_all(status=status, priority=priority)


@app.get("/tasks/{task_id}", response_model=Task)
def get_task(task_id: int) -> Task:
    """Return a single task."""
    return _get_or_404(task_id)


@app.patch("/tasks/{task_id}", response_model=Task)
def update_task(task_id: int, data: TaskUpdate) -> Task:
    """Partially update a task."""
    task = repository.update(task_id, data)
    if task is None:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")
    return task


@app.delete("/tasks/{task_id}", status_code=204)
def delete_task(task_id: int) -> Response:
    """Delete a task."""
    if not repository.delete(task_id):
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")
    return Response(status_code=204)
