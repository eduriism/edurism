# Reply pitch — what the app must do

What the Reply pitch needs from the app. Agree it with the devs together with `../IMC/dev-requirements.md`, so one build serves both.

**The flow both pitches now describe** (frontend `feat/frontend-redesign`): landing → `/start`, the student types the problem they're stuck on, any language, plus their two languages → `POST /intake` reads it **once** and returns a starting exercise (`entry_id` that exists in `content.json`), or `422 no_topic` / `too_vague`; any other failure falls back to the example exercises → the probabilistic engine runs the diagnosis in the browser, **with no AI calls** → result, path back or blocking words, retry.

## Must

| # | Need | Done when |
|---|---|---|
| 1 | **`POST /intake` live** (backend), its output validated in code (the `entry_id` must exist), request body never logged; the frontend built with `VITE_INTAKE_ENABLED=1`. | The typed derivative exercise in `demo-videos.md` returns `entry_derivative` |
| 2 | **No topic, said honestly; fallback works.** `422 no_topic` for an exercise outside the map; with the API off, the example exercises still run. | A programming exercise gives the “no topic” message; the examples run offline from the API |
| 3 | **Video 1 route** (class English, thinks in Spanish): the 11 questions in `demo-videos.md`, verdict “language”, 92%, and the word **Suppose → Supongamos** on the words screen (key term `suppose` added to question `deriv_quotient_1`). | Same sequence 3 times out of 3 with `?demo=1` |
| 4 | **Video 2 route:** the 8 questions in `demo-videos.md`, root adding fractions, 95%, 3-step path, then the retry **graded with 13/36** (today it is graded with −5). | Same sequence 3 times out of 3; 13/36 says “solved” |
| 5 | **Content frozen before recording**, and both routes re-checked after the last change. | Routes match `demo-videos.md` |
| 6 | **A public URL** for the QR on slide 7, working on a phone. Live today per `docs/DEPLOY.md`: https://d2h3fdsl95u9lj.cloudfront.net | QR scanned and run on two phones |
| 7 | **Teammate playtest recorded** in `docs/TESTING.md` (Reply Level 2). | 3–5 observations, 2 screenshots, what changed |
| 8 | **Benchmark numbers from the app's engine** for slide 6 and backup B4 (today they come from the prototype engine in `../IMC/evidence/benchmark/`). | Re-run, or the slide wording changes |

## Should

| # | Need | Why |
|---|---|---|
| 9 | Keep the **interface in English** while the student thinks in Spanish (for the recording), or accept a Spanish interface | Picking Spanish switches the whole interface today; the jury reads English |
| 10 | The typed text is **not stored and not logged** by `/intake` | Backup B6 and Q&A say so |
| 11 | **Tests for `/intake`**: unknown `entry_id`, malformed model output, `no_topic` / `too_vague` → rejected or handled; no network in tests | Level 3 evidence (structured outputs); backup B5 |
| 12 | Same palette as the slides: both now use `branding/README.md` (navy, lime, coral); the redesigned frontend already does | Demo and slides read as one story |
| 13 | A screenshot of the teacher view (sample data, labelled) | Q&A on what tutors get |

## Answered on 28 Nov (from the repo)

- Deployed: S3 + CloudFront (web) and Lambda + HTTP API + DynamoDB (API), all in **eu-west-1 (Ireland)**, Bedrock through the EU inference profile `eu.anthropic.claude-haiku-5-5`. Not Frankfurt, not Amplify.
- Parity: a Python–TypeScript parity test exists on 20 fixed cases (`backend/tests/test_parity.py`); confirm it ran green on the final build.
- Made by a model in this build: 8 of 68 questions (being removed) and all translations. The 60 seed questions were added by the team, probably drafted with AI assistance (confirm with Aditya). Nothing is human-reviewed yet (`translation_status: machine` everywhere).
- Language-model comparison (A7): done, `backend/benchmark/results/comparison.md`; now on backup B5 and in `submission/LEAN_AI.md`.
- Stored: no accounts, no names; the session lives in the browser tab. The server caches translations only.

## Reminder

The product UI must not hard-code event or charity names.
