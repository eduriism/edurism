"""Smoke test (and cache warmer) for the deployed Edurism API and web app.

Python 3.11+ standard library only, so it runs anywhere without the backend venv:

    python infra/smoke.py                         # API URL + web URL from infra/.build/outputs.json
    python infra/smoke.py --api-url https://abc.execute-api.eu-west-1.amazonaws.com
    python infra/smoke.py --expect-sha "$(git rev-parse HEAD)"
    python infra/smoke.py --warm uk,ar            # also translate every question + entry
    python infra/smoke.py --warm uk,ar --passes 2 # second pass must be all cached:true
    python infra/smoke.py --warm uk --ids entry_area_rect,ccss_3_md_c_7_b_1

Checks (docs/BUILD_PLAN.md 1.5):
    GET  /health                      200, prints the deployed git sha (`version`)
    POST /translate (prepared lang)   200 with text
    OPTIONS /translate (CORS)         access-control-allow-origin == --origin (default: web URL)
    POST /translate bad lang          400
    POST /translate unknown id        404
    GET  <web_url>, a deep path, /content/content.json   200 (SPA fallback for the deep path)
    web content vs API                WARN if the web's content.json has another version than
                                      --content, or the API doesn't know the web's entry ids

Warm-up (`--warm`): POST /translate for every (id, lang) with at most 2 requests in flight,
retrying 429 with backoff. A 422 (translation failed validation) is reported as a warning:
the app then quietly falls back to the class language for that one text.

Response texts are never printed beyond a short prefix. No AWS credentials are needed: this
script only talks HTTP to the public URLs.

Exit codes: 0 = all good; 1 = a check or a warm-up request failed; 2 = usage/config problem.
"""

from __future__ import annotations

import argparse
import json
import sys
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Iterable, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

INFRA_DIR = Path(__file__).resolve().parent
DEFAULT_OUTPUTS = INFRA_DIR / ".build" / "outputs.json"
DEFAULT_CONTENT = INFRA_DIR.parent / "content" / "content.json"

EXIT_OK = 0
EXIT_FAIL = 1
EXIT_CONFIG = 2

USER_AGENT = "edurism-smoke/1"
DEFAULT_TIMEOUT = 35.0  # API Gateway cuts requests at ~30 s
MAX_CONCURRENCY = 2  # keeps Bedrock + Lambda reserved concurrency comfortable
MAX_RETRIES = 5
BACKOFF_BASE = 1.0
BACKOFF_CAP = 20.0
PREFIX_LEN = 32

# Fallback probe when content.json can't be read: a demo entry in its class language.
FALLBACK_PROBE = ("entry_area_rect", "de")
UNKNOWN_ID = "smoke_test_unknown_id"
BAD_LANG = "NOT A LANG"
DEEP_PATH = "/teacher"


# --------------------------------------------------------------------------- HTTP


@dataclass
class Response:
    status: int  # 0 = no HTTP response (network error, timeout)
    headers: dict[str, str] = field(default_factory=dict)  # lower-cased names
    body: bytes = b""
    latency_ms: float = 0.0
    error: str = ""

    def json(self) -> Any:
        try:
            return json.loads(self.body.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            return None


def _opener(url: str) -> urllib.request.OpenerDirector:
    host = urlsplit(url).hostname or ""
    if host in ("127.0.0.1", "localhost", "::1"):
        # Never route a local server through a system proxy.
        return urllib.request.build_opener(urllib.request.ProxyHandler({}))
    return urllib.request.build_opener()


def http(
    method: str,
    url: str,
    *,
    payload: Any = None,
    headers: dict[str, str] | None = None,
    timeout: float = DEFAULT_TIMEOUT,
) -> Response:
    """One HTTP request. Never raises: a failure is a Response with status 0 and `error`."""
    data = None
    all_headers = {"user-agent": USER_AGENT, **(headers or {})}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        all_headers["content-type"] = "application/json"
    req = urllib.request.Request(url, data=data, method=method, headers=all_headers)
    start = time.perf_counter()
    try:
        with _opener(url).open(req, timeout=timeout) as res:
            body = res.read()
            status = res.status
            got = {k.lower(): v for k, v in res.headers.items()}
    except urllib.error.HTTPError as exc:
        body = exc.read() or b""
        status = exc.code
        got = {k.lower(): v for k, v in (exc.headers or {}).items()}
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        reason = getattr(exc, "reason", exc)
        return Response(
            status=0,
            latency_ms=_ms(start),
            error=f"{type(exc).__name__}: {reason}",
        )
    return Response(status=status, headers=got, body=body, latency_ms=_ms(start))


def _ms(start: float) -> float:
    return round((time.perf_counter() - start) * 1000, 1)


def short(value: Any, n: int = PREFIX_LEN) -> str:
    """A one-line prefix, so response texts never end up in full in a terminal or log."""
    text = " ".join(str(value).split())
    return text if len(text) <= n else text[: n - 1] + "…"


def detail_of(res: Response) -> str:
    if res.status == 0:
        return short(res.error, 60)
    body = res.json()
    if isinstance(body, dict) and "detail" in body:
        return short(body["detail"], 60)
    return short(res.body.decode("utf-8", "replace"), 60)


def origin_of(url: str) -> str:
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}" if parts.scheme and parts.netloc else ""


# --------------------------------------------------------------------------- checks


@dataclass
class Check:
    name: str
    ok: bool | None  # None = skipped
    detail: str
    warn: bool = False  # shown as WARN; doesn't fail the run

    @property
    def label(self) -> str:
        if self.warn:
            return "WARN"
        return {True: "PASS", False: "FAIL", None: "SKIP"}[self.ok]


def sha_matches(deployed: str, expected: str) -> bool:
    """Full or abbreviated (>= 7 chars) git sha on either side."""
    a, b = deployed.strip().lower(), expected.strip().lower()
    if not a or not b:
        return False
    if a == b:
        return True
    return min(len(a), len(b)) >= 7 and (a.startswith(b) or b.startswith(a))


def check_health(api: str, timeout: float, expect_sha: str = "") -> Check:
    res = http("GET", f"{api}/health", timeout=timeout)
    body = res.json()
    if res.status != 200 or not isinstance(body, dict) or body.get("status") != "ok":
        return Check("GET /health", False, f"status {res.status}: {detail_of(res)}")
    sha = str(body.get("version") or body.get("git_sha") or "")
    if expect_sha and not sha_matches(sha, expect_sha):
        return Check("GET /health", False, f"git_sha={sha} but expected {expect_sha}")
    note = " (matches --expect-sha)" if expect_sha else ""
    return Check("GET /health", True, f"git_sha={sha}{note} in {res.latency_ms:.0f} ms")


def check_prepared(api: str, question_id: str, lang: str, timeout: float) -> Check:
    name = f"POST /translate {question_id} {lang} (prepared)"
    res = http(
        "POST",
        f"{api}/translate",
        payload={"question_id": question_id, "lang": lang},
        timeout=timeout,
    )
    body = res.json()
    if res.status != 200 or not isinstance(body, dict):
        return Check(name, False, f"status {res.status}: {detail_of(res)}")
    if body.get("question_id") != question_id or not body.get("text"):
        return Check(name, False, "200 but the body is missing question_id or text")
    return Check(
        name,
        True,
        f"200 status={body.get('translation_status')} cached={body.get('cached')} "
        f"text={short(body.get('text'), 24)!r}",
    )


def check_cors(api: str, origin: str, timeout: float) -> Check:
    name = "OPTIONS /translate (CORS preflight)"
    if not origin:
        return Check(name, None, "no --origin and no web URL to derive it from")
    res = http(
        "OPTIONS",
        f"{api}/translate",
        headers={
            "origin": origin,
            "access-control-request-method": "POST",
            "access-control-request-headers": "content-type",
        },
        timeout=timeout,
    )
    allowed = res.headers.get("access-control-allow-origin", "")
    if res.status not in (200, 204) or allowed not in (origin, "*"):
        return Check(
            name,
            False,
            f"status {res.status}, access-control-allow-origin={allowed!r} for origin {origin}",
        )
    return Check(name, True, f"{res.status}, allows {origin}")


def check_status(
    api: str, name: str, payload: dict[str, str], expected: int, timeout: float
) -> Check:
    res = http("POST", f"{api}/translate", payload=payload, timeout=timeout)
    ok = res.status == expected
    return Check(name, ok, f"status {res.status}" + ("" if ok else f": {detail_of(res)}"))


def check_web(web: str, timeout: float) -> list[Check]:
    checks = []
    for label, path, want in (
        ("GET web /", "/", "text/html"),
        (f"GET web {DEEP_PATH} (SPA fallback)", DEEP_PATH, "text/html"),
        ("GET web /content/content.json", "/content/content.json", "json"),
    ):
        res = http("GET", f"{web}{path}", timeout=timeout)
        ctype = res.headers.get("content-type", "")
        ok = res.status == 200 and want in ctype
        checks.append(Check(label, ok, f"status {res.status}, content-type {ctype or '-'}"))
    return checks


def check_web_content(api: str, web: str, local_version: str | None, timeout: float) -> list[Check]:
    """Does the web app's content match the API's? A web app on other content than the API
    gets 404 from /translate for its ids (e.g. a v1 web app against a v2 API)."""
    name = "web content vs API content"
    res = http("GET", f"{web}/content/content.json", timeout=timeout)
    doc = res.json() if res.status == 200 else None
    if not isinstance(doc, dict):
        return [Check(name, None, f"can't read the web's content.json (status {res.status})")]
    web_version = str(doc.get("version", "?"))
    checks = []
    if local_version and web_version != local_version:
        checks.append(
            Check(
                "web content version",
                None,
                f"web serves content {web_version}, this checkout (deployed to the API) has "
                f"{local_version}",
                warn=True,
            )
        )
    probe = probe_of(doc)
    if probe == FALLBACK_PROBE and not doc.get("entries"):
        return [*checks, Check(name, None, f"web content {web_version} has no entries to probe")]
    qid, lang = probe
    status = http(
        "POST", f"{api}/translate", payload={"question_id": qid, "lang": lang}, timeout=timeout
    ).status
    if status == 404:
        checks.append(
            Check(
                name,
                None,
                f"the API doesn't know the web's entry {qid!r} (web content {web_version}): "
                "web and API serve different content",
                warn=True,
            )
        )
    else:
        checks.append(Check(name, status == 200, f"web entry {qid} {lang}: status {status}"))
    return checks


def run_checks(
    api: str,
    *,
    web: str = "",
    origin: str = "",
    probe: tuple[str, str] = FALLBACK_PROBE,
    expect_sha: str = "",
    timeout: float = DEFAULT_TIMEOUT,
    content_version: str | None = None,
) -> list[Check]:
    checks = [check_health(api, timeout, expect_sha)]
    if checks[0].ok is False:
        return checks  # nothing else can work
    qid, lang = probe
    checks.append(check_prepared(api, qid, lang, timeout))
    checks.append(check_cors(api, origin, timeout))
    checks.append(
        check_status(
            api,
            "POST /translate bad lang -> 400",
            {"question_id": qid, "lang": BAD_LANG},
            400,
            timeout,
        )
    )
    checks.append(
        check_status(
            api,
            "POST /translate unknown id -> 404",
            {"question_id": UNKNOWN_ID, "lang": lang},
            404,
            timeout,
        )
    )
    if web:
        checks.extend(check_web(web, timeout))
        checks.extend(check_web_content(api, web, content_version, timeout))
    else:
        checks.append(Check("GET web", None, "no --web-url and none in outputs.json"))
    return checks


# --------------------------------------------------------------------------- warm-up


@dataclass
class WarmRow:
    id: str
    lang: str
    status: int
    cached: bool | None
    latency_ms: float
    attempts: int
    note: str = ""

    @property
    def outcome(self) -> str:
        if self.status == 200:
            return "ok"
        if self.status == 422:
            return "rejected"  # expected possibility: the app falls back to the class language
        return "error"


def retry_delay(res: Response, attempt: int) -> float:
    """Retry-After (seconds) when the server sends one, else exponential backoff."""
    header = res.headers.get("retry-after", "")
    try:
        if header:
            return min(max(float(header), 0.0), BACKOFF_CAP)
    except ValueError:
        pass
    return min(BACKOFF_BASE * (2**attempt), BACKOFF_CAP)


def translate_once(
    api: str,
    question_id: str,
    lang: str,
    *,
    timeout: float = DEFAULT_TIMEOUT,
    max_retries: int = MAX_RETRIES,
    sleep: Callable[[float], None] = time.sleep,
) -> WarmRow:
    attempt = 0
    while True:
        res = http(
            "POST",
            f"{api}/translate",
            payload={"question_id": question_id, "lang": lang},
            timeout=timeout,
        )
        if res.status == 429 and attempt < max_retries:
            sleep(retry_delay(res, attempt))
            attempt += 1
            continue
        body = res.json()
        cached = body.get("cached") if res.status == 200 and isinstance(body, dict) else None
        note = "" if res.status == 200 else detail_of(res)
        return WarmRow(
            id=question_id,
            lang=lang,
            status=res.status,
            cached=cached if isinstance(cached, bool) else None,
            latency_ms=res.latency_ms,
            attempts=attempt + 1,
            note=note,
        )


TABLE_HEADER = f"{'id':<28} {'lang':<6} {'status':>6} {'cached':<6} {'ms':>8} {'try':>3}  note"


def format_row(row: WarmRow) -> str:
    cached = "-" if row.cached is None else str(row.cached).lower()
    return (
        f"{short(row.id, 28):<28} {row.lang:<6} {row.status:>6} {cached:<6} "
        f"{row.latency_ms:>8.0f} {row.attempts:>3}  {row.note}"
    ).rstrip()


def warm(
    api: str,
    ids: Sequence[str],
    langs: Sequence[str],
    *,
    concurrency: int = MAX_CONCURRENCY,
    timeout: float = DEFAULT_TIMEOUT,
    max_retries: int = MAX_RETRIES,
    sleep: Callable[[float], None] = time.sleep,
    out: Callable[[str], None] = print,
) -> list[WarmRow]:
    """Translate every (id, lang); prints one table row per finished request. Input order kept."""
    jobs = [(qid, lang) for lang in langs for qid in ids]
    workers = max(1, min(concurrency, MAX_CONCURRENCY))
    lock = threading.Lock()
    rows: dict[tuple[str, str], WarmRow] = {}
    out(TABLE_HEADER)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {
            pool.submit(
                translate_once,
                api,
                qid,
                lang,
                timeout=timeout,
                max_retries=max_retries,
                sleep=sleep,
            ): (qid, lang)
            for qid, lang in jobs
        }
        for fut in as_completed(futures):
            row = fut.result()
            with lock:
                rows[futures[fut]] = row
                out(format_row(row))
    return [rows[job] for job in jobs]


@dataclass
class WarmSummary:
    total: int
    ok: int
    cached: int
    rejected: int
    errors: int

    @property
    def line(self) -> str:
        return (
            f"{self.total} requests: {self.ok} ok ({self.cached} cached), "
            f"{self.rejected} rejected (422), {self.errors} errors"
        )


def summarize(rows: Iterable[WarmRow]) -> WarmSummary:
    rows = list(rows)
    return WarmSummary(
        total=len(rows),
        ok=sum(r.outcome == "ok" for r in rows),
        cached=sum(r.outcome == "ok" and r.cached is True for r in rows),
        rejected=sum(r.outcome == "rejected" for r in rows),
        errors=sum(r.outcome == "error" for r in rows),
    )


# --------------------------------------------------------------------------- inputs


def load_outputs(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as exc:
        raise SystemExit(f"error: can't read {path}: {exc}") from exc
    return data if isinstance(data, dict) else {}


def load_content(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def content_ids(content: dict[str, Any]) -> list[str]:
    """Every question id, then every entry id, in file order."""
    ids = [q["id"] for q in content.get("questions", []) if isinstance(q, dict) and "id" in q]
    ids += [e["id"] for e in content.get("entries", []) if isinstance(e, dict) and "id" in e]
    return ids


def probe_of(content: dict[str, Any]) -> tuple[str, str]:
    """A demo entry in its own class language: always prepared, never calls Bedrock."""
    for entry in content.get("entries", []):
        lang = entry.get("class_language", "")
        if entry.get("id") and lang in entry.get("text", {}):
            return entry["id"], lang
    return FALLBACK_PROBE


def split_list(value: str) -> list[str]:
    return [part.strip() for part in value.split(",") if part.strip()]


# --------------------------------------------------------------------------- CLI


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="python infra/smoke.py",
        description="Smoke-test the deployed Edurism API and web app, and warm the cache.",
    )
    p.add_argument("--api-url", help="API base URL (default: api_url in --outputs)")
    p.add_argument("--web-url", help="Web app URL (default: web_url in --outputs)")
    p.add_argument("--origin", help="Origin for the CORS check (default: origin of the web URL)")
    p.add_argument("--outputs", type=Path, default=DEFAULT_OUTPUTS, help="deploy outputs JSON")
    p.add_argument("--content", type=Path, default=DEFAULT_CONTENT, help="content.json")
    p.add_argument("--expect-sha", default="", help="fail unless /health reports this git sha")
    p.add_argument("--warm", default="", help="comma-separated languages to warm, e.g. uk,ar")
    which = p.add_mutually_exclusive_group()
    which.add_argument("--ids", default="", help="comma-separated ids to warm (default: --all)")
    which.add_argument(
        "--all", action="store_true", help="warm every question + entry id (the default)"
    )
    p.add_argument(
        "--concurrency",
        type=int,
        choices=range(1, MAX_CONCURRENCY + 1),
        default=MAX_CONCURRENCY,
        metavar=f"1..{MAX_CONCURRENCY}",
        help="requests in flight while warming",
    )
    p.add_argument(
        "--passes",
        type=int,
        default=1,
        help="warm-up passes; with 2+, the last pass must be all cached:true",
    )
    p.add_argument("--skip-checks", action="store_true", help="only warm, no smoke checks")
    p.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT, help="seconds per request")
    return p.parse_args(argv)


def main(argv: Sequence[str] | None = None, *, sleep: Callable[[float], None] = time.sleep) -> int:
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if reconfigure is not None:  # Windows consoles can't print every script
        reconfigure(errors="backslashreplace")
    args = parse_args(argv)
    outputs = load_outputs(args.outputs)
    api = (args.api_url or str(outputs.get("api_url") or "")).rstrip("/")
    web = (args.web_url or str(outputs.get("web_url") or "")).rstrip("/")
    origin = (args.origin or origin_of(web)).rstrip("/")
    if not api:
        print(f"error: no API URL (pass --api-url, or deploy first to write {args.outputs})")
        return EXIT_CONFIG
    if args.passes < 1:
        print("error: --passes must be at least 1")
        return EXIT_CONFIG

    content = load_content(args.content)
    print(f"API {api}")
    print(f"web {web or '-'}  origin {origin or '-'}")

    failed = False
    if not args.skip_checks:
        checks = run_checks(
            api,
            web=web,
            origin=origin,
            probe=probe_of(content),
            expect_sha=args.expect_sha,
            timeout=args.timeout,
            content_version=str(content["version"]) if content.get("version") else None,
        )
        for c in checks:
            print(f"[{c.label}] {c.name}: {c.detail}")
        failed = any(c.ok is False for c in checks)
        if checks[0].ok is False:
            print("smoke: FAILED (the API isn't healthy; skipping the rest)")
            return EXIT_FAIL

    langs = split_list(args.warm)
    if langs:
        ids = split_list(args.ids) or content_ids(content)
        if not ids:
            print(f"error: no ids to warm (pass --ids, or check {args.content})")
            return EXIT_CONFIG
        for n in range(1, args.passes + 1):
            print(f"\nwarm pass {n}/{args.passes}: {len(ids)} ids x {','.join(langs)}")
            rows = warm(
                api,
                ids,
                langs,
                concurrency=args.concurrency,
                timeout=args.timeout,
                sleep=sleep,
            )
            summary = summarize(rows)
            print(f"pass {n}: {summary.line}")
            if summary.errors:
                failed = True
            if n == args.passes and n > 1 and summary.cached < summary.ok:
                print(f"pass {n}: expected every ok row to be cached:true")
                failed = True

    print("smoke: FAILED" if failed else "smoke: OK")
    return EXIT_FAIL if failed else EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
