# What to re-run once everything is in

Run this top to bottom **once the frontend, the question bank and the backend are merged on `main`**, and before recording the demo videos. Every step says who runs it. Code freeze: Sun 29 Nov, 03:00 (`docs/FREEZE.md`); submission 06:00.

**Who:** **FE** = frontend teammate · **BE** = question bank + backend teammate · **Pitch** = Daniel (with Claude).

**Order matters:** content (1) → app checks (2–3) → deploy (4) → pitch numbers (5–7) → videos (8) → decks (9) → submission (10). If the content changes again after step 5, go back to step 5.

---

## 1. Content is final (BE)

From `backend/`:

```bash
python -m pipeline.validate ../content/content.json     # must pass: schema, ids, no cycles, answers, same numbers in every language
python -c "import json;c=json.load(open('../content/content.json'));print(len(c['concepts']),'concepts',len(c['questions']),'questions',len(c['repairs']),'repair paths')"
```

- [ ] Validator green. Write down the three counts (needed in step 7).
- [ ] A starting exercise for **adding fractions** exists (concept `frac_add`, text in English and Turkish, `answer` 7/12, `attempt` 2/7): `/intake` needs it for IMC video 2.
- [ ] The 8 Bedrock-generated questions (`*_g*`) removed, if that's the decision (checked: no demo route changes).
- [ ] `content/SOURCES.md` says where the map and the questions come from (Coherence Map, licences), and who wrote the seed questions.
- [ ] Questions on the demo routes have key terms. At minimum: `deriv_quotient_1` has `suppose` (en “Suppose”, es “Supongamos”, de “Es gilt”, tr “olsun”), or the words screen in Reply video 1 stays empty.
- [ ] New repair exercises use **new** question ids. Turning an existing question into a repair exercise removes it from the diagnosis and changes the demo routes.
- [ ] Say “content frozen” in the team chat. From here on, any content change means redoing steps 5–8.

## 2. Backend checks (BE)

From `backend/` (the parity test needs the frontend's `node_modules`: run `npm ci` in `frontend/` first):

```bash
ruff check . ../infra/smoke.py ../infra/deploy.py
pytest                                                   # 0 failed; parity must run, not skip
python -m benchmark.benchmark                            # rewrites benchmark/results/engine.json for the new content
```

- [ ] ruff clean, pytest green, **parity ran** (TS and Python engines identical on the new content).
- [ ] `POST /intake` deployed, with tests (stubbed Bedrock): a known exercise returns its `entry_id`; an unknown id from the model is rejected; `no_topic` and `too_vague` return `422`; malformed model output handled.
- [ ] `/intake` never logs the request body (the pitches say so).
- [ ] Optional, costs about USD 0.03: re-run the LLM baseline on the new content. **Pass the region**, its default is wrong:
  `python -m benchmark.llm_baseline --region eu-west-1 --model-id eu.anthropic.claude-haiku-5-5`
  If it's not re-run, the pitches keep the 28 Nov numbers, labelled as measured on the 68-question bank.

## 3. Frontend checks (FE)

From `frontend/` (Node >= 22.12):

```bash
npm ci
npm run lint && npm run typecheck && npm test && npm run build
```

The deployed build needs `VITE_INTAKE_ENABLED=1` as well as `VITE_API_BASE_URL`: `infra/deploy.py web` sets only the API URL today, so add the flag there (or remove the flag from the frontend, as its TODO says).

Then by hand, in a private window, against the local or deployed build:

- [ ] `/start` → `/intake`: the typed Turkish garden exercise → the garden exercise; the cake fraction problem → the new adding-fractions exercise; the derivative exercise → Leo's derivative; a programming exercise → the “couldn't find a topic” message.
- [ ] Fallback: with the API off, the built-in examples still run end to end.
- [ ] Retry graded with the exercise's own answer: garden `40` and derivative `13/36` say “solved”.
- [ ] Repair path for a fraction exercise stops at adding fractions (no algebraic fractions, no quotient rule).
- [ ] Words screen shows “Suppose → Supongamos” at the end of Reply video 1's route.
- [ ] Interface language when thinking in Spanish: decided (Spanish, or kept in English for the recording).

## 4. Deploy and smoke (BE)

Follow `docs/FREEZE.md` sections 3–5. In short, from the repo root on a clean `main`:

```bash
python infra/deploy.py all
python infra/smoke.py --expect-sha "$(git rev-parse HEAD)"
python infra/smoke.py --skip-checks --warm uk,ar --passes 2      # more questions = more requests; pass 2 must be all cached
```

- [ ] `smoke: OK`, `/health` reports the deployed commit.
- [ ] The live URL works on a phone (it goes on the QR on Reply slide 7): https://d2h3fdsl95u9lj.cloudfront.net

## 5. Re-check the demo routes (Pitch, 1 minute)

```bash
python3 -B pitches/tools/check_video_routes.py
```

- [ ] It ends with “4 of 4 routes match the pitch” and prints no “WARNING … no words”.
- [ ] If a route changed: copy its new table into `IMC/demo-videos.md` or `Reply/demo-videos.md`, and update the numbers (questions, %) in `script.md`, the slide notes (`slides/source/project/slides/demo-*.html`) and the cue cards.

## 6. Re-run the slide 6 benchmark (Pitch, 20 seconds)

```bash
python3 -B pitches/IMC/evidence/benchmark_app/benchmark_app.py
```

- [ ] Update slide 6 in both decks and backup B4 in Reply, with the wording proposed in `IMC/evidence/benchmark_app/README.md` (the “Edurism: 0%” becomes about 1 in 10). Files with the old prototype numbers (82.2 / 81.6 / 62.3 / 39.2 / 10.6 / 15.4 / “none”):
  - IMC: `slides/source/project/slides/proof.html`, `slides/source/build-pptx.js`, `slides.md`, `script.md` (1:55 block), `qa.md` (6), `dev-requirements.md` (8), `evidence/benchmark/README.md`
  - Reply: `slides/source/project/slides/proof.html`, `backup-benchmark.html`, `slides/source/build-pptx.js`, `slides.md`, `script.md` (2:00 block), `qa.md` (11), `run-of-show.html`, `submission/ABOUT.md`

## 7. Bank size and research (Pitch)

- [ ] Replace “21 concepts, 68 questions (60 by the team, 8 by Bedrock)” with the counts from step 1 in: `IMC/qa.md` (8, 12), `IMC/dev-requirements.md`, `IMC/slides/source/project/slides/how.html` (notes), `Reply/qa.md` (19), `Reply/dev-requirements.md`, `Reply/slides/source/project/slides/backup-lean-ai.html` (table and notes) and its row in `build-pptx.js`, `Reply/submission/LEAN_AI.md`, `ABOUT.md`, `ARCHITECTURE.md`, `DEMO_GUIDE.md`.
- [ ] Papers from BE's research agent: fill section Q of `IMC/edurism_imc_sources.md` and `Reply/edurism_reply_sources.md` first (claim, link, ✓ once opened), then the “Where do the questions come from?” answers (`IMC/qa.md` 11b, `Reply/qa.md` 18b).
- [ ] If the step 2 LLM baseline was re-run: update backup B5, `submission/LEAN_AI.md` and `IMC/qa.md` (7).

## 8. Record the four videos (Pitch + whoever drives the laptop)

**Follow `pitches/VIDEO_RECORDING.md`**: one page with the settings, the length and second-by-second timing of each video, and what to do if something differs.

Only after step 5 is green, on the deployed URL with `?demo=1`, in a private window.

- [ ] IMC 1 and IMC 2 (`IMC/demo-videos.md`). The Turkish cake problem checked by a native speaker first.
- [ ] Reply 1 and Reply 2 (`Reply/demo-videos.md`). The Spanish of every question read by a Spanish speaker first.
- [ ] The numbers on screen match the scripts; if not, the scripts change to what the video shows.
- [ ] MP4s on the laptop, a USB stick and a phone; not in git.

## 9. Rebuild the decks (Pitch, needs Node)

```bash
cd pitches/IMC/slides/source && node export.js                    # PDF + PNGs; PowerPoint: see slides/source/README.md
cd pitches/Reply/slides/source && node export.js && node build-pptx.js project ../Reply-pitch-deck.pptx ../videos && zip -dq ../Reply-pitch-deck.pptx '*/'
```

- [ ] Check the changed slides by eye: IMC 5 and 6; Reply 5, 6, 7, B4, B5 (now six table rows) and B6. No text under 24 px.
- [ ] Videos inside both PowerPoints, playing in presentation mode without internet.
- [ ] The Claude Slides artifacts are separate copies: update them or stop using them.

## 10. Submission and the rest (all)

- [ ] Teammate playtest with the new protocol (`Reply/TESTING.md`), copied to `docs/TESTING.md` with real results and two screenshots.
- [ ] Fill the remaining `[…]` in `Reply/submission/`: the `/intake` prompt path, its tokens and latency (Lambda logs), who wrote the questions, and screenshots.
- [ ] Repo README “What is live vs. mocked”: add `/start` and `/intake`; fill “Status at the freeze” and the live URL (`docs/FREEZE.md` section 3).
- [ ] Update `docs/DECISIONS.md` and `CLAUDE.md`: record the `/intake` contract, P6 (landing + `/start` instead of onboarding), and that `/intake` is now a learner-triggered AI call besides `/translate`.
- [ ] Rehearse both pitches to time, twice in a row each (`*/rehearsal-checklist.md`).
