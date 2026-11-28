"""Offline tests for infra/smoke.py against a local stub HTTP server (127.0.0.1, no network)."""

from __future__ import annotations

import importlib.util
import json
import sys
import threading
from collections.abc import Iterator
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[2]
SMOKE_PATH = REPO / "infra" / "smoke.py"
ORIGIN = "https://d111.cloudfront.net"
SHA = "83f944a0123456789abcdef0123456789abcdef0"
PREPARED = {"de", "en", "tr", "es"}
KNOWN_IDS = {"entry_area_rect", "entry_linear_eq", "q1", "q2", "q3"}


def _load_smoke() -> ModuleType:
    spec = importlib.util.spec_from_file_location("infra_smoke", SMOKE_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["infra_smoke"] = module  # dataclasses resolve annotations through sys.modules
    spec.loader.exec_module(module)
    return module


smoke = _load_smoke()


@dataclass
class Stub:
    """Behaviour of the fake API + web app. Tests tweak the fields."""

    health_status: int = 200
    sha: str = SHA
    allowed_origin: str = ORIGIN
    throttle_first: int = 0  # answer 429 this many times per (id, lang) before working
    retry_after: str = ""
    reject: set[str] = field(default_factory=set)  # ids that answer 422 for any new language
    fail_500: set[str] = field(default_factory=set)
    spa_fallback: bool = True
    web_content: dict = field(
        default_factory=lambda: {
            "version": "2.0",
            "entries": [{"id": "entry_area_rect", "class_language": "de", "text": {"de": "…"}}],
        }
    )
    cache: set[tuple[str, str]] = field(default_factory=set)
    throttled: dict[tuple[str, str], int] = field(default_factory=dict)
    requests: list[tuple[str, str, str]] = field(default_factory=list)  # method, path, body
    lock: threading.Lock = field(default_factory=threading.Lock)


LONG_TEXT = "Ein Rechteck ist 8 m lang und 5 m breit. " * 20


def make_handler(stub: Stub) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002 (stdlib signature)
            pass

        def _send(
            self,
            status: int,
            body: Any,
            ctype: str = "application/json",
            headers: dict[str, str] | None = None,
        ) -> None:
            raw = body if isinstance(body, bytes) else json.dumps(body).encode()
            self.send_response(status)
            self.send_header("content-type", ctype)
            self.send_header("content-length", str(len(raw)))
            for k, v in (headers or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:  # noqa: N802
            with stub.lock:
                stub.requests.append(("GET", self.path, ""))
            if self.path == "/health":
                if stub.health_status != 200:
                    self._send(stub.health_status, {"detail": "boom"})
                else:
                    self._send(200, {"status": "ok", "version": stub.sha})
            elif self.path == "/web/":
                self._send(200, b"<!doctype html>", "text/html; charset=utf-8")
            elif self.path == "/web/teacher":
                if stub.spa_fallback:
                    self._send(200, b"<!doctype html>", "text/html")
                else:
                    self._send(403, b"<Error>AccessDenied</Error>", "application/xml")
            elif self.path == "/web/content/content.json":
                self._send(200, stub.web_content)
            else:
                self._send(404, {"detail": "Not Found"})

        def do_OPTIONS(self) -> None:  # noqa: N802
            with stub.lock:
                stub.requests.append(("OPTIONS", self.path, ""))
            origin = self.headers.get("origin", "")
            if origin == stub.allowed_origin:
                self._send(204, b"", "text/plain", {"access-control-allow-origin": origin})
            else:
                self._send(400, b"Disallowed CORS origin", "text/plain")

        def do_POST(self) -> None:  # noqa: N802
            raw = self.rfile.read(int(self.headers.get("content-length", "0"))).decode()
            with stub.lock:
                stub.requests.append(("POST", self.path, raw))
            if self.path != "/translate":
                self._send(404, {"detail": "Not Found"})
                return
            body = json.loads(raw)
            qid, lang = body["question_id"], body["lang"]
            if not lang.islower() or " " in lang:
                self._send(400, {"detail": [{"msg": "bad lang"}]})
                return
            if qid not in KNOWN_IDS:
                self._send(404, {"detail": "Unknown question_id."})
                return
            if lang in PREPARED:
                self._ok(qid, lang, "human", cached=True)
                return
            key = (qid, lang)
            with stub.lock:
                seen = stub.throttled.get(key, 0)
                if seen < stub.throttle_first:
                    stub.throttled[key] = seen + 1
                    throttle = True
                else:
                    throttle = False
                hit = key in stub.cache
            if throttle:
                extra = {"retry-after": stub.retry_after} if stub.retry_after else {}
                self._send(429, {"detail": "Too many requests"}, headers=extra)
            elif qid in stub.fail_500:
                self._send(500, {"detail": "Internal Server Error"})
            elif qid in stub.reject and not hit:
                self._send(422, {"detail": "Translation failed validation (numbers differ)."})
            else:
                with stub.lock:
                    stub.cache.add(key)
                self._ok(qid, lang, "machine", cached=hit)

        def _ok(self, qid: str, lang: str, status: str, *, cached: bool) -> None:
            self._send(
                200,
                {
                    "question_id": qid,
                    "lang": lang,
                    "text": LONG_TEXT,
                    "key_terms": [],
                    "translation_status": status,
                    "cached": cached,
                },
            )

    return Handler


@pytest.fixture
def server() -> Iterator[tuple[str, Stub]]:
    stub = Stub()
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(stub))
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{httpd.server_address[1]}", stub
    finally:
        httpd.shutdown()
        httpd.server_close()


@pytest.fixture
def content_file(tmp_path: Path) -> Path:
    content = {
        "version": "2.0",
        "questions": [{"id": "q1"}, {"id": "q2"}, {"id": "q3"}],
        "entries": [
            {"id": "entry_area_rect", "class_language": "de", "text": {"de": "…", "en": "…"}},
        ],
    }
    path = tmp_path / "content.json"
    path.write_text(json.dumps(content), encoding="utf-8")
    return path


def no_sleep(_: float) -> None:
    pass


def run(base: str, content: Path, tmp_path: Path, *extra: str) -> int:
    return smoke.main(
        [
            "--api-url",
            base,
            "--web-url",
            f"{base}/web",
            "--origin",
            ORIGIN,
            "--content",
            str(content),
            "--outputs",
            str(tmp_path / "missing.json"),
            *extra,
        ],
        sleep=no_sleep,
    )


# --------------------------------------------------------------------------- checks


def test_all_checks_pass(server, content_file, tmp_path, capsys) -> None:
    base, stub = server
    assert run(base, content_file, tmp_path) == smoke.EXIT_OK
    out = capsys.readouterr().out
    assert f"git_sha={SHA}" in out
    assert "[FAIL]" not in out and "[SKIP]" not in out
    assert out.strip().endswith("smoke: OK")
    # The prepared probe is the content's demo entry in its class language.
    posts = [json.loads(b) for m, p, b in stub.requests if m == "POST"]
    assert {"question_id": "entry_area_rect", "lang": "de"} in posts
    assert {"question_id": smoke.UNKNOWN_ID, "lang": "de"} in posts


def test_response_text_is_only_printed_as_a_short_prefix(
    server, content_file, tmp_path, capsys
) -> None:
    base, _ = server
    run(base, content_file, tmp_path, "--warm", "uk", "--ids", "q1")
    out = capsys.readouterr().out
    assert LONG_TEXT not in out
    assert LONG_TEXT[:40] not in out


def test_expect_sha_accepts_a_short_sha_and_rejects_another(
    server, content_file, tmp_path, capsys
) -> None:
    base, _ = server
    assert run(base, content_file, tmp_path, "--expect-sha", SHA[:7]) == smoke.EXIT_OK
    assert run(base, content_file, tmp_path, "--expect-sha", "deadbee") == smoke.EXIT_FAIL
    assert "expected deadbee" in capsys.readouterr().out


def test_unhealthy_api_fails_fast(server, content_file, tmp_path, capsys) -> None:
    base, stub = server
    stub.health_status = 500
    assert run(base, content_file, tmp_path, "--warm", "uk") == smoke.EXIT_FAIL
    assert not any(m == "POST" for m, _, _ in stub.requests)  # no warm-up on a broken API
    assert "skipping the rest" in capsys.readouterr().out


def test_wrong_cors_origin_fails(server, content_file, tmp_path, capsys) -> None:
    base, stub = server
    stub.allowed_origin = "http://localhost:5173"
    assert run(base, content_file, tmp_path) == smoke.EXIT_FAIL
    assert "[FAIL] OPTIONS /translate" in capsys.readouterr().out


def test_missing_spa_fallback_fails(server, content_file, tmp_path, capsys) -> None:
    base, stub = server
    stub.spa_fallback = False
    assert run(base, content_file, tmp_path) == smoke.EXIT_FAIL
    assert "[FAIL] GET web /teacher (SPA fallback): status 403" in capsys.readouterr().out


def test_cors_and_web_are_skipped_without_urls(server, content_file, tmp_path, capsys) -> None:
    base, _ = server
    code = smoke.main(
        [
            "--api-url",
            base,
            "--content",
            str(content_file),
            "--outputs",
            str(tmp_path / "missing.json"),
        ],
        sleep=no_sleep,
    )
    assert code == smoke.EXIT_OK
    out = capsys.readouterr().out
    assert "[SKIP] OPTIONS /translate" in out and "[SKIP] GET web" in out


def test_urls_come_from_outputs_json(server, content_file, tmp_path, capsys) -> None:
    base, _ = server
    outputs = tmp_path / "outputs.json"
    outputs.write_text(json.dumps({"api_url": base + "/", "web_url": f"{base}/web"}))
    code = smoke.main(
        ["--outputs", str(outputs), "--content", str(content_file), "--origin", ORIGIN],
        sleep=no_sleep,
    )
    assert code == smoke.EXIT_OK
    assert f"API {base}\n" in capsys.readouterr().out


def test_no_api_url_is_a_config_error(content_file, tmp_path, capsys) -> None:
    code = smoke.main(["--outputs", str(tmp_path / "missing.json")], sleep=no_sleep)
    assert code == smoke.EXIT_CONFIG
    assert "no API URL" in capsys.readouterr().out


def test_unreachable_api_fails(tmp_path, content_file, capsys) -> None:
    code = smoke.main(
        [
            "--api-url",
            "http://127.0.0.1:9",
            "--content",
            str(content_file),
            "--outputs",
            str(tmp_path / "missing.json"),
            "--timeout",
            "2",
        ],
        sleep=no_sleep,
    )
    assert code == smoke.EXIT_FAIL
    assert "[FAIL] GET /health: status 0" in capsys.readouterr().out


# --------------------------------------------------------------------------- warm-up


def test_warm_two_passes_second_is_all_cached(server, content_file, tmp_path, capsys) -> None:
    base, stub = server
    code = run(base, content_file, tmp_path, "--warm", "uk,ar", "--all", "--passes", "2")
    assert code == smoke.EXIT_OK
    out = capsys.readouterr().out
    assert "pass 1: 8 requests: 8 ok (0 cached), 0 rejected (422), 0 errors" in out
    assert "pass 2: 8 requests: 8 ok (8 cached), 0 rejected (422), 0 errors" in out
    assert len(stub.cache) == 8  # 3 questions + 1 entry, x 2 languages


def test_warm_with_ids_only_touches_those(server, content_file, tmp_path) -> None:
    base, stub = server
    assert (
        run(
            base,
            content_file,
            tmp_path,
            "--skip-checks",
            "--warm",
            "uk",
            "--ids",
            "q2,entry_area_rect",
        )
        == smoke.EXIT_OK
    )
    assert stub.cache == {("q2", "uk"), ("entry_area_rect", "uk")}
    assert not any(p == "/health" for _, p, _ in stub.requests)


def test_second_pass_not_cached_fails(server, content_file, tmp_path, capsys, monkeypatch) -> None:
    base, stub = server
    original = smoke.translate_once

    def forget_cache(*args: Any, **kwargs: Any):
        stub.cache.clear()  # a backend whose cache doesn't persist
        return original(*args, **kwargs)

    monkeypatch.setattr(smoke, "translate_once", forget_cache)
    code = run(
        base,
        content_file,
        tmp_path,
        "--skip-checks",
        "--warm",
        "uk",
        "--ids",
        "q1",
        "--passes",
        "2",
    )
    assert code == smoke.EXIT_FAIL
    assert "expected every ok row to be cached:true" in capsys.readouterr().out


def test_429_is_retried_with_backoff(server, content_file, tmp_path) -> None:
    base, stub = server
    stub.throttle_first = 2
    delays: list[float] = []
    row = smoke.translate_once(base, "q1", "uk", sleep=delays.append)
    assert (row.status, row.cached, row.attempts) == (200, False, 3)
    assert delays == [1.0, 2.0]


def test_429_honours_retry_after(server) -> None:
    base, stub = server
    stub.throttle_first = 1
    stub.retry_after = "3"
    delays: list[float] = []
    smoke.translate_once(base, "q1", "uk", sleep=delays.append)
    assert delays == [3.0]


def test_429_gives_up_after_max_retries(server, content_file, tmp_path, capsys) -> None:
    base, stub = server
    stub.throttle_first = 99
    row = smoke.translate_once(base, "q1", "uk", max_retries=2, sleep=no_sleep)
    assert (row.status, row.attempts, row.outcome) == (429, 3, "error")


def test_422_is_a_warning_and_500_a_failure(server, content_file, tmp_path, capsys) -> None:
    base, stub = server
    stub.reject = {"q1"}
    assert (
        run(base, content_file, tmp_path, "--skip-checks", "--warm", "uk", "--ids", "q1,q2")
        == smoke.EXIT_OK
    )
    assert "1 rejected (422), 0 errors" in capsys.readouterr().out

    stub.fail_500 = {"q3"}
    assert (
        run(base, content_file, tmp_path, "--skip-checks", "--warm", "uk", "--ids", "q3")
        == smoke.EXIT_FAIL
    )
    assert "0 rejected (422), 1 errors" in capsys.readouterr().out


def test_warm_keeps_input_order_and_caps_concurrency(server) -> None:
    base, _ = server
    lines: list[str] = []
    rows = smoke.warm(
        base, ["q1", "q2", "q3"], ["uk", "ar"], concurrency=2, out=lines.append, sleep=no_sleep
    )
    assert [(r.id, r.lang) for r in rows] == [
        ("q1", "uk"),
        ("q2", "uk"),
        ("q3", "uk"),
        ("q1", "ar"),
        ("q2", "ar"),
        ("q3", "ar"),
    ]
    assert lines[0] == smoke.TABLE_HEADER and len(lines) == 7


def test_concurrency_above_two_is_refused(tmp_path) -> None:
    with pytest.raises(SystemExit):
        smoke.parse_args(["--concurrency", "4"])


# --------------------------------------------------------------------------- helpers


def test_short_truncates_and_flattens() -> None:
    assert smoke.short("a\nb   c") == "a b c"
    assert smoke.short("x" * 100, 10) == "x" * 9 + "…"


def test_sha_matches() -> None:
    assert smoke.sha_matches(SHA, SHA[:7])
    assert smoke.sha_matches(SHA[:12], SHA)
    assert not smoke.sha_matches(SHA, SHA[:6])
    assert not smoke.sha_matches("dev", SHA)
    assert not smoke.sha_matches("", "")


def test_content_ids_and_probe_from_the_real_content() -> None:
    content = smoke.load_content(smoke.DEFAULT_CONTENT)
    ids = smoke.content_ids(content)
    assert len(ids) == len(content["questions"]) + len(content["entries"])
    assert len(set(ids)) == len(ids)
    qid, lang = smoke.probe_of(content)
    entry = next(e for e in content["entries"] if e["id"] == qid)
    assert lang == entry["class_language"] and lang in entry["text"]


def test_probe_falls_back_without_content() -> None:
    assert smoke.probe_of({}) == smoke.FALLBACK_PROBE


def test_origin_of() -> None:
    assert smoke.origin_of("https://d111.cloudfront.net/some/path") == "https://d111.cloudfront.net"
    assert smoke.origin_of("") == ""


def test_web_content_of_another_version_warns(server, content_file, tmp_path, capsys) -> None:
    base, stub = server
    stub.web_content = {
        "version": "1.0",
        "entries": [{"id": "entry_rectangle", "class_language": "de", "text": {"de": "…"}}],
    }
    assert run(base, content_file, tmp_path) == smoke.EXIT_OK  # a warning, not a failure
    out = capsys.readouterr().out
    assert "[WARN] web content version: web serves content 1.0" in out
    assert "has 2.0" in out
    assert "[WARN] web content vs API content: the API doesn't know the web's entry" in out


def test_web_content_matching_the_api_passes(server, content_file, tmp_path, capsys) -> None:
    base, _ = server
    assert run(base, content_file, tmp_path) == smoke.EXIT_OK
    out = capsys.readouterr().out
    assert "[PASS] web content vs API content: web entry entry_area_rect de: status 200" in out
    assert "[WARN]" not in out
