#!/usr/bin/env python3
"""Deploy Edurism to AWS without CloudFormation (boto3 only). Idempotent: a rerun updates in place.

Usage (from the repo root, with a Python that has boto3, e.g. backend/.venv):
    python infra/deploy.py api      # Lambda, HTTP API, DynamoDB, IAM role, log group; then smoke
    python infra/deploy.py web      # frontend build + S3 + CloudFront, CORS wiring, then smoke
    python infra/deploy.py all      # api, then web
    python infra/deploy.py outputs  # print infra/.build/outputs.json (looked up again from AWS)
    python infra/deploy.py kill     # KILL SWITCH: reserved concurrency 0, the API stops answering
                                    # (the frontend keeps working); `deploy.py api` undoes it
    python infra/deploy.py translate-off  # TRANSLATE_ENABLED=false: no Bedrock calls; prepared
                                          # languages and /health keep working
    python infra/deploy.py translate-on   # back on (so does `deploy.py api`)

Options:  --no-wait   don't wait for CloudFront to finish deploying (web/all)
          --skip-smoke  skip the HTTP smoke checks
          --allow-dirty deploy uncommitted changes (GIT_SHA becomes <sha>-dirty)

Settings: infra/deploy.env (KEY=VALUE, gitignored; see infra/deploy.env.example). Environment
variables win over the file. Credentials come from the AWS profile, never from this repo.

It replicates infra/template.yaml resource by resource (same IAM scoping), for accounts where
CloudFormation is not allowed. Every resource is found by name before it is created, so a rerun
never creates duplicates. Resource names: <NAME_PREFIX>-api, -translations, -api-role, -web.
docs/DEPLOY.md has the walkthrough, the smoke checks, the kill switch and the cleanup commands.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import mimetypes
import os
import platform
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zipfile
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

INFRA_DIR = Path(__file__).resolve().parent
ROOT_DIR = INFRA_DIR.parent
BUILD_DIR = INFRA_DIR / ".build"
STAGE_DIR = BUILD_DIR / "api"
OUTPUTS_FILE = BUILD_DIR / "outputs.json"
FRONTEND_DIR = ROOT_DIR / "frontend"
DIST_DIR = FRONTEND_DIR / "dist"

# Lambda direct-upload limits (zipped request, unzipped code).
MAX_ZIP_BYTES = 50 * 1024 * 1024
MAX_UNZIPPED_BYTES = 250 * 1024 * 1024

LOG_RETENTION_DAYS = 7
ROLE_POLICY_NAME = "edurism-api-least-privilege"
APIGW_PERMISSION_SID = "edurism-apigw-invoke"
CONTENT_PATH = "app/_content/content.json"
CORS_METHODS = ["GET", "OPTIONS", "POST"]
CORS_HEADERS = ["content-type"]
CORS_MAX_AGE = 600
THROTTLE_RATE = 50.0  # stage default (every route)
THROTTLE_BURST = 100
# POST /translate is the only route that can call Bedrock: its own, lower limit.
TRANSLATE_ROUTE_KEY = "POST /translate"
TRANSLATE_THROTTLE_RATE = 5.0
TRANSLATE_THROTTLE_BURST = 10
# DynamoDB TTL attribute of the translation cache's rejection markers (app/live_translator.py).
TTL_ATTRIBUTE = "expires_at"
ASSET_CACHE_CONTROL = "public, max-age=31536000, immutable"
NO_CACHE = "no-cache"
CACHE_POLICY_NAME = "CachingOptimized"  # listed as "Managed-CachingOptimized"
RESPONSE_HEADERS_POLICY_NAME = "Managed-SecurityHeadersPolicy"

ORIGIN_RE = re.compile(r"^https?://[^/\s,]+$")
MODEL_ID_RE = re.compile(r"^eu\.[a-z0-9-]+\.[A-Za-z0-9.:-]+$")
KEY_RE = re.compile(r"^[A-Z_][A-Z0-9_]*$")

CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".map": "application/json; charset=utf-8",
    ".webmanifest": "application/manifest+json; charset=utf-8",
    ".txt": "text/plain; charset=utf-8",
    ".xml": "application/xml; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".avif": "image/avif",
    ".ico": "image/x-icon",
    ".woff": "font/woff",
    ".woff2": "font/woff2",
    ".ttf": "font/ttf",
    ".otf": "font/otf",
    ".pdf": "application/pdf",
    ".wasm": "application/wasm",
}


class DeployError(RuntimeError):
    """A problem the user has to fix; printed without a traceback."""


def log(msg: str) -> None:
    print(f"deploy.py: {msg}", flush=True)


# ------------------------------------------------------------------------------------------------
# Pure helpers (unit-tested in backend/tests/test_infra_deploy.py, no AWS)
# ------------------------------------------------------------------------------------------------


def parse_env_file(text: str) -> dict[str, str]:
    """KEY=VALUE lines; '#' comments and blank lines skipped; CRLF ok; outer quotes removed."""
    values: dict[str, str] = {}
    for lineno, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            raise DeployError(f"deploy.env line {lineno}: expected KEY=VALUE")
        key, value = line.split("=", 1)
        key = key.strip()
        if not KEY_RE.match(key):
            raise DeployError(f"deploy.env line {lineno}: bad key {key!r}")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        values[key] = value
    return values


def merge_settings(file_values: Mapping[str, str], environ: Mapping[str, str]) -> dict[str, str]:
    """Environment variables win over deploy.env (same rule as infra/deploy.sh)."""
    merged = dict(file_values)
    for key in file_values.keys() | set(Config.KEYS):
        if key in environ:
            merged[key] = environ[key]
    return merged


def split_origins(value: str) -> list[str]:
    return [o.strip().rstrip("/") for o in value.split(",") if o.strip()]


def merge_origins(*groups: Iterable[str]) -> list[str]:
    """Union of origins, first occurrence wins the position; validates each one."""
    seen: list[str] = []
    for group in groups:
        for origin in group:
            origin = origin.strip().rstrip("/")
            if not origin:
                continue
            if not ORIGIN_RE.match(origin):
                raise DeployError(f"bad origin {origin!r}: use scheme://host[:port], no path")
            if origin not in seen:
                seen.append(origin)
    return seen


@dataclass(frozen=True)
class Config:
    profile: str
    region: str
    prefix: str
    model_id: str
    allowed_origins: tuple[str, ...]
    reserved_concurrency: int
    node_dir: str

    KEYS = (
        "AWS_PROFILE",
        "AWS_REGION",
        "NAME_PREFIX",
        "BEDROCK_MODEL_ID",
        "ALLOWED_ORIGINS",
        "RESERVED_CONCURRENCY",
        "NODE_DIR",
    )

    @classmethod
    def from_values(cls, values: Mapping[str, str]) -> Config:
        model_id = values.get("BEDROCK_MODEL_ID", "").strip()
        if not MODEL_ID_RE.match(model_id):
            raise DeployError(
                "BEDROCK_MODEL_ID must be the EU inference profile ID (starts with 'eu.'), "
                f"got {model_id!r}"
            )
        prefix = values.get("NAME_PREFIX", "").strip() or "team14-edurism"
        if not re.match(r"^[a-z0-9][a-z0-9-]{2,40}$", prefix):
            raise DeployError(f"NAME_PREFIX {prefix!r}: lowercase letters, digits and '-' only")
        raw_rc = values.get("RESERVED_CONCURRENCY", "").strip() or "10"
        try:
            reserved = int(raw_rc)
        except ValueError as exc:
            raise DeployError(f"RESERVED_CONCURRENCY must be an integer, got {raw_rc!r}") from exc
        if not 0 <= reserved <= 50:
            raise DeployError("RESERVED_CONCURRENCY must be between 0 and 50")
        origins = merge_origins(
            split_origins(values.get("ALLOWED_ORIGINS", "") or "http://localhost:5173")
        )
        return cls(
            profile=values.get("AWS_PROFILE", "").strip() or "edurism",
            region=values.get("AWS_REGION", "").strip() or "eu-west-1",
            prefix=prefix,
            model_id=model_id,
            allowed_origins=tuple(origins),
            reserved_concurrency=reserved,
            node_dir=values.get("NODE_DIR", "").strip(),
        )

    # Resource names (all start with the prefix, e.g. team14-edurism-*).
    @property
    def function_name(self) -> str:
        return f"{self.prefix}-api"

    @property
    def api_name(self) -> str:
        return f"{self.prefix}-api"

    @property
    def table_name(self) -> str:
        return f"{self.prefix}-translations"

    @property
    def role_name(self) -> str:
        return f"{self.prefix}-api-role"

    @property
    def log_group(self) -> str:
        return f"/aws/lambda/{self.function_name}"

    @property
    def bucket_name(self) -> str:
        return f"{self.prefix}-web"

    @property
    def distribution_comment(self) -> str:
        return f"{self.prefix}-web"

    @property
    def oac_name(self) -> str:
        return f"{self.prefix}-web-oac"


def load_config(
    env_file: Path = INFRA_DIR / "deploy.env", environ: Mapping[str, str] | None = None
):
    file_values = parse_env_file(env_file.read_text(encoding="utf-8")) if env_file.is_file() else {}
    return Config.from_values(
        merge_settings(file_values, os.environ if environ is None else environ)
    )


def foundation_model_id(model_id: str) -> str:
    """eu.anthropic.claude-x -> anthropic.claude-x (template.yaml: !Split ["eu.", ...])."""
    if not model_id.startswith("eu."):
        raise DeployError(f"not an EU inference profile ID: {model_id!r}")
    return model_id[len("eu.") :]


def lambda_trust_policy(account_id: str) -> dict[str, Any]:
    return {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Effect": "Allow",
                "Principal": {"Service": "lambda.amazonaws.com"},
                "Action": "sts:AssumeRole",
                "Condition": {"StringEquals": {"aws:SourceAccount": account_id}},
            }
        ],
    }


def lambda_role_policy(
    *, region: str, account_id: str, table_name: str, log_group: str, model_id: str
) -> dict[str, Any]:
    """Least privilege, as in infra/template.yaml (logs, cache table, Bedrock via EU profile)."""
    profile_arn = f"arn:aws:bedrock:{region}:{account_id}:inference-profile/{model_id}"
    log_group_arn = f"arn:aws:logs:{region}:{account_id}:log-group:{log_group}"
    return {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Sid": "WriteOwnLogs",
                "Effect": "Allow",
                "Action": ["logs:CreateLogStream", "logs:PutLogEvents"],
                "Resource": f"{log_group_arn}:*",
            },
            {
                "Sid": "TranslationCache",
                "Effect": "Allow",
                "Action": ["dynamodb:GetItem", "dynamodb:PutItem"],
                "Resource": f"arn:aws:dynamodb:{region}:{account_id}:table/{table_name}",
            },
            {
                # Converse is authorised by bedrock:InvokeModel; streaming is not used.
                "Sid": "InvokeViaEuInferenceProfile",
                "Effect": "Allow",
                "Action": "bedrock:InvokeModel",
                "Resource": profile_arn,
            },
            {
                # The eu. profile routes to the same model in several EU regions.
                "Sid": "FoundationModelOnlyThroughProfile",
                "Effect": "Allow",
                "Action": "bedrock:InvokeModel",
                "Resource": f"arn:aws:bedrock:eu-*::foundation-model/"
                f"{foundation_model_id(model_id)}*",
                "Condition": {"StringEquals": {"bedrock:InferenceProfileArn": profile_arn}},
            },
        ],
    }


def lambda_environment(cfg: Config, origins: Iterable[str], git_sha: str) -> dict[str, str]:
    return {
        "BEDROCK_MODEL_ID": cfg.model_id,
        "TRANSLATIONS_TABLE": cfg.table_name,
        "ALLOWED_ORIGINS": ",".join(origins),
        "CONTENT_PATH": CONTENT_PATH,
        "GIT_SHA": git_sha,
    }


def cors_configuration(origins: Iterable[str]) -> dict[str, Any]:
    return {
        "AllowOrigins": sorted(set(origins)),
        "AllowMethods": list(CORS_METHODS),
        "AllowHeaders": list(CORS_HEADERS),
        "MaxAge": CORS_MAX_AGE,
    }


def normalize_cors(cors: Mapping[str, Any] | None) -> dict[str, Any]:
    cors = cors or {}
    return {
        "AllowOrigins": sorted(cors.get("AllowOrigins") or []),
        "AllowMethods": sorted(m.upper() for m in cors.get("AllowMethods") or []),
        "AllowHeaders": sorted(h.lower() for h in cors.get("AllowHeaders") or []),
        "MaxAge": cors.get("MaxAge"),
    }


def content_type_for(path: str) -> str:
    ext = os.path.splitext(path)[1].lower()
    if ext in CONTENT_TYPES:
        return CONTENT_TYPES[ext]
    guessed, _ = mimetypes.guess_type(path, strict=False)
    return guessed or "application/octet-stream"


def cache_control_for(key: str) -> str:
    """Vite's hashed bundles live in assets/ and never change; everything else must revalidate."""
    return ASSET_CACHE_CONTROL if key.startswith("assets/") else NO_CACHE


def bucket_policy(bucket: str, distribution_arn: str) -> dict[str, Any]:
    return {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Sid": "AllowCloudFrontOacRead",
                "Effect": "Allow",
                "Principal": {"Service": "cloudfront.amazonaws.com"},
                "Action": "s3:GetObject",
                "Resource": f"arn:aws:s3:::{bucket}/*",
                "Condition": {"StringEquals": {"AWS:SourceArn": distribution_arn}},
            }
        ],
    }


def distribution_config(
    *,
    comment: str,
    bucket: str,
    region: str,
    oac_id: str,
    cache_policy_id: str,
    response_headers_policy_id: str,
    caller_reference: str,
) -> dict[str, Any]:
    origin_id = f"s3-{bucket}"
    spa_fallback = [
        {
            "ErrorCode": code,
            "ResponsePagePath": "/index.html",
            "ResponseCode": "200",
            "ErrorCachingMinTTL": 0,
        }
        for code in (403, 404)
    ]
    return {
        "CallerReference": caller_reference,
        "Comment": comment,
        "Enabled": True,
        "DefaultRootObject": "index.html",
        "HttpVersion": "http2and3",
        "IsIPV6Enabled": True,
        "PriceClass": "PriceClass_100",
        "Origins": {
            "Quantity": 1,
            "Items": [
                {
                    "Id": origin_id,
                    "DomainName": f"{bucket}.s3.{region}.amazonaws.com",
                    "OriginPath": "",
                    "S3OriginConfig": {"OriginAccessIdentity": ""},
                    "OriginAccessControlId": oac_id,
                }
            ],
        },
        "DefaultCacheBehavior": {
            "TargetOriginId": origin_id,
            "ViewerProtocolPolicy": "redirect-to-https",
            "AllowedMethods": {
                "Quantity": 2,
                "Items": ["GET", "HEAD"],
                "CachedMethods": {"Quantity": 2, "Items": ["GET", "HEAD"]},
            },
            "Compress": True,
            "CachePolicyId": cache_policy_id,
            "ResponseHeadersPolicyId": response_headers_policy_id,
        },
        # BrowserRouter: unknown paths (S3 answers 403 without ListBucket) serve the app shell.
        "CustomErrorResponses": {"Quantity": len(spa_fallback), "Items": spa_fallback},
    }


def deep_merge(existing: Any, desired: Any) -> Any:
    """Overlay `desired` on `existing`: dicts key by key, same-length lists of dicts item by item.

    Used to decide whether a CloudFront distribution needs an update: AWS returns many default
    fields we never set, so comparing merge(existing, desired) with existing ignores them.
    """
    if isinstance(existing, dict) and isinstance(desired, dict):
        out = dict(existing)
        for key, value in desired.items():
            out[key] = deep_merge(existing.get(key), value) if key in existing else value
        return out
    if (
        isinstance(existing, list)
        and isinstance(desired, list)
        and len(existing) == len(desired)
        and all(isinstance(x, dict) for x in existing + desired)
    ):
        return [deep_merge(e, d) for e, d in zip(existing, desired, strict=True)]
    return desired


def canonical(value: Any) -> Any:
    """Order-insensitive form for comparing AWS configs: lists of scalars are sorted.

    CloudFront hands lists like AllowedMethods back in its own order (HEAD before GET).
    """
    if isinstance(value, dict):
        return {k: canonical(v) for k, v in value.items()}
    if isinstance(value, list):
        items = [canonical(v) for v in value]
        if all(isinstance(v, str | int | float | bool) for v in items):
            return sorted(items, key=repr)
        return items
    return value


def normalize_record(text: str) -> str:
    """Drop the `../../bin/...` lines from a wheel's RECORD.

    pip on Windows writes console-script .exe launchers (with build timestamps inside) to bin/,
    which build.sh deletes; their hashes would otherwise make every build's zip different.
    """
    lines = text.splitlines(keepends=True)
    return "".join(line for line in lines if not line.startswith("../../bin/"))


def deterministic_zip(src_dir: Path) -> bytes:
    """Zip a directory reproducibly (sorted entries, fixed timestamps and modes).

    Same staged files -> same bytes -> same Lambda CodeSha256, so an unchanged rerun skips the
    code upload.
    """
    buf = io.BytesIO()
    files = sorted(
        (p for p in src_dir.rglob("*") if p.is_file()),
        key=lambda p: p.relative_to(src_dir).as_posix(),
    )
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for path in files:
            info = zipfile.ZipInfo(path.relative_to(src_dir).as_posix(), (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (0o100644 & 0xFFFF) << 16
            info.create_system = 3  # unix, so the mode bits above are honoured
            data = path.read_bytes()
            if path.name == "RECORD" and path.parent.name.endswith(".dist-info"):
                data = normalize_record(data.decode("utf-8")).encode("utf-8")
            zf.writestr(info, data)
    return buf.getvalue()


def code_sha256(data: bytes) -> str:
    """The form Lambda reports as CodeSha256."""
    return base64.b64encode(hashlib.sha256(data).digest()).decode("ascii")


def s3_etag(data: bytes) -> str:
    return '"' + hashlib.md5(data).hexdigest() + '"'  # single-part PutObject ETag


def plan_uploads(
    local: Mapping[str, bytes], remote_etags: Mapping[str, str]
) -> tuple[list[str], list[str], list[str]]:
    """(to_upload, unchanged, to_delete) for a dist/ sync."""
    upload = sorted(k for k, data in local.items() if remote_etags.get(k) != s3_etag(data))
    unchanged = sorted(k for k in local if k not in upload)
    delete = sorted(k for k in remote_etags if k not in local)
    return upload, unchanged, delete


def invalidation_paths(changed_keys: Iterable[str], first_deploy: bool) -> list[str]:
    """Everything on first deploy; otherwise the app shell plus changed non-hashed files."""
    if first_deploy:
        return ["/*"]
    paths = {"/", "/index.html"}
    paths.update("/" + k for k in changed_keys if not k.startswith("assets/"))
    return sorted(paths)


def node_version_ok(version: str) -> bool:
    """Vite 8 needs Node ^20.19 or >=22.12."""
    m = re.match(r"^v?(\d+)\.(\d+)", version.strip())
    if not m:
        return False
    major, minor = int(m.group(1)), int(m.group(2))
    return (major == 20 and minor >= 19) or (major == 22 and minor >= 12) or major >= 23


def rolldown_binding_package(os_name: str, machine: str) -> str | None:
    """npm package with rolldown's native binary for this machine (lockfiles made on one OS can
    lack the optional dependency for another)."""
    machine = machine.lower()
    arch = {"amd64": "x64", "x86_64": "x64", "arm64": "arm64", "aarch64": "arm64"}.get(machine)
    if arch is None:
        return None
    if os_name == "win32":
        return f"@rolldown/binding-win32-{arch}-msvc"
    if os_name == "darwin":
        return f"@rolldown/binding-darwin-{arch}"
    if os_name.startswith("linux"):
        return f"@rolldown/binding-linux-{arch}-gnu"
    return None


# ------------------------------------------------------------------------------------------------
# AWS plumbing
# ------------------------------------------------------------------------------------------------


def err_code(exc: Exception) -> str:
    response = getattr(exc, "response", None) or {}
    return str(response.get("Error", {}).get("Code", ""))


class Aws:
    def __init__(self, cfg: Config) -> None:
        import boto3  # imported here so the pure helpers are testable without AWS setup

        self.session = boto3.Session(profile_name=cfg.profile, region_name=cfg.region)
        self.cfg = cfg
        self._clients: dict[str, Any] = {}
        self.account_id = self.client("sts").get_caller_identity()["Account"]

    def client(self, name: str) -> Any:
        if name not in self._clients:
            from botocore.config import Config as BotoConfig

            # The Lambda zip (~20 MB, ~27 MB base64) goes up in one request: on a slow uplink the
            # default 60 s socket timeout (it also bounds each write) is too short.
            slow = name == "lambda"
            self._clients[name] = self.session.client(
                name,
                config=BotoConfig(
                    connect_timeout=600 if slow else 60,
                    read_timeout=600 if slow else 60,
                    retries={"mode": "standard", "max_attempts": 3},
                ),
            )
        return self._clients[name]


def find_api(aws: Aws) -> dict[str, Any] | None:
    apigw = aws.client("apigatewayv2")
    token = None
    matches = []
    while True:
        page = apigw.get_apis(**({"NextToken": token} if token else {}))
        matches += [a for a in page.get("Items", []) if a["Name"] == aws.cfg.api_name]
        token = page.get("NextToken")
        if not token:
            break
    if len(matches) > 1:
        raise DeployError(f"{len(matches)} HTTP APIs named {aws.cfg.api_name}; delete the extras")
    return matches[0] if matches else None


def find_distribution(aws: Aws) -> dict[str, Any] | None:
    cf = aws.client("cloudfront")
    matches = []
    for page in cf.get_paginator("list_distributions").paginate():
        items = page.get("DistributionList", {}).get("Items", [])
        matches += [d for d in items if d.get("Comment") == aws.cfg.distribution_comment]
    if len(matches) > 1:
        raise DeployError(
            f"{len(matches)} distributions with comment {aws.cfg.distribution_comment}"
        )
    return matches[0] if matches else None


def api_url_of(api: Mapping[str, Any]) -> str:
    return api["ApiEndpoint"].rstrip("/")


def web_origin_of(dist: Mapping[str, Any]) -> str:
    return f"https://{dist['DomainName']}"


def effective_origins(aws: Aws) -> list[str]:
    """deploy.env origins + the CloudFront origin when the distribution exists."""
    dist = find_distribution(aws)
    return merge_origins(aws.cfg.allowed_origins, [web_origin_of(dist)] if dist else [])


# --- api -----------------------------------------------------------------------------------------


def find_git_bash() -> str:
    if os.environ.get("BASH"):
        return os.environ["BASH"]
    if sys.platform == "win32":
        # Not plain `bash`: on Windows that can resolve to WSL's System32\bash.exe.
        for candidate in (
            Path(os.environ.get("PROGRAMFILES", r"C:\Program Files")) / "Git" / "bin" / "bash.exe",
            Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Git" / "bin" / "bash.exe",
        ):
            if candidate.is_file():
                return str(candidate)
        raise DeployError("Git Bash not found; set BASH=<path to Git's bin/bash.exe>")
    found = shutil.which("bash")
    if not found:
        raise DeployError("bash not found")
    return found


def git_revision(allow_dirty: bool) -> str:
    """Full commit SHA for GIT_SHA (GET /health "version"; infra/smoke.py --expect-sha checks it).

    A tree with uncommitted changes to tracked files is refused unless allow_dirty, and then
    deployed as "<sha>-dirty" so it can never be mistaken for the tagged commit.
    """
    git = ["git", "-C", str(ROOT_DIR)]
    try:
        sha = subprocess.run(
            [*git, "rev-parse", "HEAD"], capture_output=True, text=True, check=True
        ).stdout.strip()
        dirty = subprocess.run(
            [*git, "status", "--porcelain", "--untracked-files=no"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError) as exc:
        raise DeployError(f"cannot read the git commit ({exc})") from exc
    if dirty:
        if not allow_dirty:
            raise DeployError(
                "uncommitted changes to tracked files; commit them (the deployed version must be "
                "a commit) or pass --allow-dirty for a throwaway deploy"
            )
        log("WARNING: deploying a dirty tree; /health will report <sha>-dirty")
        return f"{sha}-dirty"
    return sha


def build_package(git_sha: str) -> bytes:
    env = dict(os.environ)
    env.setdefault("PYTHON", sys.executable)  # pip from the interpreter running this script
    log("running infra/build.sh")
    subprocess.run([find_git_bash(), str(INFRA_DIR / "build.sh")], check=True, env=env)
    if not STAGE_DIR.is_dir():
        raise DeployError("infra/build.sh did not stage infra/.build/api")
    unzipped = sum(p.stat().st_size for p in STAGE_DIR.rglob("*") if p.is_file())
    if unzipped >= MAX_UNZIPPED_BYTES:
        raise DeployError(f"package is {unzipped / 2**20:.1f} MB unzipped (Lambda limit 250 MB)")
    data = deterministic_zip(STAGE_DIR)
    if len(data) >= MAX_ZIP_BYTES:
        raise DeployError(
            f"zip is {len(data) / 2**20:.1f} MB; direct Lambda upload is limited to 50 MB. "
            "Trim backend/requirements.txt or upload via S3."
        )
    # build.sh records a 12-char short SHA; the deployed GIT_SHA is the full one from git_revision.
    staged = (BUILD_DIR / "git_sha").read_text(encoding="utf-8").strip()
    if not git_sha.startswith(staged.removesuffix("-dirty")):
        raise DeployError(f"build.sh staged {staged}, but HEAD is {git_sha}; rerun")
    log(
        f"package: {len(data) / 2**20:.1f} MB zipped, {unzipped / 2**20:.1f} MB unzipped, "
        f"GIT_SHA={git_sha}, CodeSha256={code_sha256(data)}"
    )
    return data


def ensure_table(aws: Aws) -> str:
    ddb = aws.client("dynamodb")
    name = aws.cfg.table_name
    try:
        table = ddb.describe_table(TableName=name)["Table"]
        log(f"table {name}: exists ({table['TableStatus']})")
    except ddb.exceptions.ResourceNotFoundException:
        table = ddb.create_table(
            TableName=name,
            BillingMode="PAY_PER_REQUEST",
            AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}],
            KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}],
        )["TableDescription"]
        log(f"table {name}: created")
    if table["TableStatus"] != "ACTIVE":
        ddb.get_waiter("table_exists").wait(TableName=name, WaiterConfig={"Delay": 3})
        log(f"table {name}: ACTIVE")
    ensure_ttl(ddb, name)
    return table["TableArn"]


def ensure_ttl(ddb: Any, name: str) -> None:
    """TTL on `expires_at`, so expired rejection markers are deleted (idempotent)."""
    ttl = ddb.describe_time_to_live(TableName=name).get("TimeToLiveDescription", {})
    if ttl.get("AttributeName") == TTL_ATTRIBUTE and ttl.get("TimeToLiveStatus") in (
        "ENABLED",
        "ENABLING",
    ):
        log(f"table {name}: TTL on {TTL_ATTRIBUTE} already enabled")
        return
    ddb.update_time_to_live(
        TableName=name,
        TimeToLiveSpecification={"Enabled": True, "AttributeName": TTL_ATTRIBUTE},
    )
    log(f"table {name}: TTL enabled on {TTL_ATTRIBUTE}")


def ensure_log_group(aws: Aws) -> None:
    logs = aws.client("logs")
    name = aws.cfg.log_group
    groups = logs.describe_log_groups(logGroupNamePrefix=name)["logGroups"]
    if any(g["logGroupName"] == name for g in groups):
        log(f"log group {name}: exists")
    else:
        logs.create_log_group(logGroupName=name)
        log(f"log group {name}: created")
    logs.put_retention_policy(logGroupName=name, retentionInDays=LOG_RETENTION_DAYS)


def ensure_role(aws: Aws) -> tuple[str, bool]:
    iam = aws.client("iam")
    cfg = aws.cfg
    trust = lambda_trust_policy(aws.account_id)
    created = False
    try:
        role = iam.get_role(RoleName=cfg.role_name)["Role"]
        log(f"role {cfg.role_name}: exists")
        if role.get("AssumeRolePolicyDocument") != trust:
            try:
                iam.update_assume_role_policy(
                    RoleName=cfg.role_name, PolicyDocument=json.dumps(trust)
                )
                log(f"role {cfg.role_name}: trust policy updated")
            except Exception as exc:  # best effort: the role still works
                log(f"WARNING: could not update the trust policy ({err_code(exc) or exc})")
    except iam.exceptions.NoSuchEntityException:
        role = iam.create_role(
            RoleName=cfg.role_name,
            AssumeRolePolicyDocument=json.dumps(trust),
            Description="Edurism API Lambda execution role (infra/deploy.py)",
        )["Role"]
        created = True
        log(f"role {cfg.role_name}: created")
    policy = lambda_role_policy(
        region=cfg.region,
        account_id=aws.account_id,
        table_name=cfg.table_name,
        log_group=cfg.log_group,
        model_id=cfg.model_id,
    )
    iam.put_role_policy(
        RoleName=cfg.role_name, PolicyName=ROLE_POLICY_NAME, PolicyDocument=json.dumps(policy)
    )
    return role["Arn"], created


def ensure_function(aws: Aws, zip_bytes: bytes, role_arn: str, env: dict[str, str]) -> str:
    lam = aws.client("lambda")
    cfg = aws.cfg
    name = cfg.function_name
    settings = {
        "Role": role_arn,
        "Handler": "app.main.handler",
        "Runtime": "python3.11",
        "MemorySize": 1024,
        "Timeout": 29,
        "Description": "Edurism FastAPI app (GET /health, POST /translate)",
        "Environment": {"Variables": env},
    }
    try:
        current = lam.get_function_configuration(FunctionName=name)
    except lam.exceptions.ResourceNotFoundException:
        current = None

    if current is None:
        log(f"function {name}: uploading {len(zip_bytes) / 2**20:.1f} MB (slow links: minutes)")
        deadline = time.monotonic() + 120
        while True:
            try:
                fn = lam.create_function(
                    FunctionName=name,
                    Code={"ZipFile": zip_bytes},
                    Architectures=["x86_64"],
                    PackageType="Zip",
                    Publish=False,
                    **settings,
                )
                log(f"function {name}: created")
                lam.get_waiter("function_active_v2").wait(FunctionName=name)
                ensure_concurrency(aws)
                return fn["FunctionArn"]
            except lam.exceptions.InvalidParameterValueException as exc:
                # A brand-new role takes a few seconds to become assumable by Lambda.
                if "cannot be assumed" not in str(exc) or time.monotonic() > deadline:
                    raise
                log("role not assumable yet (IAM propagation), retrying in 5 s")
                time.sleep(5)
            except lam.exceptions.ResourceConflictException:
                # An SDK retry after a timed-out upload that did in fact create the function.
                lam.get_waiter("function_active_v2").wait(FunctionName=name)
                current = lam.get_function_configuration(FunctionName=name)
                log(f"function {name}: already exists (earlier attempt); updating it")
                break

    if current is not None:
        arn = current["FunctionArn"]
        if current.get("CodeSha256") == code_sha256(zip_bytes):
            log(f"function {name}: code unchanged")
        else:
            log(f"function {name}: uploading {len(zip_bytes) / 2**20:.1f} MB")
            lam.update_function_code(FunctionName=name, ZipFile=zip_bytes, Publish=False)
            lam.get_waiter("function_updated_v2").wait(FunctionName=name)
            log(f"function {name}: code updated")
        live = {
            "Role": current.get("Role"),
            "Handler": current.get("Handler"),
            "Runtime": current.get("Runtime"),
            "MemorySize": current.get("MemorySize"),
            "Timeout": current.get("Timeout"),
            "Description": current.get("Description"),
            "Environment": {"Variables": current.get("Environment", {}).get("Variables", {})},
        }
        if live == settings:
            log(f"function {name}: configuration unchanged")
        else:
            lam.update_function_configuration(FunctionName=name, **settings)
            lam.get_waiter("function_updated_v2").wait(FunctionName=name)
            log(f"function {name}: configuration updated")

    ensure_concurrency(aws)
    return arn


def ensure_concurrency(aws: Aws) -> None:
    lam = aws.client("lambda")
    name, wanted = aws.cfg.function_name, aws.cfg.reserved_concurrency
    current = lam.get_function_concurrency(FunctionName=name).get("ReservedConcurrentExecutions")
    if wanted > 0:
        if current != wanted:
            lam.put_function_concurrency(FunctionName=name, ReservedConcurrentExecutions=wanted)
        log(f"function {name}: reserved concurrency {wanted}")
    elif current is not None:
        # 0 means "don't reserve" (template.yaml). The kill switch is a manual put of 0.
        try:
            lam.delete_function_concurrency(FunctionName=name)
            log(f"function {name}: reserved concurrency removed")
        except Exception as exc:
            log(f"WARNING: could not remove reserved concurrency ({err_code(exc) or exc})")


def set_translate_enabled(aws: Aws, enabled: bool) -> None:
    """Set TRANSLATE_ENABLED on the Lambda without touching code or the other variables."""
    lam = aws.client("lambda")
    name = aws.cfg.function_name
    current = lam.get_function_configuration(FunctionName=name)
    variables = dict(current.get("Environment", {}).get("Variables", {}))
    if enabled:
        if variables.pop("TRANSLATE_ENABLED", None) is None:
            log(f"function {name}: on-demand translation already on")
            return
    elif variables.get("TRANSLATE_ENABLED") == "false":
        log(f"function {name}: on-demand translation already off")
        return
    else:
        variables["TRANSLATE_ENABLED"] = "false"
    lam.update_function_configuration(FunctionName=name, Environment={"Variables": variables})
    lam.get_waiter("function_updated_v2").wait(FunctionName=name)
    state = "ON" if enabled else "OFF (TRANSLATE_ENABLED=false)"
    log(f"function {name}: on-demand translation {state}")


def update_function_origins(aws: Aws, origins: list[str]) -> None:
    """Set ALLOWED_ORIGINS on the Lambda without touching code or the other variables."""
    lam = aws.client("lambda")
    name = aws.cfg.function_name
    current = lam.get_function_configuration(FunctionName=name)
    variables = dict(current.get("Environment", {}).get("Variables", {}))
    value = ",".join(origins)
    if variables.get("ALLOWED_ORIGINS") == value:
        log(f"function {name}: ALLOWED_ORIGINS unchanged")
        return
    variables["ALLOWED_ORIGINS"] = value
    lam.update_function_configuration(FunctionName=name, Environment={"Variables": variables})
    lam.get_waiter("function_updated_v2").wait(FunctionName=name)
    log(f"function {name}: ALLOWED_ORIGINS={value}")


def ensure_api(aws: Aws, function_arn: str, origins: list[str]) -> dict[str, Any]:
    apigw = aws.client("apigatewayv2")
    cfg = aws.cfg
    cors = cors_configuration(origins)
    api = find_api(aws)
    if api is None:
        api = apigw.create_api(
            Name=cfg.api_name,
            ProtocolType="HTTP",
            Description="Edurism public API",
            CorsConfiguration=cors,
        )
        log(f"http api {cfg.api_name}: created ({api['ApiId']})")
    else:
        log(f"http api {cfg.api_name}: exists ({api['ApiId']})")
        set_api_cors(aws, api, origins)
    api_id = api["ApiId"]

    integrations = apigw.get_integrations(ApiId=api_id).get("Items", [])
    integration = next((i for i in integrations if i.get("IntegrationUri") == function_arn), None)
    if integration is None:
        integration = apigw.create_integration(
            ApiId=api_id,
            IntegrationType="AWS_PROXY",
            IntegrationUri=function_arn,
            PayloadFormatVersion="2.0",
            Description="Lambda proxy to the FastAPI app",
        )
        log(f"http api: integration created ({integration['IntegrationId']})")
    target = f"integrations/{integration['IntegrationId']}"

    routes = apigw.get_routes(ApiId=api_id).get("Items", [])
    # $default sends everything to FastAPI; POST /translate is its own route (same target) only
    # so that it can have its own, lower throttle.
    for key in ("$default", TRANSLATE_ROUTE_KEY):
        route = next((r for r in routes if r["RouteKey"] == key), None)
        if route is None:
            apigw.create_route(ApiId=api_id, RouteKey=key, Target=target)
            log(f"http api: {key} route created")
        elif route.get("Target") != target:
            apigw.update_route(ApiId=api_id, RouteId=route["RouteId"], Target=target)
            log(f"http api: {key} route retargeted")

    default_settings, route_settings = stage_throttling()
    stages = apigw.get_stages(ApiId=api_id).get("Items", [])
    stage = next((s for s in stages if s["StageName"] == "$default"), None)
    summary = (
        f"throttling {THROTTLE_RATE:g} rps / burst {THROTTLE_BURST}, {TRANSLATE_ROUTE_KEY} "
        f"{TRANSLATE_THROTTLE_RATE:g} rps / burst {TRANSLATE_THROTTLE_BURST}"
    )
    if stage is None:
        apigw.create_stage(
            ApiId=api_id,
            StageName="$default",
            AutoDeploy=True,
            DefaultRouteSettings=default_settings,
            RouteSettings=route_settings,
        )
        log(f"http api: $default stage created (auto-deploy, {summary})")
    elif not stage.get("AutoDeploy") or not throttling_matches(stage):
        apigw.update_stage(
            ApiId=api_id,
            StageName="$default",
            AutoDeploy=True,
            DefaultRouteSettings=default_settings,
            RouteSettings=route_settings,
        )
        log(f"http api: $default stage updated ({summary})")

    ensure_invoke_permission(aws, api_id)
    return apigw.get_api(ApiId=api_id)


def stage_throttling() -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    """(DefaultRouteSettings, RouteSettings) for the $default stage."""
    default = {"ThrottlingRateLimit": THROTTLE_RATE, "ThrottlingBurstLimit": THROTTLE_BURST}
    per_route = {
        TRANSLATE_ROUTE_KEY: {
            "ThrottlingRateLimit": TRANSLATE_THROTTLE_RATE,
            "ThrottlingBurstLimit": TRANSLATE_THROTTLE_BURST,
        }
    }
    return default, per_route


def throttling_matches(stage: Mapping[str, Any]) -> bool:
    default, per_route = stage_throttling()
    live_default = stage.get("DefaultRouteSettings", {})
    if any(live_default.get(k) != v for k, v in default.items()):
        return False
    live_routes = stage.get("RouteSettings", {})
    return all(
        live_routes.get(key, {}).get(k) == v
        for key, wanted in per_route.items()
        for k, v in wanted.items()
    )


def set_api_cors(aws: Aws, api: Mapping[str, Any], origins: list[str]) -> None:
    cors = cors_configuration(origins)
    if normalize_cors(api.get("CorsConfiguration")) == normalize_cors(cors):
        log("http api: CORS unchanged")
        return
    aws.client("apigatewayv2").update_api(ApiId=api["ApiId"], CorsConfiguration=cors)
    log(f"http api: CORS origins = {', '.join(cors['AllowOrigins'])}")


def ensure_invoke_permission(aws: Aws, api_id: str) -> None:
    lam = aws.client("lambda")
    source_arn = f"arn:aws:execute-api:{aws.cfg.region}:{aws.account_id}:{api_id}/*"
    try:
        policy = json.loads(lam.get_policy(FunctionName=aws.cfg.function_name)["Policy"])
        statements = policy.get("Statement", [])
    except lam.exceptions.ResourceNotFoundException:
        statements = []
    sids = {s.get("Sid"): s for s in statements}
    sid = f"{APIGW_PERMISSION_SID}-{api_id}"
    if sid in sids:
        return
    lam.add_permission(
        FunctionName=aws.cfg.function_name,
        StatementId=sid,
        Action="lambda:InvokeFunction",
        Principal="apigateway.amazonaws.com",
        SourceArn=source_arn,
    )
    log(f"function: invoke permission for {source_arn}")


def deploy_api(aws: Aws, git_sha: str) -> dict[str, Any]:
    zip_bytes = build_package(git_sha)
    ensure_table(aws)
    ensure_log_group(aws)
    role_arn, _ = ensure_role(aws)
    origins = effective_origins(aws)
    env = lambda_environment(aws.cfg, origins, git_sha)
    function_arn = ensure_function(aws, zip_bytes, role_arn, env)
    api = ensure_api(aws, function_arn, origins)
    log(f"API URL: {api_url_of(api)}")
    return api


# --- web -----------------------------------------------------------------------------------------


def node_env(cfg: Config) -> dict[str, str]:
    env = dict(os.environ)
    if cfg.node_dir:
        node_dir = Path(cfg.node_dir)
        if not node_dir.is_dir():
            raise DeployError(f"NODE_DIR {node_dir} does not exist")
        env["PATH"] = str(node_dir) + os.pathsep + env.get("PATH", "")
    return env


def run_npm(env: dict[str, str], *args: str) -> None:
    npm = shutil.which("npm", path=env["PATH"])
    if not npm:
        raise DeployError("npm not found (set NODE_DIR to a Node 22 directory)")
    log(f"npm {' '.join(args)}")
    subprocess.run([npm, *args], cwd=FRONTEND_DIR, env=env, check=True)


def build_frontend(cfg: Config, api_url: str) -> None:
    env = node_env(cfg)
    node = shutil.which("node", path=env["PATH"])
    if not node:
        raise DeployError("node not found (set NODE_DIR to a Node 22 directory)")
    version = subprocess.run([node, "--version"], capture_output=True, text=True, check=True)
    if not node_version_ok(version.stdout):
        raise DeployError(
            f"Node {version.stdout.strip()} is too old for Vite (needs ^20.19 or >=22.12). "
            "Set NODE_DIR in infra/deploy.env to a portable Node 22 directory."
        )
    log(f"node {version.stdout.strip()} ({node})")
    run_npm(env, "ci", "--no-audit", "--no-fund")

    binding = rolldown_binding_package(sys.platform, platform.machine())
    rolldown_pkg = FRONTEND_DIR / "node_modules" / "rolldown" / "package.json"
    if binding and rolldown_pkg.is_file():
        binding_dir = FRONTEND_DIR / "node_modules" / Path(*binding.split("/"))
        if not binding_dir.is_dir():
            ver = json.loads(rolldown_pkg.read_text(encoding="utf-8"))["version"]
            # --no-save: package.json and the lockfile stay untouched.
            run_npm(env, "install", "--no-save", "--no-audit", "--no-fund", f"{binding}@{ver}")
    env["VITE_API_BASE_URL"] = api_url
    run_npm(env, "run", "build")
    if not (DIST_DIR / "index.html").is_file():
        raise DeployError("frontend build produced no dist/index.html")


def ensure_bucket(aws: Aws) -> None:
    s3 = aws.client("s3")
    name = aws.cfg.bucket_name
    try:
        s3.head_bucket(Bucket=name)
        log(f"bucket {name}: exists")
    except Exception as exc:
        if err_code(exc) not in ("404", "NoSuchBucket", "NotFound"):
            raise
        s3.create_bucket(
            Bucket=name, CreateBucketConfiguration={"LocationConstraint": aws.cfg.region}
        )
        s3.get_waiter("bucket_exists").wait(Bucket=name)
        log(f"bucket {name}: created")
    s3.put_public_access_block(
        Bucket=name,
        PublicAccessBlockConfiguration={
            "BlockPublicAcls": True,
            "IgnorePublicAcls": True,
            "BlockPublicPolicy": True,
            "RestrictPublicBuckets": True,
        },
    )
    # New buckets already default to these two; set them explicitly where allowed, else verify.
    best_effort(
        "BucketOwnerEnforced",
        lambda: s3.put_bucket_ownership_controls(
            Bucket=name,
            OwnershipControls={"Rules": [{"ObjectOwnership": "BucketOwnerEnforced"}]},
        ),
        lambda: (
            s3.get_bucket_ownership_controls(Bucket=name)["OwnershipControls"]["Rules"][0][
                "ObjectOwnership"
            ]
            == "BucketOwnerEnforced"
        ),
    )
    best_effort(
        "default encryption SSE-S3",
        lambda: s3.put_bucket_encryption(
            Bucket=name,
            ServerSideEncryptionConfiguration={
                "Rules": [{"ApplyServerSideEncryptionByDefault": {"SSEAlgorithm": "AES256"}}]
            },
        ),
        lambda: bool(
            s3.get_bucket_encryption(Bucket=name)["ServerSideEncryptionConfiguration"]["Rules"]
        ),
    )


def best_effort(label: str, apply, verify) -> None:
    try:
        apply()
        log(f"bucket: {label} set")
        return
    except Exception as exc:
        reason = err_code(exc) or str(exc)
    try:
        ok = verify()
    except Exception:
        ok = None
    state = {True: "already in place (AWS default)", False: "NOT in place", None: "unverifiable"}
    log(f"bucket: {label} not set ({reason}); {state[ok]}")


def ensure_oac(aws: Aws) -> str:
    cf = aws.client("cloudfront")
    name = aws.cfg.oac_name
    for page in cf.get_paginator("list_origin_access_controls").paginate():
        for item in page.get("OriginAccessControlList", {}).get("Items", []):
            if item["Name"] == name:
                log(f"origin access control {name}: exists ({item['Id']})")
                return item["Id"]
    oac = cf.create_origin_access_control(
        OriginAccessControlConfig={
            "Name": name,
            "Description": "Edurism web bucket (infra/deploy.py)",
            "SigningProtocol": "sigv4",
            "SigningBehavior": "always",
            "OriginAccessControlOriginType": "s3",
        }
    )["OriginAccessControl"]
    log(f"origin access control {name}: created ({oac['Id']})")
    return oac["Id"]


def managed_policy_id(aws: Aws, kind: str, name: str) -> str:
    cf = aws.client("cloudfront")
    if kind == "cache":
        items = cf.list_cache_policies(Type="managed")["CachePolicyList"].get("Items", [])
        pairs = [
            (i["CachePolicy"]["Id"], i["CachePolicy"]["CachePolicyConfig"]["Name"]) for i in items
        ]
    else:
        items = cf.list_response_headers_policies(Type="managed")["ResponseHeadersPolicyList"].get(
            "Items", []
        )
        pairs = [
            (
                i["ResponseHeadersPolicy"]["Id"],
                i["ResponseHeadersPolicy"]["ResponseHeadersPolicyConfig"]["Name"],
            )
            for i in items
        ]
    for pid, pname in pairs:
        if pname in (name, f"Managed-{name}"):
            return pid
    raise DeployError(f"managed CloudFront {kind} policy {name!r} not found")


def ensure_distribution(aws: Aws, oac_id: str) -> tuple[dict[str, Any], bool]:
    cf = aws.client("cloudfront")
    cfg = aws.cfg
    desired = distribution_config(
        comment=cfg.distribution_comment,
        bucket=cfg.bucket_name,
        region=cfg.region,
        oac_id=oac_id,
        cache_policy_id=managed_policy_id(aws, "cache", CACHE_POLICY_NAME),
        response_headers_policy_id=managed_policy_id(aws, "headers", RESPONSE_HEADERS_POLICY_NAME),
        caller_reference=cfg.distribution_comment,
    )
    summary = find_distribution(aws)
    if summary is None:
        dist = cf.create_distribution(DistributionConfig=desired)["Distribution"]
        log(f"cloudfront {dist['Id']}: created ({dist['DomainName']})")
        return dist, True
    got = cf.get_distribution_config(Id=summary["Id"])
    existing = got["DistributionConfig"]
    desired["CallerReference"] = existing["CallerReference"]
    merged = deep_merge(existing, desired)
    if canonical(merged) == canonical(existing):
        log(f"cloudfront {summary['Id']}: configuration unchanged")
    else:
        cf.update_distribution(Id=summary["Id"], IfMatch=got["ETag"], DistributionConfig=merged)
        log(f"cloudfront {summary['Id']}: configuration updated")
    return cf.get_distribution(Id=summary["Id"])["Distribution"], False


def sync_dist(aws: Aws) -> list[str]:
    s3 = aws.client("s3")
    bucket = aws.cfg.bucket_name
    local = {
        p.relative_to(DIST_DIR).as_posix(): p.read_bytes()
        for p in sorted(DIST_DIR.rglob("*"))
        if p.is_file()
    }
    remote: dict[str, str] = {}
    for page in s3.get_paginator("list_objects_v2").paginate(Bucket=bucket):
        remote.update({o["Key"]: o["ETag"] for o in page.get("Contents", [])})
    upload, unchanged, delete = plan_uploads(local, remote)
    # Hashed assets first, the app shell last, so index.html never points at missing files.
    for key in sorted(upload, key=lambda k: (k == "index.html", k)):
        s3.put_object(
            Bucket=bucket,
            Key=key,
            Body=local[key],
            ContentType=content_type_for(key),
            CacheControl=cache_control_for(key),
        )
    for key in delete:
        s3.delete_object(Bucket=bucket, Key=key)
    log(f"s3 sync: {len(upload)} uploaded, {len(unchanged)} unchanged, {len(delete)} deleted")
    return upload


def deploy_web(aws: Aws, wait: bool) -> tuple[dict[str, Any], dict[str, Any]]:
    cfg = aws.cfg
    api = find_api(aws)
    if api is None:
        raise DeployError(f"HTTP API {cfg.api_name} not found; run `deploy.py api` first")
    api_url = api_url_of(api)
    build_frontend(cfg, api_url)
    ensure_bucket(aws)
    oac_id = ensure_oac(aws)
    dist, created = ensure_distribution(aws, oac_id)
    dist_arn = dist["ARN"]
    aws.client("s3").put_bucket_policy(
        Bucket=cfg.bucket_name, Policy=json.dumps(bucket_policy(cfg.bucket_name, dist_arn))
    )
    log(f"bucket {cfg.bucket_name}: policy allows only {dist_arn}")
    changed = sync_dist(aws)
    if created or changed:
        paths = invalidation_paths(changed, first_deploy=created)
        aws.client("cloudfront").create_invalidation(
            DistributionId=dist["Id"],
            InvalidationBatch={
                "Paths": {"Quantity": len(paths), "Items": paths},
                "CallerReference": f"deploy-{int(time.time())}",
            },
        )
        log(f"cloudfront: invalidated {', '.join(paths)}")
    else:
        log("cloudfront: nothing changed, no invalidation")

    # Let the site call the API: CloudFront origin into API CORS and the Lambda's ALLOWED_ORIGINS.
    origins = merge_origins(cfg.allowed_origins, [web_origin_of(dist)])
    set_api_cors(aws, api, origins)
    update_function_origins(aws, origins)

    if wait:
        status = aws.client("cloudfront").get_distribution(Id=dist["Id"])["Distribution"]["Status"]
        if status != "Deployed":
            log("cloudfront: waiting until Deployed (first deploy takes ~5-15 min)...")
            aws.client("cloudfront").get_waiter("distribution_deployed").wait(
                Id=dist["Id"], WaiterConfig={"Delay": 30, "MaxAttempts": 60}
            )
        log("cloudfront: Deployed")
    else:
        log("cloudfront: not waiting (--no-wait); the URL works once the status is Deployed")
    log(f"WEB URL: {web_origin_of(dist)}")
    return api, dist


# --- outputs and smoke ---------------------------------------------------------------------------


def collect_outputs(aws: Aws) -> dict[str, Any]:
    cfg = aws.cfg
    api = find_api(aws)
    dist = find_distribution(aws)
    outputs = {
        "api_url": api_url_of(api) if api else None,
        "web_url": web_origin_of(dist) if dist else None,
        "distribution_id": dist["Id"] if dist else None,
        "bucket": cfg.bucket_name,
        "function": cfg.function_name,
        "table": cfg.table_name,
        "role": f"arn:aws:iam::{aws.account_id}:role/{cfg.role_name}",
        "region": cfg.region,
    }
    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUTS_FILE.write_text(json.dumps(outputs, indent=2) + "\n", encoding="utf-8")
    return outputs


def http(
    method: str, url: str, body: bytes | None = None, headers: Mapping[str, str] | None = None
) -> tuple[int, dict[str, str], bytes]:
    req = urllib.request.Request(url, data=body, method=method, headers=dict(headers or {}))
    req.add_header("User-Agent", "edurism-deploy-smoke")
    try:
        with urllib.request.urlopen(req, timeout=40) as resp:
            return resp.status, {k.lower(): v for k, v in resp.headers.items()}, resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, {k.lower(): v for k, v in exc.headers.items()}, exc.read()


def check(label: str, ok: bool, detail: str) -> bool:
    log(f"smoke {'PASS' if ok else 'FAIL'}: {label} -> {detail}")
    return ok


FALLBACK_PROBE = ("entry_area_rect", "de")


def smoke_probe(content_path: Path = ROOT_DIR / "content" / "content.json") -> tuple[str, str]:
    """A text that is always prepared (never calls Bedrock): the first entry in its class
    language, else the first question in one of its languages (same rule as infra/smoke.py)."""
    try:
        content = json.loads(content_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return FALLBACK_PROBE
    if not isinstance(content, dict):
        return FALLBACK_PROBE
    for entry in content.get("entries", []):
        lang = entry.get("class_language", "")
        if entry.get("id") and lang in entry.get("text", {}):
            return entry["id"], lang
    for question in content.get("questions", []):
        if question.get("id") and question.get("text"):
            return question["id"], next(iter(question["text"]))
    return FALLBACK_PROBE


def smoke_api(api_url: str) -> bool:
    status, body = 0, b""
    for _ in range(5):  # cold start / just-updated function
        status, _, body = http("GET", f"{api_url}/health")
        if status == 200:
            break
        time.sleep(3)
    ok = check("GET /health", status == 200, f"{status} {body.decode(errors='replace')[:200]}")
    item_id, lang = smoke_probe()
    payload = json.dumps({"question_id": item_id, "lang": lang}).encode()
    status, _, body = http(
        "POST", f"{api_url}/translate", payload, {"content-type": "application/json"}
    )
    ok &= check(
        f"POST /translate {item_id} {lang}",
        status == 200,
        f"{status} {body.decode(errors='replace')[:160]}",
    )
    # Informational: a language without a prepared translation needs Bedrock (A6).
    payload = json.dumps({"question_id": item_id, "lang": "uk"}).encode()
    status, _, body = http(
        "POST", f"{api_url}/translate", payload, {"content-type": "application/json"}
    )
    log(f"smoke INFO: POST /translate uk -> {status} {body.decode(errors='replace')[:160]}")
    return ok


def smoke_web(web_url: str, api_url: str) -> bool:
    status, headers, body = http("GET", web_url)
    ok = check(
        "GET /",
        status == 200 and "text/html" in headers.get("content-type", ""),
        f"{status} {headers.get('content-type')} {len(body)} bytes",
    )
    status, headers, _ = http("GET", f"{web_url}/some/deep/path")
    ok &= check(
        "GET /some/deep/path (SPA fallback)",
        status == 200 and "text/html" in headers.get("content-type", ""),
        f"{status} {headers.get('content-type')}",
    )
    status, headers, _ = http(
        "OPTIONS",
        f"{api_url}/translate",
        headers={
            "Origin": web_url,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    acao = headers.get("access-control-allow-origin")
    ok &= check(
        "CORS preflight OPTIONS /translate", acao == web_url, f"{status} allow-origin={acao}"
    )
    return ok


# --- CLI -----------------------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    # Smoke output can contain any script (a uk/ar translation). Windows consoles and pipes
    # default to cp1252, which would crash on it after a successful deploy.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument(
        "command",
        choices=["api", "web", "all", "outputs", "kill", "translate-off", "translate-on"],
    )
    parser.add_argument("--no-wait", action="store_true", help="don't wait for CloudFront")
    parser.add_argument("--skip-smoke", action="store_true", help="skip the HTTP smoke checks")
    parser.add_argument(
        "--allow-dirty", action="store_true", help="deploy uncommitted changes (as <sha>-dirty)"
    )
    args = parser.parse_args(argv)
    try:
        cfg = load_config()
        git_sha = git_revision(args.allow_dirty) if args.command in ("api", "all") else ""
        aws = Aws(cfg)
        log(
            f"account {aws.account_id}, region {cfg.region}, profile {cfg.profile}, "
            f"prefix {cfg.prefix}"
        )
        if args.command == "kill":
            aws.client("lambda").put_function_concurrency(
                FunctionName=cfg.function_name, ReservedConcurrentExecutions=0
            )
            log(
                f"KILL SWITCH ON: {cfg.function_name} reserved concurrency 0. The API no longer "
                "answers; the frontend falls back to the class language. Undo: deploy.py api"
            )
            return 0
        if args.command in ("translate-off", "translate-on"):
            set_translate_enabled(aws, args.command == "translate-on")
            return 0
        ok = True
        if args.command in ("api", "all"):
            api = deploy_api(aws, git_sha)
            if not args.skip_smoke:
                ok &= smoke_api(api_url_of(api))
        if args.command in ("web", "all"):
            api, dist = deploy_web(aws, wait=not args.no_wait)
            if not args.skip_smoke and not args.no_wait:
                ok &= smoke_web(web_origin_of(dist), api_url_of(api))
        outputs = collect_outputs(aws)
        print(json.dumps(outputs, indent=2))
        log(f"outputs written to {OUTPUTS_FILE.relative_to(ROOT_DIR).as_posix()}")
        if not ok:
            log("some smoke checks FAILED (see above)")
            return 1
        return 0
    except DeployError as exc:
        print(f"deploy.py: ERROR: {exc}", file=sys.stderr)
        return 2
    except subprocess.CalledProcessError as exc:
        print(f"deploy.py: ERROR: command failed ({exc.returncode}): {exc.cmd}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
