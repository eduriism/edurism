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


def test_docs_are_off_outside_development(client: TestClient) -> None:
    # test settings carry a real-looking GIT_SHA, like a deployed Lambda
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert client.get(path).status_code == 404


def test_docs_are_on_in_development() -> None:
    from app.config import Settings
    from app.main import create_app

    app = create_app(Settings(_env_file=None, git_sha="dev"))
    with TestClient(app) as dev:
        assert dev.get("/openapi.json").status_code == 200
        assert dev.get("/docs").status_code == 200


def test_validation_error_does_not_echo_the_body(client: TestClient) -> None:
    big = "x" * 100_000
    resp = client.post("/translate", json={"question_id": "frac_add_1", "lang": "de", "pad": big})
    assert resp.status_code == 400
    assert len(resp.content) < 1000
    assert "xxxx" not in resp.text
    detail = resp.json()["detail"]
    assert detail and all("input" not in e and "ctx" not in e for e in detail)
