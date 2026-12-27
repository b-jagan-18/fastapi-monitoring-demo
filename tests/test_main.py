from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_create_get_delete_task():
    r = client.post("/tasks", json={"title": "Write CI pipeline"})
    assert r.status_code == 201
    task = r.json()
    assert task["title"] == "Write CI pipeline"
    assert task["done"] is False

    r = client.get(f"/tasks/{task['id']}")
    assert r.status_code == 200

    r = client.delete(f"/tasks/{task['id']}")
    assert r.status_code == 204

    r = client.get(f"/tasks/{task['id']}")
    assert r.status_code == 404


def test_rejects_empty_title():
    r = client.post("/tasks", json={"title": ""})
    assert r.status_code == 422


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
