# Deploying Edurism on AWS

Edurism runs in the event AWS account in **`eu-west-1`**. Every resource is named **`team14-edurism-*`**.
The account denies CloudFormation (and Amplify, Budgets, Service Quotas, Cost Explorer), so SAM,
`infra/deploy.sh` and `infra/budget.yaml` can't be used there. **`infra/deploy.py`** creates the same resources
as `infra/template.yaml` directly with boto3, finds each one by name before creating it, and updates it in place
on every rerun.

The frontend works without the backend (prepared languages, the diagnosis and both outcomes all run in the
browser). If the API breaks, the demo still runs; only on-demand translation of new languages stops.

> **Verification status.** Everything in sections 0-7 was run for real against the event account
> (Windows 11, Git Bash and PowerShell) on 2026-11-28. Section 9 (SAM) is still the unverified path for accounts
> that allow CloudFormation.

**Live deployment (see `infra/.build/outputs.json`; rerun `python infra/deploy.py outputs` to refresh it):**

| | |
|---|---|
| Web app | https://d2h3fdsl95u9lj.cloudfront.net (CloudFront `E3UGOXOYROQ8QA`) |
| API | https://sfl0vm03ac.execute-api.eu-west-1.amazonaws.com (HTTP API `sfl0vm03ac`) |

---

## 0. The short version

Run these from the repo root on a clean, committed tree. `deploy.py` refuses uncommitted changes, because
`GET /health` must report the exact commit that is live.

```bash
# Git Bash
PY=backend/.venv/Scripts/python                      # any Python 3.11+ with boto3 (Linux/macOS: backend/.venv/bin/python)
export NODE_DIR="$LOCALAPPDATA/Temp/node22/node-v22.23.5-win-x64"   # only if `node --version` < 20.19 (section 2)
$PY infra/deploy.py all                              # api, then web; prints the URLs and smoke results
```

```powershell
# PowerShell
$env:NODE_DIR = "$env:LOCALAPPDATA\Temp\node22\node-v22.23.5-win-x64"   # only if node is too old (section 2)
backend\.venv\Scripts\python infra\deploy.py all
```

| Command | What it does | Typical time |
|---|---|---|
| `deploy.py api` | build + deploy the backend, smoke the API | 2-5 min (most of it is the 20 MB upload) |
| `deploy.py web` | build the frontend, upload to S3, CloudFront, CORS wiring, smoke the site | 2 min; first time + 5-15 min for CloudFront |
| `deploy.py all` | `api` then `web` | |
| `deploy.py outputs` | look everything up again and rewrite `infra/.build/outputs.json` | seconds |

Flags: `--no-wait` (don't wait for CloudFront to reach *Deployed*; skips the web smoke), `--skip-smoke`,
`--allow-dirty` (throwaway deploy of uncommitted changes; `/health` then reports `<sha>-dirty`).

**After other branches merge into `main`:** `git checkout main && git pull`, then `deploy.py all`.
**Frontend-only change** (no backend change): `deploy.py web`. **Backend-only change:** `deploy.py api`.
An unchanged rerun uploads nothing: the Lambda zip is built reproducibly and compared with the live `CodeSha256`,
S3 objects are compared by MD5, and CloudFront is only updated (and invalidated) when something differs.
(Checked: a second `deploy.py all` on the same commit logged `code unchanged`, `configuration unchanged`,
`CORS unchanged`, `cloudfront ... configuration unchanged`, `s3 sync: 0 uploaded, 142 unchanged, 0 deleted`, and
AWS still held exactly one function, API, integration, route, stage, table, bucket, distribution and OAC.)
A new commit with no backend change only updates the Lambda's `GIT_SHA` (no upload).

## 1. Credentials and settings

Credentials live only in `~/.aws` (profile **`edurism`**, static keys). Never put them in the repo,
`infra/deploy.env` or `backend/.env`.

```bash
aws sts get-caller-identity --profile edurism      # account 310318660222
```

(On Windows the AWS CLI is `"/c/Program Files/Amazon/AWSCLIV2/aws.exe"` in Git Bash if it's not on `PATH`.)

Settings are in **`infra/deploy.env`** (gitignored; copy `infra/deploy.env.example`). Environment variables win
over the file. What `deploy.py` reads:

| Key | Value here | Meaning |
|---|---|---|
| `AWS_PROFILE` | `edurism` | profile in `~/.aws` |
| `AWS_REGION` | `eu-west-1` | the only region the account allows |
| `NAME_PREFIX` | `team14-edurism` (default) | every resource name starts with it |
| `BEDROCK_MODEL_ID` | `eu.anthropic.claude-haiku-5-5` | EU inference profile ID (must start with `eu.`) |
| `ALLOWED_ORIGINS` | `http://localhost:5173` | extra CORS origins; the CloudFront origin is added automatically |
| `RESERVED_CONCURRENCY` | `5` | Lambda cost cap (0 = don't reserve) |
| `NODE_DIR` | empty | directory with `node`/`npm` if the Node on `PATH` is too old |

`STACK_NAME`, `S3_BUCKET` and `LAMBDA_ROLE_ARN` are only for the SAM path (section 9).

## 2. Tools

- **Python 3.11+ with boto3** (the backend venv: `cd backend && python -m venv .venv && .venv/Scripts/pip install -r requirements-dev.txt`).
- **Git Bash** (`deploy.py` runs `infra/build.sh` with Git's `bash.exe`, never WSL's; override with `BASH=<path>`).
- **Node ^20.19 or >= 22.12** for the Vite build. If the system Node is older (it was 20.12 here), use a portable
  Node 22 without installing anything:

  ```bash
  # Git Bash: download, verify the checksum, unzip
  V=v22.23.5; D="$LOCALAPPDATA/Temp/node22"; mkdir -p "$D" && cd "$D"
  curl -fsSLO https://nodejs.org/dist/$V/node-$V-win-x64.zip
  curl -fsSLO https://nodejs.org/dist/$V/SHASUMS256.txt
  grep " node-$V-win-x64.zip\$" SHASUMS256.txt | sha256sum -c -      # must print: OK
  unzip -q node-$V-win-x64.zip && cd -
  export NODE_DIR="$LOCALAPPDATA/Temp/node22/node-$V-win-x64"
  ```

  `deploy.py` puts `NODE_DIR` first on `PATH` only for the frontend build and checks the version.
  `frontend/package-lock.json` was made on a Mac and lacks rolldown's Windows binary; after `npm ci`, `deploy.py`
  installs `@rolldown/binding-win32-x64-msvc@<rolldown's version>` with `--no-save` (the lockfile and
  `package.json` stay untouched).

## 3. `deploy.py api`: what it creates

1. **Package.** Runs `infra/build.sh` (Linux wheels for CPython 3.11, `content/content.json` and the pipeline
   modules it stages into `infra/.build/api/`), then zips that directory reproducibly (sorted entries, fixed
   timestamps) and refuses if the zip is >= 50 MB (Lambda direct upload limit) or the code >= 250 MB unzipped.
   Currently about 20 MB zipped, 33 MB unzipped. pip's Windows `.exe` launcher hashes are dropped from
   `*.dist-info/RECORD` while zipping (build.sh deletes `bin/` anyway), so the zip is byte-identical across builds.
2. **DynamoDB** `team14-edurism-translations`: partition key `pk` (S), on-demand, TTL on `expires_at`
   (enabled idempotently on every `deploy.py api`). The translation cache; rebuildable. Rejected translations are
   stored as short-lived markers (`status: rejected`, `expires_at` = now + 6 h), so a pair that fails the checks
   is not sent to Bedrock again for 6 hours.
3. **Log group** `/aws/lambda/team14-edurism-api`, retention 7 days. No API access logs (they would store client
   IPs; DECISIONS P9).
4. **IAM role** `team14-edurism-api-role`: trust `lambda.amazonaws.com` only, with
   `aws:SourceAccount = 310318660222`. One inline policy (`edurism-api-least-privilege`), the same scoping as
   `template.yaml`:
   - `logs:CreateLogStream`, `logs:PutLogEvents` on that log group;
   - `dynamodb:GetItem`, `dynamodb:PutItem` on that table;
   - `bedrock:InvokeModel` on `arn:aws:bedrock:eu-west-1:310318660222:inference-profile/eu.anthropic.claude-haiku-5-5`;
   - `bedrock:InvokeModel` on `arn:aws:bedrock:eu-*::foundation-model/anthropic.claude-haiku-5-5*` **only when**
     `bedrock:InferenceProfileArn` is that profile (the Converse API is authorised by `InvokeModel`; streaming
     isn't used or granted).
5. **Lambda** `team14-edurism-api`: Python 3.11, x86_64, handler `app.main.handler`, 1024 MB, timeout 29 s,
   reserved concurrency 10. Environment: `BEDROCK_MODEL_ID`, `TRANSLATIONS_TABLE`, `ALLOWED_ORIGINS`,
   `CONTENT_PATH=app/_content/content.json`, `GIT_SHA` = the full commit SHA (`git rev-parse HEAD`).
   `/docs`, `/redoc` and `/openapi.json` are only served when `GIT_SHA` is `dev` (local development).
   Code is re-uploaded only when its SHA-256 changed; configuration only when it differs.
6. **HTTP API** `team14-edurism-api` (API Gateway v2): Lambda proxy integration (payload 2.0), `$default` route
   plus a `POST /translate` route (same integration, only so it can have its own throttle), `$default` stage with
   auto-deploy and throttling **50 req/s, burst 100** (stage default) and **5 req/s, burst 10 on
   `POST /translate`**. CORS in API Gateway:
   origins = `ALLOWED_ORIGINS` + the CloudFront origin, methods GET/POST/OPTIONS, header `content-type`,
   max-age 600. The `$default` route also sends preflights (OPTIONS) to the Lambda, where FastAPI's
   CORSMiddleware answers them; API Gateway then applies its own CORS headers. Both origin lists are kept in
   sync by `deploy.py`, and browsers cache a preflight for 600 s. The Lambda permission for API Gateway is scoped to
   `arn:aws:execute-api:eu-west-1:310318660222:<api-id>/*`.
7. **Smoke:** `GET /health` → 200; `POST /translate {"question_id":"frac_add_1","lang":"de"}` → 200 (prepared
   language, no Bedrock); `POST /translate` with `lang: "uk"` is printed for information (it needs Bedrock: 200
   once the A6 code is deployed, 503 before).

## 4. `deploy.py web`: what it creates

1. **Build.** `npm ci`, then `npm run build` in `frontend/` with `VITE_API_BASE_URL=<API URL>` (the `prebuild`
   script syncs `content/` into the app).
2. **S3** `team14-edurism-web` in eu-west-1: private. Block Public Access all on, `BucketOwnerEnforced`, SSE-S3
   default encryption (set where the account allows it; otherwise the AWS defaults for new buckets, which are the
   same, are checked and reported). Bucket policy: only `s3:GetObject`, only for `cloudfront.amazonaws.com` with
   `AWS:SourceArn` = this distribution.
3. **CloudFront** (comment `team14-edurism-web`): origin access control `team14-edurism-web-oac` (SigV4),
   default root object `index.html`, **403 and 404 → `/index.html` with 200** (BrowserRouter deep links such as
   `/teacher`), managed cache policy `CachingOptimized`, managed response headers policy
   `Managed-SecurityHeadersPolicy` (HSTS, nosniff, frame-options, referrer-policy, XSS), viewer HTTPS redirect,
   HTTP/2 and HTTP/3, `PriceClass_100`.
4. **Upload** `frontend/dist/` with a Content-Type per extension (`.json` → `application/json`, `.js`, `.css`,
   `.html`, fonts, images; unknown → `application/octet-stream`). `assets/*` (hashed by Vite) get
   `Cache-Control: public, max-age=31536000, immutable`; everything else (`index.html`, `content/content.json`, …)
   `no-cache`. Objects no longer in `dist/` are deleted. Hashed assets go up before `index.html`.
   Invalidation: `/*` on the first deploy, then `/`, `/index.html` and changed non-hashed files.
5. **CORS wiring.** Adds `https://<distribution>.cloudfront.net` to the HTTP API's CORS origins and to the
   Lambda's `ALLOWED_ORIGINS` (merged with `deploy.env`; the file itself isn't changed). `deploy.py api` keeps it
   there on later runs because it looks the distribution up.
6. **Wait** until the distribution is *Deployed* (first time 5-15 min), then **smoke:** `GET /` → 200 HTML,
   `GET /some/deep/path` → 200 HTML (SPA fallback), and a CORS preflight `OPTIONS /translate` with
   `Origin: <web URL>` → `access-control-allow-origin` echoes the web URL.

`infra/.build/outputs.json` (gitignored) after each run:
`api_url`, `web_url`, `distribution_id`, `bucket`, `function`, `table`, `role`, `region`.

## 5. Smoke checks by hand

```bash
API=$(python -c "import json;print(json.load(open('infra/.build/outputs.json'))['api_url'])")
WEB=$(python -c "import json;print(json.load(open('infra/.build/outputs.json'))['web_url'])")
curl -sS "$API/health"                                   # {"status":"ok","version":"<full git sha>"}
curl -sS -X POST "$API/translate" -H "content-type: application/json" \
  -d '{"question_id":"frac_add_1","lang":"de"}'          # 200, German text, no Bedrock call
curl -sS -X POST "$API/translate" -H "content-type: application/json" \
  -d '{"question_id":"frac_add_1","lang":"uk"}'          # 200 via Bedrock (cached: true the 2nd time)
curl -sS -o /dev/null -w "%{http_code} %{content_type}\n" "$WEB/teacher"     # 200 text/html (SPA fallback)
curl -sS -i -X OPTIONS "$API/translate" -H "origin: $WEB" \
  -H "access-control-request-method: POST" -H "access-control-request-headers: content-type" \
  | grep -i access-control-allow-origin                  # echoes $WEB
```

PowerShell:

```powershell
$o = Get-Content infra\.build\outputs.json | ConvertFrom-Json
Invoke-RestMethod "$($o.api_url)/health"
Invoke-RestMethod -Method Post "$($o.api_url)/translate" -ContentType "application/json" `
  -Body '{"question_id":"frac_add_1","lang":"de"}'
(Invoke-WebRequest "$($o.web_url)/teacher" -UseBasicParsing).StatusCode
```

Logs (Git Bash needs `MSYS_NO_PATHCONV=1`, or it rewrites `/aws/...` into a Windows path):

```bash
MSYS_NO_PATHCONV=1 aws logs tail /aws/lambda/team14-edurism-api --follow --profile edurism --region eu-west-1
```

## 6. Kill switch and cost caps

Caps that are always on: reserved concurrency 10, API throttling 50 req/s (burst 100) and 5 req/s (burst 10) on
`POST /translate`, 7-day log retention, on-demand DynamoDB, PriceClass_100, `maxTokens` 1500 per call (3000 for
the one retry after a reply was cut off), at most two model calls per request and only while they fit a 25 s
deadline, and the translation cache: one entry per (id, base language). Only the base language reaches the
model and the cache (the API accepts `language[-Script][-REGION]` tags only), and a rejected pair is remembered for
6 hours, so a successful pair costs one Bedrock round ever (per source/model/`TRANSLATION_VERSION`) and a
rejected one at most one round per 6 hours: spend is bounded by 71 ids × 141 languages (about $2 at the A7
prices), plus retries of rejected pairs at most every 6 hours. AWS Budgets is denied in this account, so there is
no budget alarm (`infra/budget.yaml` can't be deployed here).

**Translation off** (keeps the API up; only stops Bedrock calls): unprepared languages answer 503 and the frontend
keeps the class language and the prepared languages; `/health` and prepared languages keep working.

```bash
backend/.venv/bin/python infra/deploy.py translate-off   # sets TRANSLATE_ENABLED=false on the Lambda
backend/.venv/bin/python infra/deploy.py translate-on    # removes it again (so does `deploy.py api`)
```

Locally: `TRANSLATE_ENABLED=false` in `backend/.env`.

**Live cache version.** The live cache's source hash includes `TRANSLATION_VERSION`
(`backend/app/live_translator.py`) and the model id. Changing either (and the first deploy of this change)
makes every stored live translation a miss: the cache refills on demand, one Bedrock round per (id, language)
on first use. Re-warm the languages you will demo (e.g. request `uk` and `ar` for the demo entry's ids once)
after such a deploy.

**Kill switch** (stops every Lambda invocation at once, so no Bedrock spend; the browser's requests fail and the
frontend quietly keeps the class language and the prepared languages):

```bash
backend/.venv/Scripts/python infra/deploy.py kill      # Windows (Git Bash or PowerShell)
backend/.venv/bin/python infra/deploy.py kill          # macOS/Linux
```

Undo: `deploy.py api` (it restores `RESERVED_CONCURRENCY`, so rerunning a deploy also turns the kill switch off).

> **Trap:** `RESERVED_CONCURRENCY=0` in `deploy.env` means **no cap at all**, not "off". Use `deploy.py kill`.
> The `aws` CLI is not on PATH on the Windows dev machine; if you need it, call
> `"/c/Program Files/Amazon/AWSCLIV2/aws.exe"` (Git Bash) or `& "C:\Program Files\Amazon\AWSCLIV2\aws.exe"` (PowerShell).

## 7. Cleanup after the event

Deletes every `team14-edurism` resource. Order matters (CloudFront must be disabled before it can be deleted, and
that takes a few minutes). Not all delete actions may be allowed for the event user; whatever is left disappears
with the event account. Git Bash (keep `MSYS_NO_PATHCONV=1` for the log group):

```bash
P="--profile edurism --region eu-west-1"
O=infra/.build/outputs.json
DIST=$(python -c "import json;print(json.load(open('$O'))['distribution_id'])")
API_ID=$(python -c "import json;print(json.load(open('$O'))['api_url'].split('//')[1].split('.')[0])")

# 1. CloudFront: disable, wait, delete; then the origin access control
aws cloudfront get-distribution-config --id $DIST $P --query DistributionConfig > dist.json
ETAG=$(aws cloudfront get-distribution-config --id $DIST $P --query ETag --output text)
python -c "import json;c=json.load(open('dist.json'));c['Enabled']=False;json.dump(c,open('dist.json','w'))"
aws cloudfront update-distribution --id $DIST --if-match $ETAG --distribution-config file://dist.json $P
aws cloudfront wait distribution-deployed --id $DIST $P
aws cloudfront delete-distribution --id $DIST --if-match \
  $(aws cloudfront get-distribution --id $DIST $P --query ETag --output text) $P
OAC=$(aws cloudfront list-origin-access-controls $P \
  --query "OriginAccessControlList.Items[?Name=='team14-edurism-web-oac'].Id" --output text)
aws cloudfront delete-origin-access-control --id $OAC --if-match \
  $(aws cloudfront get-origin-access-control --id $OAC $P --query ETag --output text) $P
rm dist.json

# 2. Web bucket (empty it first)
aws s3 rm s3://team14-edurism-web --recursive $P
aws s3api delete-bucket --bucket team14-edurism-web $P

# 3. API, Lambda, role, table, logs
aws apigatewayv2 delete-api --api-id $API_ID $P
aws lambda delete-function --function-name team14-edurism-api $P
aws iam delete-role-policy --role-name team14-edurism-api-role --policy-name edurism-api-least-privilege --profile edurism
aws iam delete-role --role-name team14-edurism-api-role --profile edurism
aws dynamodb delete-table --table-name team14-edurism-translations $P
MSYS_NO_PATHCONV=1 aws logs delete-log-group --log-group-name /aws/lambda/team14-edurism-api $P
```

Check nothing is left:

```bash
aws lambda list-functions $P --query "Functions[?starts_with(FunctionName,'team14-edurism')].FunctionName"
aws apigatewayv2 get-apis $P --query "Items[?starts_with(Name,'team14-edurism')].Name"
aws cloudfront list-distributions $P --query "DistributionList.Items[?Comment=='team14-edurism-web'].Id"
aws dynamodb list-tables $P --query "TableNames[?starts_with(@,'team14-edurism')]"
aws s3api list-buckets --query "Buckets[?starts_with(Name,'team14-edurism')].Name" --profile edurism
```

## 8. Known problems

| Symptom | Fix |
|---|---|
| `uncommitted changes to tracked files` | Commit first, or `--allow-dirty` for a throwaway deploy |
| `Node vX is too old for Vite` | Set `NODE_DIR` (section 2) |
| `Cannot find native binding` from rolldown | Delete `frontend/node_modules`, rerun `deploy.py web` (it reinstalls the binding) |
| Upload of the Lambda zip times out | The Lambda client already allows 10 min per request; on a very slow link, rerun (an unchanged zip is not re-uploaded once it is live) |
| `zip is NN MB; direct Lambda upload is limited to 50 MB` | Something big got into `backend/requirements.txt`; keep the runtime deps small |
| Web smoke: CORS preflight has no `access-control-allow-origin` | Rerun `deploy.py web` (it adds the CloudFront origin to API CORS) |
| `/translate` for a new language → 503, `AccessDeniedException` on `foundation-model/...` in the logs | The profile routed to a model/region the policy doesn't cover; compare the ARN with section 3 step 4 |
| `/translate` for a new language → 503 right after a fresh deploy | Bedrock throttling or the model not enabled; prepared languages keep working |

## 9. Alternative: SAM (accounts that allow CloudFormation)

**[not verified]** `infra/template.yaml` + `infra/build.sh` + `infra/deploy.sh` describe the same backend as a SAM
stack (same caps: 7-day logs, reserved concurrency 10, the same throttles and IAM). With CloudFormation allowed:

```bash
infra/build.sh            # or --use-container with Docker
infra/deploy.sh           # sam deploy, all parameters passed explicitly; prints ApiUrl and /health
```

Teardown: `cd infra && sam delete --stack-name <STACK_NAME> --profile <profile> --region <region>`.
The frontend can then be hosted by Amplify (`amplify.yml`, `customHttp.yml` at the repo root; SPA rewrite to
`/index.html`, `VITE_API_BASE_URL` set to the `ApiUrl`) or by `deploy.py web`. `infra/budget.yaml` adds a $20/month
budget alarm where Budgets is allowed.
