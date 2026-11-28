# Deploying Edurism on AWS

Everything runs in **`eu-central-1`**. The backend is one SAM stack (`infra/template.yaml`): Lambda (FastAPI via
Mangum) + HTTP API + a DynamoDB translation cache. The frontend is a static site on AWS Amplify Hosting.
The frontend works without the backend (prepared languages, the diagnosis and both outcomes all run in the browser),
so if AWS breaks, the demo still runs.

> **Verification status.** This guide was written on a machine **without AWS credentials**. Nothing here has been
> deployed and Bedrock has not been called. Each step is tagged:
> **[verified locally]** = run on the dev machine (Windows 11, Git Bash) without AWS;
> **[not verified]** = needs real credentials (or a console), so it has never been run; written from the AWS
> documentation.
> When you run a step for real, change its tag (and fix the command if it needed changing).

Commands are for **Git Bash** on Windows (they also work in a Linux/macOS shell). Run them from the repo root.

---

## 0. The short version (once the tools and credentials exist)

```bash
aws sts get-caller-identity --profile edurism                         # 1. credentials work
cd backend && python -m scripts.bedrock_smoke --profile edurism \
  --model-id <eu.profile-id> && cd ..                                  # 2. Bedrock works
cp infra/deploy.env.example infra/deploy.env                           # 3. set BEDROCK_MODEL_ID in it
infra/build.sh                                                         # 4. package (or --use-container)
infra/deploy.sh                                                        # 5. deploy, prints ApiUrl + /health
```

---

## 1. Install the tools (Windows)

**[not verified]** (installers, standard AWS instructions)

```powershell
# PowerShell, once
winget install -e --id Amazon.AWSCLI
winget install -e --id Amazon.SAM-CLI
```

Without winget: AWS CLI v2 MSI `https://awscli.amazonaws.com/AWSCLIV2.msi`, SAM CLI MSI
`https://github.com/aws/aws-sam-cli/releases/latest/download/AWS_SAM_CLI_64_PY3.msi`.
Open a **new** terminal afterwards, then check:

```bash
aws --version     # aws-cli/2.x
sam --version     # SAM CLI, version 1.x
```

You also need: Python 3 with pip (any 3.x; the build fetches Python 3.11 wheels), Git Bash, `curl`.
Docker Desktop is optional (`infra/build.sh --use-container`).

## 2. Credentials

**[not verified]**

```bash
aws configure --profile edurism
#   AWS Access Key ID:     <from Reply>
#   AWS Secret Access Key: <from Reply>
#   Default region name:   eu-central-1
#   Default output format: json
```

If the credentials are **temporary** (they come with a session token), add it too:

```bash
aws configure set aws_session_token <token> --profile edurism
```

Check who you are:

```bash
aws sts get-caller-identity --profile edurism
```

Temporary credentials expire. When a command fails with `ExpiredToken`, paste fresh values the same way.
Credentials live in `~/.aws/` only. **Never** put them in the repo, `infra/deploy.env` or `backend/.env`.

### 2.1 What may these credentials do?

**[not verified]** Read-only checks. Each should print something (an empty list is fine) and not `AccessDenied`:

```bash
P="--profile edurism --region eu-central-1"
aws cloudformation list-stacks $P --max-items 1
aws lambda list-functions $P --max-items 1
aws apigatewayv2 get-apis $P
aws dynamodb list-tables $P
aws iam list-roles --profile edurism --max-items 1
aws bedrock list-foundation-models $P --by-provider anthropic --query "modelSummaries[].modelId"
aws amplify list-apps $P
```

These only prove read access. The real test of `iam:CreateRole` is the first deploy (step 6). If that fails with
`not authorized to perform: iam:CreateRole` (or `iam:PutRolePolicy`), see **6.2 Pre-made Lambda role**.
If Lambda or CloudFormation are blocked entirely, go to **Plan B** (step 12).

## 3. Bedrock model access and the model ID

**[not verified]**

1. Console → region **Europe (Frankfurt) eu-central-1** → Amazon Bedrock → **Model access**. Make sure a Claude
   model is enabled (request access if needed; Anthropic models may ask for a short use-case form once per account).
2. Find the **EU cross-region inference profile ID** for that model. It starts with **`eu.`**. Copy it exactly;
   don't guess it. Either in the console (Bedrock → **Cross-region inference**) or:

   ```bash
   aws bedrock list-inference-profiles --profile edurism --region eu-central-1 \
     --query "inferenceProfileSummaries[?starts_with(inferenceProfileId, 'eu.anthropic')].[inferenceProfileId,status]" \
     --output table
   ```

Run the smoke test (step 4) **with your own credentials before the first deploy**. In some accounts the first call
to a model sets up its subscription, which needs `aws-marketplace` permissions that the Lambda role deliberately
doesn't have; after that one call, the Lambda only needs `bedrock:InvokeModel`.

This ID is `BEDROCK_MODEL_ID` everywhere: `backend/.env` (local), `infra/deploy.env` (stack parameter
`BedrockModelId`) and the smoke test.

## 4. Bedrock smoke test

**Script and offline test [verified locally]**; the live call **[not verified]**.

One Converse call with a forced tool that must answer `{"ok": true}`. Run it before any pipeline work:

```bash
cd backend
python -m pip install boto3            # or use the backend dev venv (requirements-dev.txt)
python -m scripts.bedrock_smoke --profile edurism --region eu-central-1 --model-id <eu.profile-id>
cd ..
```

It also reads `BEDROCK_MODEL_ID`, `AWS_REGION` and `AWS_PROFILE` from the environment.
Success prints `Bedrock smoke test OK {...latency_ms, input_tokens, output_tokens}`; exit code 0.

| Message | Meaning / fix |
|---|---|
| `No AWS credentials found` / `profile ... not found` (exit 2) | Step 2 |
| `Wrong region` (exit 2) | An `eu.` profile needs an `eu-` region: `--region eu-central-1` |
| `AccessDeniedException` (exit 1) | Model access not enabled (step 3), or the credentials lack `bedrock:InvokeModel` |
| `ValidationException` / `ResourceNotFoundException` (exit 1) | Wrong model ID: copy the `eu.` ID again |
| `ExpiredTokenException` (exit 1) | Fresh temporary credentials (step 2) |

The offline test (stubbed client, no network) runs with the backend suite:
`cd backend && python -m pytest tests/test_infra_bedrock_smoke.py`.

## 5. Build the backend package

**[verified locally]** for the no-Docker path (see "What was checked" below); `--use-container` **[not verified]**.

```bash
infra/build.sh                    # default, no Docker: pip downloads Linux wheels
infra/build.sh --use-container    # alternative: `sam build --use-container` (Docker running)
```

What it does:

1. Copies `content/content.json` → `backend/app/_content/content.json` (gitignored). Fails if the content is missing.
2. Records the git commit as `GIT_SHA` (`infra/.build/git_sha`, `-dirty` if there are uncommitted changes);
   `deploy.sh` passes it to the stack and `GET /health` returns it as `version`.
3. Stages `backend/app/` into `infra/.build/api/`.
4. Installs **only `backend/requirements.txt`** (fastapi, mangum, pydantic, pydantic-settings, boto3) as **Linux**
   wheels. sympy and jsonschema are pipeline-only and never go into the Lambda (the script refuses if they do).
   Without Docker it runs
   `pip install -r backend/requirements.txt --platform manylinux2014_x86_64 --implementation cp --python-version 3.11 --only-binary=:all: -t infra/.build/api`
   and checks that the Linux `pydantic_core` binary is there (a Windows wheel would crash the Lambda on import).
   With `--use-container`, `sam build --use-container` does the pip install inside the official SAM Python 3.11
   build image instead (output in `infra/.aws-sam/build/`).
5. Writes the mode (`wheels` / `container`) to `infra/.build/mode` so `deploy.sh` deploys the right template.

> **Why the default mode does not call `sam build`.** SAM's Python build copies the code directory with `*.so`
> excluded (aws-lambda-builders `EXCLUDED_FILES`), so it silently strips the Linux `pydantic_core` binary from
> pre-installed wheels and the Lambda would crash on import. Seen locally with SAM CLI 1.174.1. The staged
> `infra/.build/api/` already is the complete package, so `deploy.sh` deploys `infra/template.yaml` directly
> (`CodeUri: .build/api/`) and `sam deploy` zips that directory as is. No Python 3.11 is needed on your machine.

**What was checked locally (no AWS):**
- `infra/build.sh` (default mode) on Windows 11 / Git Bash with Python 3.12: builds a 40 MB package with the
  Linux `pydantic_core` binary; fails clearly when `content/content.json` is missing.
- The staged package was run in the official **`public.ecr.aws/lambda/python:3.11`** image (no network):
  through the Lambda runtime interface emulator with handler `app.main.handler`, `GET /health` → 200 with the
  `GIT_SHA`; directly, `POST /translate` (`frac_add_1`, `de`) → 200 from the packaged content, bad `lang` → 400.
- `cfn-lint infra/template.yaml` and `sam validate --lint` are clean; the SAM transform was run offline to check the
  generated IAM role, the conditional role (`LambdaRoleArn`), CORS and stage throttling.
- `infra/deploy.sh` was run against a fake `sam` to check the exact `sam deploy` arguments and the `ApiUrl` parsing.
  SAM's parameter parser accepts every value it passes (including an empty `LambdaRoleArn`).

`infra/build.sh --use-container` was not run to completion here (the SAM build image download was too slow);
it is the standard `sam build --use-container` flow, so treat it as **[not verified]** and prefer the default mode.

## 6. Deploy the backend

**[not verified]**

```bash
cp infra/deploy.env.example infra/deploy.env
#   edit infra/deploy.env: BEDROCK_MODEL_ID=eu....  (the rest has sensible defaults)
infra/deploy.sh
```

`deploy.sh` runs `sam deploy` for stack **`edurism-api`** in `eu-central-1` with every parameter passed explicitly
(`BedrockModelId`, `AllowedOrigins`, `GitSha`, `LambdaRoleArn`, `ReservedConcurrency`), creates the SAM artifact
bucket on first use (`--resolve-s3`), then prints **`ApiUrl`** and calls `/health`.
Pass extra `sam deploy` flags at the end, e.g. `infra/deploy.sh --confirm-changeset` to review changes first.

Every later deploy is the same two commands: `infra/build.sh && infra/deploy.sh`.

> **Why no `sam deploy --guided` / `samconfig.toml`?** `sam deploy --guided` works too (it saves a
> `samconfig.toml`, which is gitignored because it holds account-specific values). But `--parameter-overrides`
> on a later `sam deploy` *replaces* the saved overrides, so passing the new git SHA would silently drop the model
> ID. `deploy.sh` avoids that by always passing all parameters. If you prefer guided anyway:
> `cd infra && sam deploy --guided --profile edurism --template-file template.yaml`
> (after the default `infra/build.sh`; use `.aws-sam/build/template.yaml` after `--use-container`;
> stack `edurism-api`, region `eu-central-1`, allow IAM role creation, `GitSha` = contents of `infra/.build/git_sha`,
> save the config), then `sam deploy` from `infra/`.

### 6.1 Check it

```bash
API=https://<api-id>.execute-api.eu-central-1.amazonaws.com     # printed by deploy.sh
curl -sS "$API/health"
#   {"status":"ok","version":"<git sha>"}
curl -sS -X POST "$API/translate" -H "content-type: application/json" \
  -d '{"question_id":"frac_add_1","lang":"de"}'
#   200 with the German text (prepared language, answered from content.json, no Bedrock call)
curl -sS -i -X OPTIONS "$API/translate" -H "origin: http://localhost:5173" \
  -H "access-control-request-method: POST" -H "access-control-request-headers: content-type"
#   204/200 with access-control-allow-origin: http://localhost:5173  (CORS preflight from API Gateway)
```

Logs: `cd infra && sam logs --stack-name edurism-api --name ApiFunction --tail --profile edurism --region eu-central-1`.

### 6.2 Pre-made Lambda role (only if `iam:CreateRole` is blocked)

Ask Reply for a role with **trust** `lambda.amazonaws.com` and these permissions, then set
`LAMBDA_ROLE_ARN=arn:aws:iam::<account>:role/<name>` in `infra/deploy.env` and run `infra/deploy.sh` again
(delete a `ROLLBACK_COMPLETE` stack first: `sam delete --stack-name edurism-api --profile edurism --region eu-central-1`).

- AWS managed policy `service-role/AWSLambdaBasicExecutionRole` (CloudWatch Logs).
- DynamoDB `GetItem, PutItem, UpdateItem, DeleteItem, Query, Scan, BatchGetItem, BatchWriteItem, DescribeTable,
  ConditionCheckItem` on `arn:aws:dynamodb:eu-central-1:<account>:table/edurism-api-TranslationsTable-*`.
- `bedrock:InvokeModel` on `arn:aws:bedrock:eu-central-1:<account>:inference-profile/<eu.profile-id>` and on
  `arn:aws:bedrock:eu-*::foundation-model/<profile-id-without-eu.>`.

With a pre-made role the stack creates no IAM resources; everything else is unchanged.

### 6.3 Known deploy errors

| Error | Fix |
|---|---|
| `Specified ReservedConcurrentExecutions ... decreases account's UnreservedConcurrentExecution below its minimum` | New accounts have a low concurrency quota. Set `RESERVED_CONCURRENCY=0` (no reservation; API throttling still caps load) |
| `not authorized to perform: iam:CreateRole` | 6.2 |
| `Parameter BedrockModelId failed to satisfy constraint` | It must start with `eu.` (step 3) |
| `/translate` for a new language returns 503 with `AccessDeniedException` in the logs, on `foundation-model/...` | The account routes the profile to a model/region the policy doesn't cover. Check the log line's ARN against the template's `FoundationModelOnlyThroughProfile` statement |
| Stack in `ROLLBACK_COMPLETE` | `sam delete --stack-name edurism-api ...`, fix, deploy again |

## 7. Bedrock IAM, exactly

The Converse API is authorised by **`bedrock:InvokeModel`** (there is no `bedrock:Converse` IAM action;
`ConverseStream` would need `bedrock:InvokeModelWithResponseStream`, which we don't use and don't grant).
A cross-region (`eu.`) inference profile needs permission on **both** the profile and the foundation model in every
region it routes to. The stack grants:

1. `bedrock:InvokeModel` on `arn:aws:bedrock:eu-central-1:<account>:inference-profile/<BedrockModelId>`;
2. `bedrock:InvokeModel` on `arn:aws:bedrock:eu-*::foundation-model/<model id>` **only when**
   `bedrock:InferenceProfileArn` equals that profile (so the Lambda can't call the model any other way).

The foundation-model ID is derived from the parameter by removing the `eu.` prefix. This follows the AWS Bedrock
user guide, "Prerequisites for inference profiles".

## 8. Frontend on AWS Amplify Hosting

**[not verified]** `amplify.yml` and `customHttp.yml` are at the repo root.

**Preferred: Git-connected.** Console → AWS Amplify → *Create new app* → GitHub → `eduriism/edurism`, branch `main`.
Tick **"My app is a monorepo"**, app root **`frontend`**. Amplify picks up `amplify.yml`:
`npm ci` → `npm run sync-content` → `npm run build`, artifacts `frontend/dist`.
This needs the Amplify GitHub App on the org. Without org admin rights, use the manual deploy below until it's sorted.

**Manual deploy** (no GitHub app):

```bash
cd frontend && npm ci && npm run sync-content && npm run build && cd dist && zip -r ../../edurism-web.zip . && cd ../..
```

Console → Amplify → *Deploy without Git* → upload `edurism-web.zip`. (In Git Bash without `zip`, use
PowerShell: `Compress-Archive -Path frontend/dist/* -DestinationPath edurism-web.zip`.)
`customHttp.yml` only applies to Git-connected builds; for manual deploys set the headers in
*Hosting → Custom headers* (paste the `customHeaders` part).

**Environment variable:** *Hosting → Environment variables* → `VITE_API_BASE_URL` = the `ApiUrl` (no trailing slash).
Redeploy the frontend after changing it (Vite bakes it in at build time).

**SPA rewrite rule:** *Hosting → Rewrites and redirects* → *Add rewrite*. Source address:

```text
</^[^.]+$|\.(?!(css|gif|ico|jpg|js|png|txt|svg|woff|woff2|ttf|map|json)$)([^.]+$)/>
```

Target address `/index.html`, type **200 (Rewrite)**. Or paste this in the JSON editor:

```json
[{ "source": "</^[^.]+$|\\.(?!(css|gif|ico|jpg|js|png|txt|svg|woff|woff2|ttf|map|json)$)([^.]+$)/>",
   "target": "/index.html", "status": "200", "condition": null }]
```

## 9. Connect frontend and backend

**[not verified]**

1. Put the Amplify domain into `ALLOWED_ORIGINS` in `infra/deploy.env`, comma-separated, no spaces, no trailing slash:
   `ALLOWED_ORIGINS=http://localhost:5173,https://main.<appid>.amplifyapp.com`, then `infra/deploy.sh`.
2. In `customHttp.yml`, replace `API_ID` in `connect-src` with the ID from `ApiUrl`
   (`https://<API_ID>.execute-api.eu-central-1.amazonaws.com`), commit, and let Amplify rebuild.
3. Open the Amplify URL, pick an unprepared language (e.g. Ukrainian), and check the browser network tab: `/translate`
   returns 200 and the second call for the same question says `"cached": true`.

## 10. Budget alarm ($20/month)

**[not verified]** Account-level, so it's a separate tiny stack (`infra/budget.yaml`); skip it if the hackathon
credentials can't create budgets (`budgets:ModifyBudget`).

```bash
aws cloudformation deploy --profile edurism --region eu-central-1 \
  --stack-name edurism-budget --template-file infra/budget.yaml \
  --parameter-overrides NotificationEmail=<team-email> MonthlyLimitUsd=20
```

It emails at 80% and 100% of actual cost and when the forecast passes 100%. Remove with
`aws cloudformation delete-stack --stack-name edurism-budget --profile edurism --region eu-central-1`.
Cost is also capped in the stack itself: reserved concurrency 5, API throttling 10 req/s (burst 20), and the
translation cache means each (question, language) pair is paid for once.

## 11. Teardown (after the hackathon)

**[not verified]**

```bash
cd infra && sam delete --stack-name edurism-api --profile edurism --region eu-central-1 && cd ..
aws cloudformation delete-stack --stack-name edurism-budget --profile edurism --region eu-central-1
```

`sam delete` also removes the DynamoDB cache and the log group (both `DeletionPolicy: Delete`; the cache is
rebuildable). Delete the Amplify app in the console. The SAM artifact bucket
(`aws-sam-cli-managed-default-...`) is a separate stack: `sam delete` asks about it, or delete the stack
`aws-sam-cli-managed-default` (empty the bucket first).

## 12. Plan B

- **The backend can't go on Lambda** (no Lambda/CloudFormation rights, or deploy keeps failing): ship without it.
  Leave `VITE_API_BASE_URL` unset. The app runs fully in the browser for the prepared languages (de, en, tr, es);
  only on-demand translation is off, and we say so honestly in the pitch.
- **Amplify blocked:** S3 static website + CloudFront, or Vercel (`DECISIONS.md` T4). For S3 (no CloudFront) the SPA
  fallback is the bucket's error document = `index.html`.
- **Bedrock blocked in the account:** content generation runs locally from a laptop with working credentials; the
  deployed API still serves prepared languages from `content.json` and answers 503 for others (frontend falls back).
