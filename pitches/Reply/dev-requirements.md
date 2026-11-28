# Reply pitch — what the app must do

What the Reply pitch needs from the app. Most of it is already in `docs/BUILD_PLAN.md`; this is the pitch's view. Agree it with the devs together with `../IMC/dev-requirements.md`, so one build serves both.

## Must

| # | Need | Done when |
|---|---|---|
| 1 | **Video 1, the language case.** *(v2: the derivative exercise is gone; use a covered topic, e.g. conditional probability.)* The derivative exercise with **English as class language** and **Spanish** as think language: wrong in English → the same question in Spanish, right → verdict “language”, with confidence, number of questions and the words to work on (English → Spanish) → retry in English. | Same sequence 3 times out of 3 with the demo seed; readable from 5 m |
| 2 | **Video 2, the maths case.** Same exercise and languages: wrong in English, wrong in Spanish → language ruled out → root “adding fractions” → 3-step path → original exercise solved. *(v2: the root is the earlier concept the app finds; then the official standard statement and one practice question, then the retry.)* | Same sequence 3 times out of 3 |
| 3 | **English works as class language** for the derivative entry (`DECISIONS.md` L4 says it's selectable; the default demo was German). Spanish texts on that route reviewed by the Spanish speakers. | Both runs show no untranslated text |
| 4 | **A public URL** that works on a phone, for the QR on slide 7, and the app open on the laptop. | QR scanned and run on two phones |
| 5 | **Works offline once loaded**, or a list of what needs the network (the jury may ask “the night before an exam?”). | Tested with the Wi-Fi off |
| 6 | **Numbers:** benchmark re-run with the app's engine (shared with IMC); the language-model comparison (A7): accuracy, calls, tokens, p50/p95 time, cost per diagnosis, model and price date → backup B5 and `submission/LEAN_AI.md`. | Numbers in the repo; slides updated |
| 7 | **Teammate playtest recorded** in `docs/TESTING.md` (Reply Level 2). | 3–5 observations, 2 screenshots, what changed |

## Should

| # | Need | Why |
|---|---|---|
| 8 | On the video-1 route, a question whose **English wording** is the hurdle (a negation, “at most”, a condition), not the maths | Research says syntax matters more than vocabulary (L2); it makes the language verdict believable |
| 9 | **Structured-output validation tests** (missing fields, wrong types, unsupported values → rejected) documented | Level 3 evidence; backup B5 |
| 10 | Same colours as the slides: maths blue `#2F6DB0`, language orange `#C4651E` | Demo and slides read as one story |
| 11 | A screenshot of the teacher view (sample data, labelled) | Q&A on what tutors get |

## Questions for the devs

- With the demo seed, what exact sequence do videos 1 and 2 show (questions, languages, answers to click)? How many questions, what confidence?
- Which words does the verdict screen show for video 1?
- Is the parity test between the TypeScript and Python engines green? (backup B3 says so)
- What does the app store, where, and do the logs contain answers? (backup B6)
- What is deployed: Lambda, Bedrock in eu-central-1, DynamoDB cache, Amplify? Remove from B6 what isn't true. *(Answer: `eu-west-1`, frontend on S3 + CloudFront, no Amplify.)*
- Which content was really drafted by a language model (map, questions, translations)? Backup B5's “Done by” column must match. *(Answer, v2: translations only. The map is the Math Coherence Map; the questions come from openly licensed sources.)*
- When will the A7 numbers be ready, and with which model?

## Reminder

The product UI must not hard-code event or charity names.
