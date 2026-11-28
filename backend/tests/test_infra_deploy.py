"""Offline tests for the pure helpers in infra/deploy.py (no AWS, no network, no subprocesses)."""

from __future__ import annotations

import importlib.util
import io
import json
import sys
import zipfile
from pathlib import Path
from typing import Any

import pytest

DEPLOY_PY = Path(__file__).resolve().parents[2] / "infra" / "deploy.py"
_spec = importlib.util.spec_from_file_location("infra_deploy", DEPLOY_PY)
assert _spec and _spec.loader
deploy = importlib.util.module_from_spec(_spec)
sys.modules["infra_deploy"] = deploy  # dataclasses resolve annotations through sys.modules
_spec.loader.exec_module(deploy)

ACCOUNT = "123456789012"
MODEL = "eu.anthropic.claude-haiku-5-5"
BASE = {"BEDROCK_MODEL_ID": MODEL}


# --- settings -------------------------------------------------------------------------------------


def test_parse_env_file_handles_comments_crlf_and_quotes() -> None:
    text = "# comment\r\nAWS_PROFILE=edurism\r\n\r\nALLOWED_ORIGINS = 'http://a.example'\nX=a=b\n"
    assert deploy.parse_env_file(text) == {
        "AWS_PROFILE": "edurism",
        "ALLOWED_ORIGINS": "http://a.example",
        "X": "a=b",
    }


@pytest.mark.parametrize("text", ["no equals sign", "lower=case"])
def test_parse_env_file_rejects_bad_lines(text: str) -> None:
    with pytest.raises(deploy.DeployError):
        deploy.parse_env_file(text)


def test_environment_wins_over_file() -> None:
    merged = deploy.merge_settings(
        {"AWS_REGION": "eu-west-1", "S3_BUCKET": "x"},
        {"AWS_REGION": "eu-central-1", "NODE_DIR": "/n", "UNRELATED": "y"},
    )
    assert merged == {"AWS_REGION": "eu-central-1", "S3_BUCKET": "x", "NODE_DIR": "/n"}


def test_load_config_reads_file_and_env(tmp_path: Path) -> None:
    env_file = tmp_path / "deploy.env"
    env_file.write_text(
        f"AWS_PROFILE=edurism\nAWS_REGION=eu-west-1\nBEDROCK_MODEL_ID={MODEL}\n"
        "ALLOWED_ORIGINS=http://localhost:5173/\nRESERVED_CONCURRENCY=5\n",
        encoding="utf-8",
    )
    cfg = deploy.load_config(env_file, environ={"RESERVED_CONCURRENCY": "3"})
    assert cfg.region == "eu-west-1"
    assert cfg.reserved_concurrency == 3
    assert cfg.allowed_origins == ("http://localhost:5173",)
    assert cfg.function_name == "team14-edurism-api"
    assert cfg.table_name == "team14-edurism-translations"
    assert cfg.role_name == "team14-edurism-api-role"
    assert cfg.bucket_name == "team14-edurism-web"
    assert cfg.log_group == "/aws/lambda/team14-edurism-api"


def test_config_defaults() -> None:
    cfg = deploy.Config.from_values(BASE)
    assert (cfg.profile, cfg.region, cfg.prefix) == ("edurism", "eu-west-1", "team14-edurism")
    assert cfg.reserved_concurrency == 10
    assert cfg.allowed_origins == ("http://localhost:5173",)


@pytest.mark.parametrize(
    "values",
    [
        {},
        {"BEDROCK_MODEL_ID": "anthropic.claude-haiku-5-5"},
        {**BASE, "RESERVED_CONCURRENCY": "lots"},
        {**BASE, "RESERVED_CONCURRENCY": "51"},
        {**BASE, "NAME_PREFIX": "Team14 Edurism"},
        {**BASE, "ALLOWED_ORIGINS": "http://a.example/path"},
    ],
)
def test_config_rejects_bad_values(values: dict[str, str]) -> None:
    with pytest.raises(deploy.DeployError):
        deploy.Config.from_values(values)


# --- origins and CORS -----------------------------------------------------------------------------


def test_merge_origins_dedupes_keeps_order_and_strips_slashes() -> None:
    merged = deploy.merge_origins(
        deploy.split_origins("http://localhost:5173, https://d1.cloudfront.net/"),
        ["https://d1.cloudfront.net", "", "https://d2.cloudfront.net"],
    )
    assert merged == [
        "http://localhost:5173",
        "https://d1.cloudfront.net",
        "https://d2.cloudfront.net",
    ]


@pytest.mark.parametrize("bad", ["d1.cloudfront.net", "https://x.net/app", "ftp://x.net"])
def test_merge_origins_rejects_non_origins(bad: str) -> None:
    with pytest.raises(deploy.DeployError):
        deploy.merge_origins([bad])


def test_cors_configuration_matches_template() -> None:
    cors = deploy.cors_configuration(["https://b.example", "http://a.example", "https://b.example"])
    assert cors == {
        "AllowOrigins": ["http://a.example", "https://b.example"],
        "AllowMethods": ["GET", "OPTIONS", "POST"],
        "AllowHeaders": ["content-type"],
        "MaxAge": 600,
    }


def test_normalize_cors_ignores_order_and_case() -> None:
    live = {
        "AllowOrigins": ["https://b.example", "http://a.example"],
        "AllowMethods": ["post", "GET", "OPTIONS"],
        "AllowHeaders": ["Content-Type"],
        "MaxAge": 600,
    }
    wanted = deploy.cors_configuration(["http://a.example", "https://b.example"])
    assert deploy.normalize_cors(live) == deploy.normalize_cors(wanted)
    assert deploy.normalize_cors(None) != deploy.normalize_cors(wanted)


def test_lambda_environment() -> None:
    cfg = deploy.Config.from_values(BASE)
    env = deploy.lambda_environment(cfg, ["http://localhost:5173", "https://d.net"], "abc123")
    assert env == {
        "BEDROCK_MODEL_ID": MODEL,
        "TRANSLATIONS_TABLE": "team14-edurism-translations",
        "ALLOWED_ORIGINS": "http://localhost:5173,https://d.net",
        "CONTENT_PATH": "app/_content/content.json",
        "GIT_SHA": "abc123",
    }


# --- IAM ------------------------------------------------------------------------------------------


def test_trust_policy_is_lambda_only_and_account_scoped() -> None:
    (stmt,) = deploy.lambda_trust_policy(ACCOUNT)["Statement"]
    assert stmt["Principal"] == {"Service": "lambda.amazonaws.com"}
    assert stmt["Action"] == "sts:AssumeRole"
    assert stmt["Condition"] == {"StringEquals": {"aws:SourceAccount": ACCOUNT}}


def test_role_policy_is_least_privilege() -> None:
    policy = deploy.lambda_role_policy(
        region="eu-west-1",
        account_id=ACCOUNT,
        table_name="team14-edurism-translations",
        log_group="/aws/lambda/team14-edurism-api",
        model_id=MODEL,
    )
    by_sid = {s["Sid"]: s for s in policy["Statement"]}
    assert set(by_sid) == {
        "WriteOwnLogs",
        "TranslationCache",
        "InvokeViaEuInferenceProfile",
        "FoundationModelOnlyThroughProfile",
    }
    assert by_sid["WriteOwnLogs"]["Resource"] == (
        f"arn:aws:logs:eu-west-1:{ACCOUNT}:log-group:/aws/lambda/team14-edurism-api:*"
    )
    assert by_sid["TranslationCache"]["Action"] == ["dynamodb:GetItem", "dynamodb:PutItem"]
    assert by_sid["TranslationCache"]["Resource"] == (
        f"arn:aws:dynamodb:eu-west-1:{ACCOUNT}:table/team14-edurism-translations"
    )
    profile_arn = f"arn:aws:bedrock:eu-west-1:{ACCOUNT}:inference-profile/{MODEL}"
    assert by_sid["InvokeViaEuInferenceProfile"]["Resource"] == profile_arn
    fm = by_sid["FoundationModelOnlyThroughProfile"]
    assert fm["Resource"] == "arn:aws:bedrock:eu-*::foundation-model/anthropic.claude-haiku-5-5*"
    assert fm["Condition"] == {"StringEquals": {"bedrock:InferenceProfileArn": profile_arn}}
    # No wildcard actions anywhere.
    assert all("*" not in json.dumps(s["Action"]) for s in policy["Statement"])
    assert all(s["Effect"] == "Allow" for s in policy["Statement"])


def test_foundation_model_id() -> None:
    assert deploy.foundation_model_id(MODEL) == "anthropic.claude-haiku-5-5"
    with pytest.raises(deploy.DeployError):
        deploy.foundation_model_id("anthropic.claude-haiku-5-5")


def test_bucket_policy_only_allows_the_distribution() -> None:
    arn = f"arn:aws:cloudfront::{ACCOUNT}:distribution/E123"
    (stmt,) = deploy.bucket_policy("team14-edurism-web", arn)["Statement"]
    assert stmt["Principal"] == {"Service": "cloudfront.amazonaws.com"}
    assert stmt["Action"] == "s3:GetObject"
    assert stmt["Resource"] == "arn:aws:s3:::team14-edurism-web/*"
    assert stmt["Condition"] == {"StringEquals": {"AWS:SourceArn": arn}}


# --- web ------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("index.html", "text/html; charset=utf-8"),
        ("assets/index-abc.js", "text/javascript; charset=utf-8"),
        ("assets/index-abc.CSS", "text/css; charset=utf-8"),
        ("content/content.json", "application/json; charset=utf-8"),
        ("assets/noto-sans-latin.woff2", "font/woff2"),
        ("favicon.svg", "image/svg+xml"),
        ("favicon.ico", "image/x-icon"),
        ("data.unknownext", "application/octet-stream"),
    ],
)
def test_content_type_for(path: str, expected: str) -> None:
    assert deploy.content_type_for(path) == expected


def test_cache_control_for() -> None:
    assert deploy.cache_control_for("assets/index-abc.js") == "public, max-age=31536000, immutable"
    assert deploy.cache_control_for("index.html") == "no-cache"
    assert deploy.cache_control_for("content/content.json") == "no-cache"
    assert deploy.cache_control_for("favicon.svg") == "no-cache"


def test_plan_uploads() -> None:
    local = {"index.html": b"new", "assets/a.js": b"same", "favicon.svg": b"x"}
    remote = {
        "index.html": deploy.s3_etag(b"old"),
        "assets/a.js": deploy.s3_etag(b"same"),
        "assets/stale.js": deploy.s3_etag(b"gone"),
    }
    upload, unchanged, delete = deploy.plan_uploads(local, remote)
    assert upload == ["favicon.svg", "index.html"]
    assert unchanged == ["assets/a.js"]
    assert delete == ["assets/stale.js"]


def test_invalidation_paths() -> None:
    assert deploy.invalidation_paths(["index.html"], first_deploy=True) == ["/*"]
    assert deploy.invalidation_paths(["assets/a.js", "favicon.svg"], first_deploy=False) == [
        "/",
        "/favicon.svg",
        "/index.html",
    ]


def test_distribution_config() -> None:
    cfg = deploy.distribution_config(
        comment="team14-edurism-web",
        bucket="team14-edurism-web",
        region="eu-west-1",
        oac_id="OAC1",
        cache_policy_id="CP1",
        response_headers_policy_id="RH1",
        caller_reference="team14-edurism-web",
    )
    assert cfg["DefaultRootObject"] == "index.html"
    assert cfg["PriceClass"] == "PriceClass_100"
    assert cfg["HttpVersion"] == "http2and3"
    (origin,) = cfg["Origins"]["Items"]
    assert origin["DomainName"] == "team14-edurism-web.s3.eu-west-1.amazonaws.com"
    assert origin["OriginAccessControlId"] == "OAC1"
    behavior = cfg["DefaultCacheBehavior"]
    assert behavior["ViewerProtocolPolicy"] == "redirect-to-https"
    assert behavior["CachePolicyId"] == "CP1"
    assert behavior["ResponseHeadersPolicyId"] == "RH1"
    assert behavior["TargetOriginId"] == origin["Id"]
    errors = cfg["CustomErrorResponses"]["Items"]
    assert {(e["ErrorCode"], e["ResponsePagePath"], e["ResponseCode"]) for e in errors} == {
        (403, "/index.html", "200"),
        (404, "/index.html", "200"),
    }


def test_deep_merge_ignores_fields_aws_adds() -> None:
    existing = {
        "Comment": "c",
        "Logging": {"Enabled": False},
        "Origins": {"Quantity": 1, "Items": [{"Id": "o", "ConnectionAttempts": 3}]},
    }
    same = {"Comment": "c", "Origins": {"Quantity": 1, "Items": [{"Id": "o"}]}}
    assert deploy.deep_merge(existing, same) == existing
    changed = {"Comment": "d", "Origins": {"Quantity": 1, "Items": [{"Id": "p"}]}}
    merged = deploy.deep_merge(existing, changed)
    assert merged["Comment"] == "d"
    assert merged["Origins"]["Items"] == [{"Id": "p", "ConnectionAttempts": 3}]
    assert merged["Logging"] == {"Enabled": False}


@pytest.mark.parametrize(
    ("version", "ok"),
    [
        ("v22.23.5", True),
        ("v22.12.0", True),
        ("v22.11.0", False),
        ("v20.19.0", True),
        ("v20.12.2", False),
        ("v24.1.0", True),
        ("v18.20.0", False),
        ("garbage", False),
    ],
)
def test_node_version_ok(version: str, ok: bool) -> None:
    assert deploy.node_version_ok(version) is ok


def test_rolldown_binding_package() -> None:
    assert deploy.rolldown_binding_package("win32", "AMD64") == "@rolldown/binding-win32-x64-msvc"
    assert deploy.rolldown_binding_package("darwin", "arm64") == "@rolldown/binding-darwin-arm64"
    assert deploy.rolldown_binding_package("linux", "x86_64") == "@rolldown/binding-linux-x64-gnu"
    assert deploy.rolldown_binding_package("sunos5", "x86_64") is None


# --- packaging ------------------------------------------------------------------------------------


def test_deterministic_zip_is_reproducible(tmp_path: Path) -> None:
    src = tmp_path / "api"
    (src / "app" / "_content").mkdir(parents=True)
    (src / "app" / "main.py").write_text("print('hi')\n", encoding="utf-8")
    (src / "app" / "_content" / "content.json").write_text("{}", encoding="utf-8")
    first = deploy.deterministic_zip(src)
    # Touch the files: timestamps must not leak into the archive.
    for path in src.rglob("*.py"):
        path.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    second = deploy.deterministic_zip(src)
    assert first == second
    assert deploy.code_sha256(first) == deploy.code_sha256(second)
    names = zipfile.ZipFile(io.BytesIO(first)).namelist()
    assert names == ["app/_content/content.json", "app/main.py"]


def test_s3_etag_and_code_sha256_formats() -> None:
    assert deploy.s3_etag(b"") == '"d41d8cd98f00b204e9800998ecf8427e"'
    assert deploy.code_sha256(b"") == "47DEQpj8HBSa+/TImW+5JCeuQeRkm5NMpJWZG3hSuFU="


def test_canonical_ignores_order_of_scalar_lists_only() -> None:
    live = {"AllowedMethods": {"Items": ["HEAD", "GET"]}, "Origins": [{"Id": "b"}, {"Id": "a"}]}
    wanted = {"AllowedMethods": {"Items": ["GET", "HEAD"]}, "Origins": [{"Id": "b"}, {"Id": "a"}]}
    assert deploy.canonical(live) == deploy.canonical(wanted)
    swapped = {**wanted, "Origins": [{"Id": "a"}, {"Id": "b"}]}
    assert deploy.canonical(live) != deploy.canonical(swapped)


def test_normalize_record_drops_bin_launchers() -> None:
    record = (
        "../../bin/fastapi.exe,sha256=abc,108358\n"
        "fastapi/__init__.py,sha256=def,100\n"
        "fastapi-0.165.0.dist-info/RECORD,,\n"
    )
    assert deploy.normalize_record(record) == (
        "fastapi/__init__.py,sha256=def,100\nfastapi-0.165.0.dist-info/RECORD,,\n"
    )


def test_deterministic_zip_ignores_bin_hashes_in_record(tmp_path: Path) -> None:
    def build(launcher_hash: str) -> bytes:
        src = tmp_path / launcher_hash
        info = src / "pkg-1.0.dist-info"
        info.mkdir(parents=True)
        (info / "RECORD").write_text(
            f"../../bin/pkg.exe,sha256={launcher_hash},10\npkg/__init__.py,sha256=x,1\n",
            encoding="utf-8",
        )
        return deploy.deterministic_zip(src)

    assert build("one") == build("two")


def test_smoke_probe_comes_from_the_content(tmp_path: Path) -> None:
    path = tmp_path / "content.json"
    path.write_text(
        json.dumps(
            {
                "questions": [{"id": "ccss_x_1", "text": {"en": "q"}}],
                "entries": [{"id": "entry_x", "class_language": "de", "text": {"de": "t"}}],
            }
        ),
        encoding="utf-8",
    )
    assert deploy.smoke_probe(path) == ("entry_x", "de")
    path.write_text(json.dumps({"questions": [{"id": "ccss_x_1", "text": {"en": "q"}}]}), "utf-8")
    assert deploy.smoke_probe(path) == ("ccss_x_1", "en")
    assert deploy.smoke_probe(tmp_path / "missing.json") == deploy.FALLBACK_PROBE


def test_smoke_probe_of_the_real_content_is_prepared() -> None:
    item_id, lang = deploy.smoke_probe()
    content = json.loads((deploy.ROOT_DIR / "content" / "content.json").read_text("utf-8"))
    items = {i["id"]: i for i in content["questions"] + content["entries"]}
    assert lang in items[item_id]["text"]


# --- AWS calls with fake clients ------------------------------------------------------------------


class FakeApigw:
    """Just enough of apigatewayv2 for ensure_api: one API, its integrations, routes and stage."""

    def __init__(self, stage: dict[str, Any] | None = None) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.api: dict[str, Any] | None = None
        self.routes: list[dict[str, Any]] = []
        self.stages: list[dict[str, Any]] = [stage] if stage else []

    def __getattr__(self, name: str) -> Any:
        if name.startswith("_"):
            raise AttributeError(name)

        def call(**kw: Any) -> Any:
            self.calls.append((name, kw))
            return getattr(self, "_" + name)(**kw)

        return call

    def _get_apis(self, **kw: Any) -> dict[str, Any]:
        return {"Items": [self.api] if self.api else []}

    def _create_api(self, **kw: Any) -> dict[str, Any]:
        self.api = {
            "ApiId": "api1",
            "Name": kw["Name"],
            "ApiEndpoint": "https://api1.example",
            "CorsConfiguration": kw["CorsConfiguration"],
        }
        return self.api

    def _update_api(self, **kw: Any) -> dict[str, Any]:
        assert self.api is not None
        self.api["CorsConfiguration"] = kw["CorsConfiguration"]
        return self.api

    def _get_api(self, **kw: Any) -> dict[str, Any]:
        return self.api or {}

    def _get_integrations(self, **kw: Any) -> dict[str, Any]:
        return {"Items": []}

    def _create_integration(self, **kw: Any) -> dict[str, Any]:
        return {"IntegrationId": "int1"}

    def _get_routes(self, **kw: Any) -> dict[str, Any]:
        return {"Items": list(self.routes)}

    def _create_route(self, **kw: Any) -> dict[str, Any]:
        self.routes.append({"RouteId": f"r{len(self.routes)}", **kw})
        return {}

    def _get_stages(self, **kw: Any) -> dict[str, Any]:
        return {"Items": list(self.stages)}

    def _create_stage(self, **kw: Any) -> dict[str, Any]:
        self.stages = [kw]
        return kw

    def _update_stage(self, **kw: Any) -> dict[str, Any]:
        self.stages = [kw]
        return kw


class FakeAws:
    def __init__(self, **clients: Any) -> None:
        self.cfg = deploy.Config.from_values(BASE)
        self.account_id = ACCOUNT
        self._clients = clients

    def client(self, name: str) -> Any:
        return self._clients[name]


def test_translate_route_gets_its_own_lower_throttle(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(deploy, "ensure_invoke_permission", lambda aws, api_id: None)
    apigw = FakeApigw()
    aws = FakeAws(apigatewayv2=apigw)
    deploy.ensure_api(aws, "arn:aws:lambda:eu-west-1:1:function:f", ["http://localhost:5173"])
    assert {r["RouteKey"] for r in apigw.routes} == {"$default", "POST /translate"}
    assert all(r["Target"] == "integrations/int1" for r in apigw.routes)
    (stage,) = apigw.stages
    assert stage["DefaultRouteSettings"] == {
        "ThrottlingRateLimit": 50.0,
        "ThrottlingBurstLimit": 100,
    }
    assert stage["RouteSettings"] == {
        "POST /translate": {"ThrottlingRateLimit": 5.0, "ThrottlingBurstLimit": 10}
    }
    # a rerun changes nothing
    apigw.calls.clear()
    deploy.ensure_api(aws, "arn:aws:lambda:eu-west-1:1:function:f", ["http://localhost:5173"])
    changed = {name for name, _ in apigw.calls} & {"create_route", "update_stage", "create_stage"}
    assert changed == set()


def test_stage_with_old_throttling_is_updated(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(deploy, "ensure_invoke_permission", lambda aws, api_id: None)
    old = {
        "StageName": "$default",
        "AutoDeploy": True,
        "DefaultRouteSettings": {"ThrottlingRateLimit": 50.0, "ThrottlingBurstLimit": 100},
    }
    apigw = FakeApigw(stage=old)
    deploy.ensure_api(FakeAws(apigatewayv2=apigw), "arn:f", ["http://localhost:5173"])
    assert [name for name, _ in apigw.calls].count("update_stage") == 1
    assert apigw.stages[0]["RouteSettings"]["POST /translate"]["ThrottlingRateLimit"] == 5.0


class FakeDynamoAdmin:
    def __init__(self, ttl: dict[str, Any] | None = None) -> None:
        self.ttl = ttl or {"TimeToLiveStatus": "DISABLED"}
        self.updates: list[dict[str, Any]] = []

    def describe_time_to_live(self, **kw: Any) -> dict[str, Any]:
        return {"TimeToLiveDescription": self.ttl}

    def update_time_to_live(self, **kw: Any) -> dict[str, Any]:
        self.updates.append(kw)
        self.ttl = {"TimeToLiveStatus": "ENABLING", "AttributeName": "expires_at"}
        return {}


def test_ttl_is_enabled_once_on_expires_at() -> None:
    ddb = FakeDynamoAdmin()
    deploy.ensure_ttl(ddb, "t")
    deploy.ensure_ttl(ddb, "t")
    assert ddb.updates == [
        {
            "TableName": "t",
            "TimeToLiveSpecification": {"Enabled": True, "AttributeName": "expires_at"},
        }
    ]
    # the live translator's rejection markers use the same attribute
    from app import live_translator

    assert "expires_at" in live_translator.__doc__


class FakeLambda:
    def __init__(self, variables: dict[str, str]) -> None:
        self.variables = dict(variables)
        self.updates = 0

    def get_function_configuration(self, **kw: Any) -> dict[str, Any]:
        return {"Environment": {"Variables": dict(self.variables)}}

    def update_function_configuration(self, **kw: Any) -> dict[str, Any]:
        self.variables = kw["Environment"]["Variables"]
        self.updates += 1
        return {}

    def get_waiter(self, name: str) -> Any:
        class W:
            def wait(self, **kw: Any) -> None:
                pass

        return W()


def test_translate_off_and_on_only_touch_translate_enabled() -> None:
    lam = FakeLambda({"GIT_SHA": "abc", "ALLOWED_ORIGINS": "x"})
    aws = FakeAws(**{"lambda": lam})
    deploy.set_translate_enabled(aws, False)
    assert lam.variables == {"GIT_SHA": "abc", "ALLOWED_ORIGINS": "x", "TRANSLATE_ENABLED": "false"}
    deploy.set_translate_enabled(aws, False)  # idempotent
    deploy.set_translate_enabled(aws, True)
    assert lam.variables == {"GIT_SHA": "abc", "ALLOWED_ORIGINS": "x"}
    assert lam.updates == 2


def test_role_policy_still_needs_only_get_and_put_item() -> None:
    policy = deploy.lambda_role_policy(
        region="eu-west-1", account_id=ACCOUNT, table_name="t", log_group="g", model_id=MODEL
    )
    actions = [s["Action"] for s in policy["Statement"] if s["Sid"] == "TranslationCache"]
    assert actions == [["dynamodb:GetItem", "dynamodb:PutItem"]]
