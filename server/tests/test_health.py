import logging

from fastapi.testclient import TestClient

from app.main import _SkipHealthChecks


def test_health_reports_uptime(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert isinstance(body["uptime"], int)


def test_unknown_route_is_json_404(client: TestClient) -> None:
    response = client.get("/api/nowhere")

    assert response.status_code == 404
    assert response.json() == {"detail": "Not Found"}


def test_health_checks_are_not_logged() -> None:
    def access(path: str) -> logging.LogRecord:
        return logging.LogRecord(
            "uvicorn.access",
            logging.INFO,
            "",
            0,
            '%s - "%s %s HTTP/%s" %d',
            ("127.0.0.1:1", "GET", path, "1.1", 200),
            None,
        )

    assert not _SkipHealthChecks().filter(access("/health"))
    assert _SkipHealthChecks().filter(access("/api/status"))
