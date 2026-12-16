"""In-memory storage for tasks."""

from datetime import UTC, datetime
from threading import Lock

from app.models import Status, Task, TaskCreate, TaskUpdate


class TaskRepository:
    """Thread-safe in-memory task store."""

    def __init__(self) -> None:
        self._tasks: dict[int, Task] = {}
        self._next_id = 1
        self._lock = Lock()

    def create(self, data: TaskCreate) -> Task:
        """Store a new task and return it."""
        with self._lock:
            now = datetime.now(UTC)
            task = Task(id=self._next_id, **data.model_dump(), created_at=now, updated_at=now)
            self._tasks[task.id] = task
            self._next_id += 1
            return task

    def get(self, task_id: int) -> Task | None:
        """Return a task or None when it does not exist."""
        with self._lock:
            return self._tasks.get(task_id)

    def list_all(self, status: Status | None = None, priority: int | None = None) -> list[Task]:
        """Return tasks ordered by id, optionally filtered by status and/or priority."""
        with self._lock:
            tasks = sorted(self._tasks.values(), key=lambda task: task.id)
        if status is not None:
            tasks = [task for task in tasks if task.status == status]
        if priority is not None:
            tasks = [task for task in tasks if task.priority == priority]
        return tasks

    def update(self, task_id: int, data: TaskUpdate) -> Task | None:
        """Apply the provided fields to a task; return None when it does not exist."""
        with self._lock:
            task = self._tasks.get(task_id)
            if task is None:
                return None
            changes = data.model_dump(exclude_unset=True)
            updated = task.model_copy(update={**changes, "updated_at": datetime.now(UTC)})
            self._tasks[task_id] = updated
            return updated

    def delete(self, task_id: int) -> bool:
        """Remove a task; return False when it does not exist."""
        with self._lock:
            return self._tasks.pop(task_id, None) is not None

    def clear(self) -> None:
        """Remove every task and restart the id counter (used by tests)."""
        with self._lock:
            self._tasks.clear()
            self._next_id = 1
