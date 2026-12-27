"""A tiny in-memory task API, instrumented with Prometheus metrics."""
import os

from fastapi import FastAPI, HTTPException, Response, status
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel, Field

from app.metrics import TASKS_CREATED, TASKS_STORED, PrometheusMiddleware

APP_VERSION = os.getenv("APP_VERSION", "dev")

app = FastAPI(title="Task API", version=APP_VERSION)
app.add_middleware(PrometheusMiddleware)


@app.get("/metrics", include_in_schema=False)
def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


class TaskIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    done: bool = False


class Task(TaskIn):
    id: int


_tasks: dict[int, Task] = {}
_next_id = 1


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": APP_VERSION}


@app.get("/tasks")
def list_tasks() -> list[Task]:
    return list(_tasks.values())


@app.post("/tasks", status_code=status.HTTP_201_CREATED)
def create_task(task: TaskIn) -> Task:
    global _next_id
    new = Task(id=_next_id, **task.model_dump())
    _tasks[new.id] = new
    _next_id += 1
    TASKS_CREATED.inc()
    TASKS_STORED.set(len(_tasks))
    return new


@app.get("/tasks/{task_id}")
def get_task(task_id: int) -> Task:
    if task_id not in _tasks:
        raise HTTPException(status_code=404, detail="Task not found")
    return _tasks[task_id]


@app.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(task_id: int) -> None:
    if _tasks.pop(task_id, None) is None:
        raise HTTPException(status_code=404, detail="Task not found")
    TASKS_STORED.set(len(_tasks))
