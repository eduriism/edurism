# IMC pitch — what the app must do

What the IMC demo needs from the app. The demo is recorded as two videos (`demo-videos.md`), so these flows must work reliably for recording, and the app must be ready on the laptop for the jury to try after the pitch. Agreed together with the Reply pitch’s needs, so one build serves both.

**The flow both pitches now describe** (frontend branch `feat/frontend-redesign`): landing → `/start`, the learner types the problem they’re stuck on, any language, plus their two languages → `POST /intake` reads it **once** and returns the starting exercise (an `entry_id` that exists in `content.json`), or `422 no_topic` / `too_vague`; any other failure falls back to the example exercises → the probabilistic engine runs the diagnosis in the browser, **with no AI calls** → result, path back or blocking words, retry.

## Must

| # | Need | Done when |
|---|---|---|
| 1 | **`POST /intake` live** (backend), output validated in code (the `entry_id` must exist), request body never logged; the frontend built with `VITE_INTAKE_ENABLED=1`. | The typed Turkish garden exercise returns `entry_rectangle` |
| 2 | **A starting exercise for adding fractions** in the content (concept `frac_add`, text in English and Turkish, `answer` 7/12, `attempt` 2/7), so `/intake` has somewhere to land for Pupil 2. | The typed cake problem returns it |
| 3 | **No topic, said honestly; fallback works.** `422 no_topic` for an exercise outside the map; with the API off, the example exercises still run end to end. | Tested both |
| 4 | **Pupil 1 route** (class Turkish, thinks in English): the sequence in `demo-videos.md`, verdict “it’s the language”, 94%, 7 questions, words uzunluk / genişlik / alan / çevre with English. | Same sequence 3 times out of 3 with `?demo=1` |
| 5 | **Pupil 2 route** (cake problem): root adding fractions, 95%, 6 questions, map of four concepts, and a repair path that **stops at adding fractions** (no algebraic fractions, no quotient rule for this pupil). | Same sequence 3 times out of 3 |
| 6 | **Retry is graded right.** The built-in examples are graded with their own answer (garden 40, Leo 13/36), not with another question’s. For a pasted exercise, say what the retry shows. | Typing 40 on the garden retry says “solved” |
| 7 | **Content frozen before recording**, and the two routes re-checked after the last change. | Routes match `demo-videos.md` |
| 8 | **Benchmark numbers from the shipped engine.** The slides say 82.2% / 81.6% / 62.3% / 39.2% full diagnosis correct, 10.6 / 32 / 8.8 / 6.7 questions, and 100% vs 0% language-only learners labelled “bad at maths”. These come from the prototype engine in `evidence/benchmark/`. | Re-run with the app’s engine, or the slide changes |

## Should

| # | Need | Why |
|---|---|---|
| 9 | A **tutor view**: one screen per pupil with where it broke, whether it’s the language and where to start | The impact slide promises exactly this (today: a simulated class, labelled “Sample data”) |
| 10 | **Same palette as the slides:** both now use `branding/README.md` (navy, lime for the found node, coral for the language question); the redesigned frontend already does | The demo and the slides read as one story |
| 11 | The pasted text is **not stored and not logged** | Q&A on data about minors |

## Could

| # | Need | Why |
|---|---|---|
| 12 | **Dutch as class language** for a variant closer to The Bridge | For Q&A, or a later version of the demo |
| 13 | A **no-text version** of questions (the same sum without words) | It’s a next step in the pitch; not needed for the demo |
| 14 | A **percentages** topic on the map | 1F level, mostly word problems; for the jury trying it live |

## Answered on 28 Nov (from the repo)

- Stored about a pupil: nothing on a server. No accounts, no names; the session lives in the browser tab. The server caches translations only (question id, language, text).
- Size: 21 concepts (fractions to derivatives), 68 questions, in German, English, Turkish and Spanish.
- Review: every text is still machine-made (`translation_status: machine`); nobody has reviewed the Turkish yet.
- Still to confirm: that `/intake` never logs the typed text, and what works without the network (the pages load lazily and there is no offline cache yet).

## Reminder

The product UI should not hard-code charity or event names. The Bridge appears only in the pitch.
