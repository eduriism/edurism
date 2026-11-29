#!/usr/bin/env bash
# Build the Edurism API Lambda package.
#
# Usage (from anywhere; Git Bash on Windows or Linux/macOS):
#   infra/build.sh                  # no Docker: pip downloads Linux wheels (manylinux2014_x86_64, cp311)
#   infra/build.sh --use-container  # Docker: `sam build --use-container` (SAM python3.11 build image)
#
# Env: PYTHON=<interpreter with pip> overrides the auto-detected Python (any 3.x works in the
#      no-Docker mode; pip is told to fetch 3.11 wheels).
#
# Output: infra/.build/api/      the Lambda code dir (app/ + app/_content/content.json
#                                + pipeline/{bedrock,common,schemas}.py + translate prompts [+ wheels])
#         infra/.build/git_sha   the commit the package was built from (deploy.sh passes it as GitSha)
#         infra/.build/mode      "wheels" or "container" (tells deploy.sh which template to deploy)
#         infra/.aws-sam/build/  `sam build` output (container mode only)
#
# Why no `sam build` in the no-Docker mode: sam build's Python workflow copies the code dir with
# "*.so" excluded, which strips pydantic_core's Linux binary from pre-installed wheels (checked with
# SAM CLI 1.174). The staged dir is already the complete package, so deploy.sh deploys
# infra/template.yaml directly and `sam deploy` zips infra/.build/api as is.
set -euo pipefail

die() { echo "build.sh: ERROR: $*" >&2; exit 1; }
log() { echo "build.sh: $*"; }

USE_CONTAINER=0
for arg in "$@"; do
  case "$arg" in
    --use-container) USE_CONTAINER=1 ;;
    -h|--help) sed -n '2,20p' "$0"; exit 0 ;;
    *) die "unknown argument '$arg' (try --help)" ;;
  esac
done

INFRA_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$INFRA_DIR/.." && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
CONTENT_SRC="$ROOT_DIR/content/content.json"
CONTENT_DST_DIR="$BACKEND_DIR/app/_content"
BUILD_DIR="$INFRA_DIR/.build"
STAGE_DIR="$BUILD_DIR/api"
REQUIREMENTS="$BACKEND_DIR/requirements.txt"

# 1. Preconditions -----------------------------------------------------------------------------
[ -f "$CONTENT_SRC" ] || die "content/content.json not found at $CONTENT_SRC. \
Generate or check out the content first (see content/README.md)."
[ -f "$BACKEND_DIR/app/main.py" ] || die "backend/app/main.py not found: the FastAPI app is missing."
[ -f "$REQUIREMENTS" ] || die "backend/requirements.txt not found."
if grep -Eiq '^[[:space:]]*(sympy|jsonschema)([^A-Za-z0-9_-]|$)' "$REQUIREMENTS"; then
  die "backend/requirements.txt lists sympy/jsonschema; they must stay out of the Lambda package."
fi

# 2. Content into the package (backend/app/_content/ is gitignored) -----------------------------
mkdir -p "$CONTENT_DST_DIR"
cp "$CONTENT_SRC" "$CONTENT_DST_DIR/content.json"
log "copied content/content.json -> backend/app/_content/content.json"
# Contract v3: the concept graph (POST /intake) and the question bank (POST /translate).
if [ -f "$ROOT_DIR/content/graph.json" ]; then
  cp "$ROOT_DIR/content/graph.json" "$CONTENT_DST_DIR/graph.json"
  rm -rf "$CONTENT_DST_DIR/bank"
  cp -R "$ROOT_DIR/content/bank" "$CONTENT_DST_DIR/bank"
  log "copied content/graph.json and content/bank/ -> backend/app/_content/"
fi

# 3. Git SHA (shown by GET /health) -------------------------------------------------------------
if GIT_SHA="$(git -C "$ROOT_DIR" rev-parse --short=12 HEAD 2>/dev/null)"; then
  if [ -n "$(git -C "$ROOT_DIR" status --porcelain --untracked-files=no 2>/dev/null)" ]; then
    GIT_SHA="${GIT_SHA}-dirty"
  fi
else
  GIT_SHA="dev"
fi
export GIT_SHA
log "GIT_SHA=$GIT_SHA"

# 4. Stage the code ------------------------------------------------------------------------------
rm -rf "$STAGE_DIR"
mkdir -p "$STAGE_DIR"
printf '%s\n' "$GIT_SHA" > "$BUILD_DIR/git_sha"
cp -R "$BACKEND_DIR/app" "$STAGE_DIR/app"
# The live /translate (app/live_translator.py) reuses a few pipeline modules and the translation
# prompts. Only these: the rest of pipeline/ needs jsonschema/sympy, which the Lambda doesn't have.
mkdir -p "$STAGE_DIR/pipeline/prompts"
for f in __init__.py bedrock.py common.py schemas.py; do
  cp "$BACKEND_DIR/pipeline/$f" "$STAGE_DIR/pipeline/$f"
done
for f in translate_system.txt translate_user.txt; do
  cp "$BACKEND_DIR/pipeline/prompts/$f" "$STAGE_DIR/pipeline/prompts/$f"
done
# Never ship caches or local env files.
find "$STAGE_DIR" -type d -name '__pycache__' -prune -exec rm -rf {} +
find "$STAGE_DIR" -type f \( -name '*.pyc' -o -name '.env' -o -name '.env.*' \) -delete

# 5. Dependencies as Linux wheels ----------------------------------------------------------------
if [ "$USE_CONTAINER" -eq 1 ]; then
  # `sam build --use-container` runs pip on this file inside public.ecr.aws/sam/build-python3.11.
  cp "$REQUIREMENTS" "$STAGE_DIR/requirements.txt"
  log "dependencies will be installed by sam build --use-container (Docker)"
else
  if [ -n "${PYTHON:-}" ]; then
    read -r -a PY <<< "$PYTHON"
  elif python3 -c 'import pip' >/dev/null 2>&1; then
    PY=(python3)
  elif python -c 'import pip' >/dev/null 2>&1; then
    PY=(python)
  elif py -3 -c 'import pip' >/dev/null 2>&1; then
    PY=(py -3)
  else
    die "no Python with pip found. Install Python 3 or set PYTHON=/path/to/python."
  fi
  log "installing Linux wheels with ${PY[*]} (manylinux2014_x86_64, CPython 3.11)"
  "${PY[@]}" -m pip install \
    --requirement "$REQUIREMENTS" \
    --target "$STAGE_DIR" \
    --platform manylinux2014_x86_64 \
    --implementation cp \
    --python-version 3.11 \
    --only-binary=:all: \
    --no-compile \
    --upgrade \
    --disable-pip-version-check \
    --no-warn-conflicts \
    --quiet \
    || die "pip could not fetch Linux wheels. Try: infra/build.sh --use-container"
  # pip may leave a bin/ dir of console scripts; the Lambda doesn't need it.
  rm -rf "$STAGE_DIR/bin"
  # pydantic_core must be the Linux build, or the Lambda fails on import.
  if ! ls "$STAGE_DIR"/pydantic_core/_pydantic_core*linux*.so >/dev/null 2>&1; then
    die "no Linux pydantic_core binary in the package (wrong wheel platform?)."
  fi
fi

if [ -d "$STAGE_DIR/sympy" ] || [ -d "$STAGE_DIR/jsonschema" ]; then
  die "sympy/jsonschema ended up in the Lambda package; check backend/requirements.txt."
fi
log "staged package: $STAGE_DIR ($(du -sh "$STAGE_DIR" 2>/dev/null | cut -f1))"

# 6. sam build (container mode only) --------------------------------------------------------------
# A stale .aws-sam/build must never be deployed instead of this build.
rm -rf "$INFRA_DIR/.aws-sam/build"
if [ "$USE_CONTAINER" -eq 1 ]; then
  command -v sam >/dev/null 2>&1 || die "SAM CLI not found (docs/DEPLOY.md step 1)."
  docker info >/dev/null 2>&1 || die "Docker is not running. Start Docker Desktop or drop --use-container."
  (cd "$INFRA_DIR" && sam build --template-file template.yaml --use-container)
  echo container > "$BUILD_DIR/mode"
else
  echo wheels > "$BUILD_DIR/mode"
fi
log "done ($(cat "$BUILD_DIR/mode") mode). Next: infra/deploy.sh"
