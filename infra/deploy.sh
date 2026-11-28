#!/usr/bin/env bash
# Deploy the Edurism API stack (run infra/build.sh first).
#
# Usage:
#   infra/deploy.sh                       # deploy with settings from infra/deploy.env / environment
#   infra/deploy.sh --confirm-changeset   # extra args are passed to `sam deploy`
#
# Settings (environment variables win over infra/deploy.env; see infra/deploy.env.example):
#   AWS_PROFILE (edurism), AWS_REGION (eu-central-1), STACK_NAME (edurism-api),
#   BEDROCK_MODEL_ID (required), ALLOWED_ORIGINS, LAMBDA_ROLE_ARN, RESERVED_CONCURRENCY (10),
#   S3_BUCKET (upload bucket; empty = SAM creates its own)
#
# All parameters are passed explicitly on every deploy, so no samconfig.toml is needed and a
# redeploy never silently reuses stale values.
set -euo pipefail

die() { echo "deploy.sh: ERROR: $*" >&2; exit 1; }
log() { echo "deploy.sh: $*"; }

case "${1:-}" in -h|--help) sed -n '2,13p' "$0"; exit 0 ;; esac

INFRA_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Load infra/deploy.env without overriding variables already set in the environment.
if [ -f "$INFRA_DIR/deploy.env" ]; then
  while IFS='=' read -r key value; do
    key="${key//[[:space:]]/}"
    case "$key" in ''|\#*) continue ;; esac
    [[ "$key" =~ ^[A-Z_][A-Z0-9_]*$ ]] || die "infra/deploy.env: bad line for '$key'"
    value="${value%$'\r'}"
    if [ -z "${!key+x}" ]; then export "$key=$value"; fi
  done < "$INFRA_DIR/deploy.env"
fi

AWS_PROFILE="${AWS_PROFILE:-edurism}"
AWS_REGION="${AWS_REGION:-eu-central-1}"
STACK_NAME="${STACK_NAME:-edurism-api}"
ALLOWED_ORIGINS="${ALLOWED_ORIGINS:-http://localhost:5173}"
LAMBDA_ROLE_ARN="${LAMBDA_ROLE_ARN:-}"
RESERVED_CONCURRENCY="${RESERVED_CONCURRENCY:-10}"
S3_BUCKET="${S3_BUCKET:-}"
BEDROCK_MODEL_ID="${BEDROCK_MODEL_ID:-}"

[ -n "$BEDROCK_MODEL_ID" ] || die "BEDROCK_MODEL_ID is not set. Put the eu. inference profile ID \
in infra/deploy.env (docs/DEPLOY.md step 3)."
case "$BEDROCK_MODEL_ID" in eu.*) ;; *) die "BEDROCK_MODEL_ID must start with 'eu.' (EU inference profile)." ;; esac
case "$ALLOWED_ORIGINS" in *" "*|*/,*|*/) die "ALLOWED_ORIGINS: no spaces, no trailing slashes." ;; esac
command -v sam >/dev/null 2>&1 || die "SAM CLI not found (docs/DEPLOY.md step 1)."

MODE="$(cat "$INFRA_DIR/.build/mode" 2>/dev/null || true)"
case "$MODE" in
  container)
    TEMPLATE=".aws-sam/build/template.yaml"
    [ -f "$INFRA_DIR/$TEMPLATE" ] || die "no sam build output. Run infra/build.sh --use-container again." ;;
  wheels)
    # build.sh staged the complete package in .build/api; sam deploy zips it as is.
    TEMPLATE="template.yaml"
    ls "$INFRA_DIR"/.build/api/pydantic_core/_pydantic_core*linux*.so >/dev/null 2>&1 \
      || die "staged package incomplete. Run infra/build.sh again." ;;
  *) die "no build found. Run infra/build.sh first." ;;
esac
GIT_SHA="$(cat "$INFRA_DIR/.build/git_sha" 2>/dev/null || echo dev)"

# Upload bucket: an existing bucket you name (accounts that require a name prefix), else SAM's own.
if [ -n "$S3_BUCKET" ]; then S3_ARGS=(--s3-bucket "$S3_BUCKET" --s3-prefix "$STACK_NAME"); else S3_ARGS=(--resolve-s3); fi

log "stack=$STACK_NAME region=$AWS_REGION profile=$AWS_PROFILE git_sha=$GIT_SHA build=$MODE"
cd "$INFRA_DIR"
sam deploy \
  --template-file "$TEMPLATE" \
  --stack-name "$STACK_NAME" \
  --region "$AWS_REGION" \
  --profile "$AWS_PROFILE" \
  "${S3_ARGS[@]}" \
  --capabilities CAPABILITY_IAM \
  --no-fail-on-empty-changeset \
  --tags project=edurism \
  --parameter-overrides \
    "BedrockModelId=$BEDROCK_MODEL_ID" \
    "AllowedOrigins=$ALLOWED_ORIGINS" \
    "GitSha=$GIT_SHA" \
    "LambdaRoleArn=\"$LAMBDA_ROLE_ARN\"" \
    "ReservedConcurrency=$RESERVED_CONCURRENCY" \
  "$@"

API_URL="$(sam list stack-outputs --stack-name "$STACK_NAME" --region "$AWS_REGION" \
  --profile "$AWS_PROFILE" --output json \
  | tr -d '\r\n' \
  | sed -n 's/.*"OutputKey": *"ApiUrl", *"OutputValue": *"\([^"]*\)".*/\1/p' || true)"
if [ -z "$API_URL" ]; then
  log "deployed. Find ApiUrl with: sam list stack-outputs --stack-name $STACK_NAME --region $AWS_REGION --profile $AWS_PROFILE"
  exit 0
fi
log "ApiUrl: $API_URL"
if command -v curl >/dev/null 2>&1; then
  log "GET $API_URL/health"
  curl -sS -m 30 "$API_URL/health" && echo || log "health check failed (cold start? retry in a few seconds)"
fi
