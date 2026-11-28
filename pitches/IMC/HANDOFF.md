# IMC pitch — handoff: how we got here

Everything a new person (or a new Claude Code session) needs to know about how the IMC pitch was built, and why it looks the way it does. Read `README.md` first for what is in the folder; this file is the story and the reasoning behind it.

## 1. The challenge

- **IMC Charity Challenge**, hackaTUM 2026: “Use technology to create positive social impact”. Same project also goes to Reply’s “AI on Campus” challenge, as a 100% separate pitch (confirmed with the organisers).
- **Format** (asked at the IMC booth): 3 minutes with a demo, then 2 minutes of Q&A. No preference for slides or format.
- **Criteria**, each scored 1–10: technical solution, impact (reach + depth), presentation.
- **Eligible beneficiaries:** non-profits with public-benefit status (Dutch ANBI or equivalent), apolitical, working on youth, education, inclusion or opportunity.
- **IMC sponsors** (their challenge slides): IMC Weekendschool, Codam, The Bridge Learning Interventions, Stichting Prisma, Bon Timoun; IMC also supports Room to Read.
- IMC staff told us Weekendschool would fit and that they have close contact with it.

## 2. The product, in one paragraph

Edurism finds where a pupil’s maths broke and whether language is in the way. Each hypothesis is a pair (root concept on a prerequisite map, or none) × (language barrier yes/no). Every answer updates a Bayesian posterior with a noisy answer model (slip, guess, and lower comprehension in the class language under a barrier). The next question is the one with the highest expected information gain; for non-native pupils the language check comes first (the same item in the pupil’s language). It stops at 90% confidence or 12 questions, then gives the shortest repair path from the root to the target. No AI calls during a session; AI is used only ahead of time to translate items (cached). The engine and app live in this repo; the reference engine and benchmark are in `evidence/benchmark/`.

## 3. Choosing the charity (the research)

We searched for a real, stated problem that Edurism solves at an IMC-sponsored charity.

**Weekendschool: rejected as the main case.**
- Its core programme is motivation and careers (architecture, astronomy, …), deliberately not maths or language tutoring.
- Its newcomer programme was stopped in September 2024 (strategy and money), according to its own board report.
- It never states a need for diagnosis. Forcing it in would look fake. If asked, we answer that its pupils face the same gap but its programme isn’t maths tutoring (`qa.md`, question 5).

**The Bridge: chosen as the main case.** It does exactly what Edurism supports, and documents the problem itself:
- Maths tutoring, 1 tutor for 2 pupils, for pupils behind the 1F level (B1).
- Says Dutch maths education is “talig” (language-heavy), so it works on language too (B2), and runs a word-problem day (B3).
- The trial of its programme measured maths with and without words, because the researchers expected language to be an obstacle; the sample included recent immigrants with very little Dutch (B4). Gains: 0.72 SD without words, 0.44 with word problems (B5).
- Tutors need no teaching degree; 48 hours of training (B9). Over 300 pupils a year, goal 1,500 in 2029; €4,450 per pupil; no structural government funding (B10, B11).
- We found nothing public on how tutors decide where each pupil starts. That is an open question, not a claim.

**Bon Timoun: one sentence, for reach.** Dutch foundation supporting three primary schools in Port-au-Prince, about 730 children; lessons in Creole and French (C1–C3). Nationally 95% of Haitians are fluent only in Creole and exams are mostly in French (H3). But it never mentions maths diagnosis, its priority is safety and meals amid gang violence, and we know nothing about pupils’ devices. So: one sentence, no violence figures, and an honest Q&A answer.

**Verification.** On 28 Nov 2026 we opened and checked, word for word, every page behind the claims marked ✓ in `edurism_imc_sources.md`. Claims without ✓ come from search-engine extracts that agreed. Keep that discipline: a new fact goes into the sources file first.

## 4. Designing the pitch

What the pitch must achieve: win, and make IMC want to talk to us (hiring and an intro to The Bridge). The judges are engineers and traders at a quantitative firm, so the probabilistic engine is shown, not hidden.

Decisions, with the reasons:
1. **Open with the jury as the pupil.** A maths question in Turkish they can’t read, then the same in English. They feel the barrier; then we flip it to a pupil from Turkey in a Dutch classroom. A Dutch→Turkish version would be more realistic but the jury couldn’t read the “easy” version.
2. **Two pupils in the demo, as videos.** The language case and the maths case, so it’s clear this isn’t just a translate button. Both are silent pre-recorded videos on slides 2 and 4 that the presenter talks over: a live demo didn’t fit in 3 minutes (decided 28 Nov, 17:39). The app stays open for the jury to try after.
3. **Eight slides with the two videos inside**, one idea per slide; slide 9 is team-only.
4. **The Bridge as the case, Bon Timoun as one sentence of reach, no Weekendschool.**
5. **Close with next steps and an ask** for an intro to The Bridge.
6. **Rejected:** a trader joke about information gain (“the trade that tells you most about the price”): forced. Don’t bring it back.

The structure and timings are in `README.md`; the speech is in `script.md`.

## 5. How the slides were made

- Built as a Claude Slides artifact (HTML/CSS on a 1920×1080 canvas). Source in `slides/source/project/`.
- Look: Domine (headings) + Nunito Sans (text); ink, paper, and one rule everywhere: **blue = maths, orange = language**. The blue/orange pair was checked for colour-blind separation and contrast.
- **28 Nov, evening:** the colours moved to the app's brand palette (`branding/README.md`): navy ink, Cloud White paper, maths = navy (lime on dark), language = coral, close on Harbor. Typefaces unchanged.
- Charts are plain bars with values in ink and direct labels; colour never carries meaning alone.
- `slides/IMC-pitch-deck.pdf` and `slides/png/` are rendered from the source with `slides/source/export.js` (tested: it reproduces the files exactly).
- `slides/IMC-pitch-deck.pptx` is an editable PowerPoint built to match, with native charts and the script in the speaker notes. **To present with it, install Domine and Nunito Sans** (free, Google Fonts) on the presenting laptop, or PowerPoint substitutes other fonts. It opens in Keynote, Google Slides and Canva too.

**Which file to present:** the PowerPoint (or the Slides artifact). The PDF is the backup.

**Keeping things in sync:** the slide text lives in four places: the HTML source, the PowerPoint, `slides.md` and the speaker notes / `script.md`. Change them together, or pick one as the source of truth and regenerate the others. The PowerPoint was generated by a pptxgenjs script; ask Claude to rebuild it from `slides/source/` after big changes.

## 6. The benchmark

- `evidence/benchmark/` holds the reference engine, the simulated learners and the four strategies. It was run once early in the hackathon: 82.2% full diagnosis correct with 10.6 questions vs 81.6% asking all 32; 0% vs 100% of language-only learners labelled “bad at maths”.
- **The team must re-run it with the engine the app ships** and update slide 6 and the script if numbers change.
- Limits to admit: simulated learners; the language-only group is small; with two gaps at once, asking everything wins (77.3% vs 71.2%); the map goes up to a university target, not The Bridge’s 1F level.

## 7. The demo

- **The start flow (28 Nov, evening, final):** the frontend (`feat/frontend-redesign`) lets the learner type the problem they’re stuck on; `POST /intake` maps it to a starting exercise (one AI call, before the diagnosis), with the example exercises as fallback. The engine runs the diagnosis with no AI calls.
- Pupil 1 (language): Turkish class language, English as the pupil’s language; the garden demo card in Turkish, answer 26; Turkish word problems wrong, the same problems in English right; verdict “it’s the language”, 94%, 7 questions, with the words to work on.
- Pupil 2 (maths): starts from an adding-fractions exercise (needs a new entry in the content); root adding fractions, 95%, 6 questions. The path back must stop at adding fractions (not the quotient rule).
- Routes and the answers to type are in `demo-videos.md`, checked against the shipped engine on 28 Nov. Re-check them after the content freeze.
- What the app must do: `dev-requirements.md`. What to record: `demo-videos.md`. How it runs on stage and plan B: `demo-runsheet.md`.

## 8. Still open

See the checklist in `README.md`: team names, real demo numbers, dev requirements, the benchmark re-run, the two demo videos, roles and rehearsal.
