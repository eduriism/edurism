# IMC pitch — Edurism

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
7. **New start flow (28 Nov, evening, final):** the pupil types the problem they’re stuck on, in any language; `POST /intake` reads it once and picks the starting exercise (or the pupil picks an example); the exercise screen shows “What you wrote”; then the diagnosis (no AI calls), reflection, result map, path back or words, and the retry, as before. AI only works before the diagnosis (reading the problem, translating). Both videos use it (`demo-videos.md`).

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
| `qa.md` | The 13 likely questions, with short answers and owners |
| `demo-videos.md` | What to record in the two demo videos, and how to put them in the slides |
| `../VIDEO_RECORDING.md` | **For whoever records:** all four videos (IMC and Reply), settings, lengths, second-by-second timing |
| `rehearsal-checklist.md` | Rehearsal plan, definition of done and day-of checklist |
| `dev-requirements.md` | What the app must do for this pitch |
| `edurism_imc_sources.md` | Every fact we say, with its source (IDs like B5, C3) |
| `slides/source/` | The deck’s source (HTML/CSS) and `export.js`, to rebuild the slides or regenerate the PDF |
| `evidence/benchmark/` | The prototype benchmark behind slide 6 today: script, engine, results and its limits |
| `evidence/benchmark_app/` | The same benchmark with the engine the app ships, on the app’s content: the numbers slide 6 will move to |
| `../tools/check_video_routes.py` | Re-checks the demo routes of both pitches against the current content |
| `../AFTER_CONTENT_FREEZE.md` | What to update once the question bank is final |

**The editable deck** is the Slides artifact “Edurism — IMC pitch”: https://claude.ai/artifact/JY9m6hsBoeyUA2kxaBVeCs (private to its owner until shared). Edit it there and export a PDF or PowerPoint from its Share menu. Its speaker notes hold the same script as `script.md`; if you change one, change the other.

## Open items

- [x] Team names on the cover and close: Aditya · Daniel · Furkan · Jesus.
- [x] Demo numbers filled from the shipped engine on scripted answers (seven questions, 94%; six questions, 95%). Re-check after the content freeze.
- [ ] Go through `dev-requirements.md` with the devs: the start flow, the retry grading, the Pupil 2 path stopping at adding fractions.
- [ ] Rebuild the PowerPoint, PDF and PNGs (`slides/source/`, needs Node): the slide 5 band changed.
- [ ] Slide 6: the re-run with the app’s engine is ready (`evidence/benchmark_app/`, results and proposed wording in its README). Update slide 6 and `script.md` once the question bank is final (`../AFTER_CONTENT_FREEZE.md`).
- [ ] Record the two demo videos and put them in slides 2 and 4 (`demo-videos.md`).
- [ ] Decide who presents, who drives the demo and who takes the technical questions.
- [ ] Rehearse until it runs 2:50–3:00 twice in a row (`rehearsal-checklist.md`).

## Ground rules

- Every number we say is in `edurism_imc_sources.md`. A new number goes there first, with its source.
- Never say that The Bridge or Bon Timoun asked for Edurism, uses it or validated it.
- The pitch can name The Bridge; the product UI should not hard-code charity or event names.
