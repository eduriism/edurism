# infra/

AWS infrastructure for the Edurism API, as code (AWS SAM, region `eu-central-1`).
The full step-by-step guide, including first-time setup, is in [`docs/DEPLOY.md`](../docs/DEPLOY.md).

| File | What it is |
|---|---|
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
- **Cost caps:** Lambda reserved concurrency 5, HTTP API throttling 10 req/s (burst 20), 14-day log retention,
  on-demand DynamoDB with no point-in-time recovery (it's a rebuildable cache).
- **Teardown removes everything** (`sam delete`): the table and log group use `DeletionPolicy: Delete`.
- **CORS** is configured in API Gateway from the `AllowedOrigins` parameter (in the OpenAPI body, because SAM's
  `CorsConfiguration` drops settings when `AllowOrigins` is an intrinsic function).
- **No API access logs:** they would store client IP addresses, and Edurism stores no personal data.
