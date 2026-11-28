import json

from fastapi.testclient import TestClient


def test_health_ok(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "version": "test-sha"}


def test_cors_allows_configured_origin(client: TestClient) -> None:
    resp = client.options(
        "/translate",
        headers={
            "Origin": "https://main.example.amplifyapp.com",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert resp.status_code == 200
    assert resp.headers["access-control-allow-origin"] == "https://main.example.amplifyapp.com"


def test_cors_rejects_other_origin(client: TestClient) -> None:
    resp = client.get("/health", headers={"Origin": "https://evil.example.com"})
    assert resp.status_code == 200
    assert "access-control-allow-origin" not in resp.headers


def test_one_log_line_per_request(client: TestClient, request_log: list[dict]) -> None:
    client.get("/health")
    assert len(request_log) == 1
    line = request_log[0]
    assert line["route"] == "/health"
    assert line["method"] == "GET"
    assert line["status"] == 200
    assert isinstance(line["latency_ms"], float)
    assert "cached" not in line


def test_log_uses_route_template_not_raw_path(client: TestClient, request_log: list[dict]) -> None:
    client.get("/no/such/path?secret=1")
    assert [(line["route"], line["status"]) for line in request_log] == [("unmatched", 404)]


def test_lambda_handler_serves_an_http_api_event() -> None:
    from app.main import handler

    event = {
        "version": "2.0",
        "routeKey": "$default",
        "rawPath": "/health",
        "rawQueryString": "",
        "headers": {"host": "api.example.com"},
        "requestContext": {
            "http": {
                "method": "GET",
                "path": "/health",
                "protocol": "HTTP/1.1",
                "sourceIp": "203.0.113.1",
                "userAgent": "pytest",
            },
            "stage": "$default",
            "requestId": "test",
        },
        "isBase64Encoded": False,
    }
    response = handler(event, object())
    assert response["statusCode"] == 200
    assert json.loads(response["body"])["status"] == "ok"
