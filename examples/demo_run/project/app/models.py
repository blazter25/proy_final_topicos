"""Pydantic schemas for the Task Manager API."""

from datetime import UTC, date, datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Status(StrEnum):
    """Allowed task states."""

    TODO = "todo"
    IN_PROGRESS = "in_progress"
    DONE = "done"


def ensure_not_past(value: date | None) -> date | None:
    """Reject due dates earlier than today (today itself is valid)."""
    if value is not None and value < datetime.now(UTC).date():
        raise ValueError("due_date cannot be in the past")
    return value



class TaskCreate(BaseModel):
    """Payload used to create a task."""

    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    status: Status = Status.TODO
    priority: int = Field(default=3, ge=1, le=5)
    due_date: date | None = None

    @field_validator("due_date")
    @classmethod
    def due_date_not_in_past(cls, value: date | None) -> date | None:
        """Validate that the due date is not in the past."""
        return ensure_not_past(value)



class TaskUpdate(BaseModel):
    """Payload used to partially update a task (only the provided fields change)."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    status: Status | None = None
    priority: int | None = Field(default=None, ge=1, le=5)
    due_date: date | None = None

    @field_validator("title", "status", "priority")
    @classmethod
    def reject_null(cls, value: object) -> object:
        """Required fields can be omitted but never set to null."""
        if value is None:
            raise ValueError("this field cannot be null")
        return value

    @field_validator("due_date")
    @classmethod
    def due_date_not_in_past(cls, value: date | None) -> date | None:
        """Validate that the due date is not in the past."""
        return ensure_not_past(value)



class Task(BaseModel):
    """Task returned by the API."""

    id: int
    title: str
    description: str | None
    status: Status
    priority: int
    due_date: date | None
    created_at: datetime
    updated_at: datetime
