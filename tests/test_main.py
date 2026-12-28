import threading
import time

import pytest
from fastapi.testclient import TestClient

from app import main
from app.main import TaskIn, app

client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_state():
    """Give every test an empty task store, so tests can't affect each other."""
    with main._lock:
        main._tasks.clear()
        main._next_id = 1
        main.TASKS_STORED.set(0)
    yield


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_create_get_delete_task():
    r = client.post("/tasks", json={"title": "Write CI pipeline"})
    assert r.status_code == 201
    task = r.json()
    assert task == {"id": 1, "title": "Write CI pipeline", "done": False}

    r = client.get(f"/tasks/{task['id']}")
    assert r.status_code == 200

    r = client.delete(f"/tasks/{task['id']}")
    assert r.status_code == 204

    r = client.get(f"/tasks/{task['id']}")
    assert r.status_code == 404


def test_list_tasks():
    client.post("/tasks", json={"title": "a"})
    client.post("/tasks", json={"title": "b", "done": True})
    titles = [t["title"] for t in client.get("/tasks").json()]
    assert titles == ["a", "b"]


def test_delete_missing_task_returns_404():
    assert client.delete("/tasks/12345").status_code == 404


@pytest.mark.parametrize("title", ["", "   ", "x" * 201])
def test_rejects_invalid_title(title):
    r = client.post("/tasks", json={"title": title})
    assert r.status_code == 422


def test_title_is_trimmed():
    r = client.post("/tasks", json={"title": "  hello  "})
    assert r.json()["title"] == "hello"


def test_concurrent_creates_get_unique_ids(monkeypatch):
    """Many threads creating tasks at once must never reuse an id."""
    real_task = main.Task

    def slow_task(**kwargs):  # widen the race window, like a slow server would
        time.sleep(0.001)
        return real_task(**kwargs)

    monkeypatch.setattr(main, "Task", slow_task)
    ids = []

    def worker():
        for _ in range(50):
            ids.append(main.create_task(TaskIn(title="t")).id)

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert len(ids) == 400
    assert len(set(ids)) == 400
    assert len(main._tasks) == 400


def test_metrics_endpoint_exposes_request_metrics():
    client.get("/tasks/999")  # a 404 on a templated route
    body = client.get("/metrics").text
    assert 'http_requests_total{method="GET",path="/tasks/{task_id}",status="404"}' in body
    assert "http_request_duration_seconds_bucket" in body
    assert "tasks_created_total" in body


def test_metrics_endpoint_does_not_count_itself():
    client.get("/metrics")
    body = client.get("/metrics").text
    assert 'path="/metrics"' not in body


def test_wrong_method_is_labelled_with_route_template():
    assert client.put("/tasks/1", json={}).status_code == 405
    body = client.get("/metrics").text
    assert 'http_requests_total{method="PUT",path="/tasks/{task_id}",status="405"}' in body


def test_unknown_urls_share_one_label():
    client.get("/does-not-exist/1")
    client.get("/does-not-exist/2")
    body = client.get("/metrics").text
    assert 'path="unmatched",status="404"' in body
    assert "does-not-exist" not in body


def test_tasks_stored_gauge_tracks_creates_and_deletes():
    a = client.post("/tasks", json={"title": "a"}).json()
    client.post("/tasks", json={"title": "b"})
    client.delete(f"/tasks/{a['id']}")
    body = client.get("/metrics").text
    assert "tasks_stored 1.0" in body
