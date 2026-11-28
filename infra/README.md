# infra/

AWS infrastructure for the Edurism API, as code (region `eu-west-1`). `deploy.py` (boto3, no
CloudFormation) is what the team deploys with; `template.yaml` (AWS SAM) mirrors it resource by resource.
The full step-by-step guide, including first-time setup, is in [`docs/DEPLOY.md`](../docs/DEPLOY.md).

| File | What it is |
|---|---|
| `deploy.py` | The deploy the team uses (boto3 only): `api`, `web`, `all`, `outputs`, `kill`, `translate-off`, `translate-on` |
| `template.yaml` | The API stack: Lambda (FastAPI via Mangum), HTTP API, DynamoDB translation cache, IAM role, log group |
| `build.sh` | Copies `content/content.json` into the package and installs Linux wheels into `.build/api/` (`--use-container`: via `sam build --use-container`) |
| `deploy.sh` | `sam deploy` with every parameter passed explicitly (reads `deploy.env`), then curls `/health` |
| `deploy.env.example` | Settings for `deploy.sh`. Copy it to `deploy.env` (gitignored) |
| `budget.yaml` | Optional $20/month AWS Budgets email alarm (separate stack: it needs account-level permissions) |

Generated and gitignored: `.build/` (staged Lambda code), `.aws-sam/` (`sam build` output), `deploy.env`, `samconfig.toml`.

```bash
cp infra/deploy.env.example infra/deploy.env   # then set BEDROCK_MODEL_ID
infra/build.sh                                 # or: infra/build.sh --use-container (Docker)
infra/deploy.sh
```

## Design notes
- **No secrets in the stack.** Bedrock is reached through the Lambda role. The OpenRouter key never leaves a laptop.
- **Bedrock IAM:** `bedrock:InvokeModel` only (that is the action the Converse API is authorised by; we don't stream),
  on the `eu.` inference profile and on the foundation model in `eu-*` regions, with a condition that the model can
  only be reached through that profile.
- **Cost caps:** Lambda reserved concurrency 10, HTTP API throttling 50 req/s (burst 100) with
  `POST /translate` at 5 req/s (burst 10), 7-day log retention, on-demand DynamoDB with no point-in-time
  recovery (it's a rebuildable cache), and a 6-hour negative cache for rejected translations (TTL on `expires_at`).
- **DynamoDB IAM:** `GetItem` and `PutItem` on the cache table only.
- **Teardown removes everything** (`sam delete`): the table and log group use `DeletionPolicy: Delete`.
- **CORS** is configured in API Gateway from the `AllowedOrigins` parameter (in the OpenAPI body, because SAM's
  `CorsConfiguration` drops settings when `AllowOrigins` is an intrinsic function).
- **No API access logs:** they would store client IP addresses, and Edurism stores no personal data.
