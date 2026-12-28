"""A tiny in-memory task API, instrumented with Prometheus metrics."""
import os
import threading
from typing import Annotated

from fastapi import FastAPI, HTTPException, Response, status
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel, StringConstraints

from app.metrics import TASKS_CREATED, TASKS_STORED, PrometheusMiddleware

APP_VERSION = os.getenv("APP_VERSION", "dev")

app = FastAPI(title="Task API", version=APP_VERSION)
app.add_middleware(PrometheusMiddleware)


@app.get("/metrics", include_in_schema=False)
def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


# Leading/trailing spaces are stripped, so "   " is rejected as empty
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class TaskIn(BaseModel):
    title: Title
    done: bool = False


class Task(TaskIn):
    id: int


_tasks: dict[int, Task] = {}
_next_id = 1
# FastAPI runs plain `def` endpoints in a thread pool, so requests can run
# concurrently. The lock stops two requests from getting the same id.
_lock = threading.Lock()


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": APP_VERSION}


@app.get("/tasks")
def list_tasks() -> list[Task]:
    with _lock:
        return list(_tasks.values())


@app.post("/tasks", status_code=status.HTTP_201_CREATED)
def create_task(task: TaskIn) -> Task:
    global _next_id
    with _lock:
        new = Task(id=_next_id, **task.model_dump())
        _tasks[new.id] = new
        _next_id += 1
        TASKS_STORED.set(len(_tasks))
    TASKS_CREATED.inc()
    return new


@app.get("/tasks/{task_id}")
def get_task(task_id: int) -> Task:
    with _lock:
        task = _tasks.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@app.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(task_id: int) -> None:
    with _lock:
        removed = _tasks.pop(task_id, None)
        TASKS_STORED.set(len(_tasks))
    if removed is None:
        raise HTTPException(status_code=404, detail="Task not found")
