# IMC pitch — Edurism

> **v2 changes (28 Nov 2026, late).** The app's content was rebuilt: **no AI-generated maths**. All 68 previous questions were AI-written and are gone, with the old demo routes (the 7 cm / 5 cm question, adding fractions 1/3 + 1/4 = 2/7, the AI-written repair paths with worked examples). For a maths root, v2 shows the official standard statement for the gap concept, one practice question from it, then the retry of the original problem. The map now comes from an expert graph (the Math Coherence Map), every question from a cited, openly licensed source, and **AI only translates**. The app covers three topics: **conditional probability, solving linear equations, area of rectangles**, always listed; search suggests the closest one and asks to confirm, and anything else gets an honest "We don't cover this topic yet" screen. On the result map, ✓ = answered right, ✗ = answered wrong, grey = not asked, the next step is marked separately, and a language badge marks questions wrong in the class language but right in the pupil's own.
> - **Text updated:** `script.md` and `demo-videos.md` (the demo answers and the Pupil 2 root are now placeholders: say what the v2 app shows), `qa.md` (Q8 and new prep questions), `dev-requirements.md` (Pupil 2), `edurism_imc_sources.md` (new section 7: language-and-maths research and how Edurism is built).
> - **Not updated:** the deck files (`slides/*.pptx`, `*.pdf`, `png/`, `slides/source/`) and the demo videos. Re-record both videos on the v2 build. On the slides, check slide 6 (benchmark footer: measured before v2) and slide 7 ("the shortest path back": v2 shows the gap step, the official standard and one practice question, then a retry; no multi-step path). Slide 5 says "map of prerequisites": say "builds towards".
> - **Stale data:** `evidence/benchmark/demo_graph.json` (and the benchmark built on it) is the old hand-made derivative map, not v2 content. It still shows how the engine was tested, but it is not the app's map.
> - The Bridge / Bon Timoun facts (sections 1–6 of the sources) are unchanged.

Everything for the **IMC Charity Challenge** pitch: 3 minutes with a demo, then 2 minutes of Q&A. The demo is two pre-recorded videos the presenter talks over (a live demo doesn’t fit in 3 minutes). The jury scores three criteria from 1 to 10: technical solution, impact (reach + depth) and presentation.

**Status:** v1, 28 Nov 2026. The team approved the structure; we iterate from here.

## The one line

> “Is it the maths, or the language? Edurism finds out in about ten questions.”

## What the pitch must achieve

**Goal:** win the IMC prize, and make IMC want to talk to us afterwards (opportunities, and an intro to The Bridge).

| Criterion | What the jury should think | How we get there |
|---|---|---|
| Technical solution | “It really works, and it’s built the way we would build it.” | Real app, recorded; the laptop ready for the jury to try it after; the probabilistic engine explained in 20 seconds; the benchmark; no AI calls during a session |
| Impact (reach + depth) | “A real problem at one of our charities, and it changes something concrete for each child.” | The Bridge with its own evidence; what changes in a tutor’s first week; Haiti for reach |
| Presentation | “I felt it myself, and I remember it.” | The jury plays the pupil at the start; one idea per slide; exactly 3:00; rehearsed Q&A |

IMC’s judges are engineers and traders at a quantitative firm. The probabilistic engine is our strongest technical card with them: show it, don’t hide it.

## Run of show (3:00 + 2:00 Q&A)

| Time | Block | On screen |
|---|---|---|
| 0:00–0:05 | Cover: “Quick maths test. You have ten seconds.” | Slide 1 |
| 0:05–0:35 | Pupil 1, the language case: the jury tries a question in Turkish | Slide 2, video 1 |
| 0:35–1:00 | The real case: The Bridge | Slide 3 |
| 1:00–1:30 | Pupil 2: when it is the maths | Slide 4, video 2 |
| 1:30–1:55 | How it works | Slide 5 |
| 1:55–2:15 | How we tested it | Slide 6 |
| 2:15–2:45 | Impact: The Bridge, and Haiti | Slide 7 |
| 2:45–3:00 | Close: the line, next steps, ask for an intro | Slide 8 |
| 3:00–5:00 | Q&A | Slide 8 |

## Decisions taken

1. Open with the jury as the pupil (a question in Turkish, then in English), then flip it to a Dutch classroom.
2. Two pupils in the demo, both as **silent pre-recorded videos** on slides 2 and 4, with the presenter talking over them. A live demo doesn’t fit in 3 minutes. The app stays open on the laptop in case the jury wants to try it.
3. Eight slides with the two videos inside. Slide 9 is for the team only.
4. The Bridge is the main case. Bon Timoun (Haiti) gets one sentence. Weekendschool is not used; answer only if asked (see `qa.md`).
5. Close with next steps and an ask for an intro to The Bridge.
6. Who presents: not decided yet. It doesn’t change the material.

## Files

| File | What it is |
|---|---|
| `CLAUDE.md` | How to work in this folder (for Claude Code sessions and for us) |
| `HANDOFF.md` | How we got here: the research, the decisions and why, how the slides and benchmark were made |
| `slides/IMC-pitch-deck.pptx` | Editable PowerPoint to present with (install Domine and Nunito Sans first) |
| `script.md` | Word-for-word speech with timings and cues, plus cue cards |
| `slides.md` | Every slide’s on-screen text, chart data and design notes |
| `slides/IMC-pitch-deck.pdf` | The deck as a PDF (a rendered copy, slides 1–9) |
| `slides/png/` | One PNG per slide |
| `demo-runsheet.md` | How the demo videos run during the pitch, and plan B |
| `qa.md` | The 11 likely questions, with short answers and owners |
| `demo-videos.md` | What to record in the two demo videos, and how to put them in the slides |
| `rehearsal-checklist.md` | Rehearsal plan, definition of done and day-of checklist |
| `dev-requirements.md` | What the app must do for this pitch |
| `edurism_imc_sources.md` | Every fact we say, with its source (IDs like B5, C3) |
| `slides/source/` | The deck’s source (HTML/CSS) and `export.js`, to rebuild the slides or regenerate the PDF |
| `evidence/benchmark/` | The benchmark behind slide 6: script, engine, results and its limits |

**The editable deck** is the Slides artifact “Edurism — IMC pitch”: https://claude.ai/artifact/JY9m6hsBoeyUA2kxaBVeCs (private to its owner until shared). Edit it there and export a PDF or PowerPoint from its Share menu. Its speaker notes hold the same script as `script.md`; if you change one, change the other.

## Open items

- [ ] Fill `[Team names]` on the cover and close slides.
- [ ] Replace the bracketed demo numbers (`[Four]`, `[94%]`, `[Six]`, `[93%]`) with what the app shows.
- [ ] Go through `dev-requirements.md` with the devs, above all a Pupil 2 route at 1F level.
- [ ] Re-run the benchmark with the engine the app ships (`evidence/benchmark/`), and update slide 6 and `script.md` if the numbers change.
- [ ] Record the two demo videos and put them in slides 2 and 4 (`demo-videos.md`).
- [ ] Decide who presents, who drives the demo and who takes the technical questions.
- [ ] Rehearse until it runs 2:50–3:00 twice in a row (`rehearsal-checklist.md`).

## Ground rules

- Every number we say is in `edurism_imc_sources.md`. A new number goes there first, with its source.
- Never say that The Bridge or Bon Timoun asked for Edurism, uses it or validated it.
- The pitch can name The Bridge; the product UI should not hard-code charity or event names.
