# Reply pitch — Edurism

Everything for the **Reply “AI on Campus”** challenge (Student Tech Clash 2026, hackaTUM): a pitch of up to 3 minutes, then questions. The demo is two silent pre-recorded videos the presenter talks over. Reply also asks for written deliverables (Levels 1–3): drafts are in `submission/`.

**Status:** v1, 28 Nov 2026, 19:30. Structure approved by the team after Reply’s booth feedback; we iterate from here. This pitch is 100% separate from the IMC one (`../IMC/`).

## The one line

> “Is it the maths, or the language? Edurism finds out in about ten questions.”

Cover title: **“Is it the maths, or the English?”** (the presenter’s own story).

## What the pitch must achieve

**Goal:** win the Reply challenge, and make Reply want to talk to us afterwards.

| Criterion | Weight | What the jury should think | How we get there |
|---|---|---|---|
| Creativity | 40% | “The same question in your own language, to separate maths from language: I hadn’t seen that.” | A real story → the language video → why no test can do it → AI before the session, not during |
| Impact | 20% | “The problem is real, at TUM too, and this changes something concrete.” | 45% international · same test in two languages, 10–15% lower · SeSaBa · 1,000+ in one lecture |
| Technical | 20% | “It works, it’s measured, and they can defend it.” | Benchmark vs simpler tools; six backup slides on the engine, lean AI and architecture |
| Presentation | 20% | “I can repeat it in my own words.” | One story, one mechanism (the same question in two languages) |

Reply’s three judge questions are answered inside the flow: *new, not faster* (slide 6), *support, not substitution* (slide 5 and the videos), *who’s in, who’s out* (slide 7 and video 2).

## What Reply told us at the booth (28 Nov, ~18:20)

They liked the idea. Their advice, and what we did with it:

1. Show data that the problem really exists, ideally international vs German dropout **at TUM** → no such public data exists (see `HANDOFF.md` §4). We show what is verified instead, and never claim a TUM dropout gap.
2. Connect it to the presenter’s own story (maths in English vs Spanish as an Erasmus student at TUM) → slide 1.
3. Say it extends to other things, e.g. programming (deployment), **only say it** → one sentence on slide 7.
4. Videos are better than a live demo → two silent videos.
5. Prepare backup slides to explain the engine → slides 8–13.
6. The language part is the most important and the coolest → it is now the centre of the pitch.

## Run of show (3:00 + questions)

| Time | Block | On screen |
|---|---|---|
| 0:00–0:17 | Your story: “chart” = *carta* (the 5 s saved absorb the longer video lines) | Slide 1 |
| 0:22–0:50 | The problem is real | Slide 2 |
| 0:50–1:22 | Student 1: wrong in English, right in Spanish: “it’s the English” | Slide 3, video 1 |
| 1:22–1:37 | Student 2: wrong in both: adding fractions, the way back | Slide 4, video 2 |
| 1:37–2:00 | How it decides: it never answers, it asks; AI before, not during | Slide 5 |
| 2:00–2:15 | Why a normal test can’t do this | Slide 6 |
| 2:15–2:45 | Close: who it’s for, not yet, not only maths, the line, QR | Slide 7 |
| 2:45–3:00 | Buffer. The clock turns orange at 2:30: be on slide 7 by then | Slide 7 |
| Q&A | Backup slides 8–13 if asked | Slide 7 |

## Decisions taken

1. The language case is the centre; the maths case is a short contrast that shows Edurism doesn’t assume “international = language problem”.
2. The presenter opens with their own real story (one course, one moment).
3. **No dropout numbers anywhere in the pitch** (`HANDOFF.md` §4). Slide 2 shows 45% · 10–15% · 4,500+ (SeSaBa) · 1,000+.
4. Two silent videos, English as class language and Spanish as the student’s language in both.
5. The three judge questions are woven into the flow, not on their own slide.
6. Programming gets one sentence. Six backup slides for the engine.
7. Level 3: **lean AI** is the direction; structured outputs and adaptation are documented as properties of the design; no multi-agent, no integration.
8. Testing: teammate playtesting (explicitly allowed by Reply), recorded in `docs/TESTING.md`. No street poll.
9. Same design as the IMC deck. Who presents the rest: to decide.
10. **New start flow (28 Nov, evening, final; frontend `feat/frontend-redesign`):** the student types or pastes the problem they're stuck on, any language, on `/start`; `POST /intake` reads it once and picks the starting exercise (or says it found no topic; any failure falls back to the examples); the engine then runs the diagnosis with no AI calls. “AI around the diagnosis, not inside it.” Both videos use it (`demo-videos.md`).

## Files

| File | What it is |
|---|---|
| `CLAUDE.md` | How to work in this folder |
| `HANDOFF.md` | How we got here: brief, research, feedback, decisions and why |
| `script.md` | Word-for-word speech with timings, cues and cue cards |
| `slides.md` | Every slide’s on-screen text and design notes |
| `qa.md` | Likely questions, short answers and owners |
| `demo-videos.md` | What to record in the two videos and how to put them in the slides |
| `../VIDEO_RECORDING.md` | **For whoever records:** all four videos (IMC and Reply), settings, lengths, second-by-second timing |
| `demo-runsheet.md` | How the demo runs during the pitch, and plan B |
| `rehearsal-checklist.md` | Rehearsal plan, definition of done, day-of checklist |
| `dev-requirements.md` | What the app must do for this pitch |
| `edurism_reply_sources.md` | Every fact we say, with its source (IDs like U3, L2) |
| `TESTING.md` | Testing notes template: copy to `docs/TESTING.md` in the repo and fill in |
| `submission/` | Drafts of Reply’s written deliverables (Level 2 and Level 3) |
| `slides/Reply-pitch-deck.pptx` | **Editable PowerPoint to present with**, ready for the two videos (install Domine and Nunito Sans first) |
| `slides/videos/` | Put the two MP4s here and rebuild the PowerPoint: they go in full-slide on slides 3 and 4 |
| `slides/Reply-pitch-deck.pdf`, `slides/png/` | Rendered copies of the deck (v1) |
| `slides/source/` | The deck’s source (HTML/CSS), `export.js` (PDF and PNGs) and `build-pptx.js` (the PowerPoint) |

The benchmark behind slide 6 and backup B4 is shared with IMC: `../IMC/evidence/benchmark/`.

**The editable deck** is the Claude Slides artifact “Edurism — Reply pitch”: claude.ai/artifact/B8x2qupRyLGeLZnzVBp9rY (private to its owner until shared). Present from `slides/Reply-pitch-deck.pptx`, which holds the videos.

## Open items

- [x] Slide 1 and `script.md`: Daniel’s story, differential geometry at TUM, “chart” = *carta* (true, ~15 s).
- [x] Team names on the cover and close: Aditya · Daniel · Furkan · Jesus.
- [x] Video numbers filled from the shipped engine on scripted answers (eleven questions, 92%, the word “Suppose”; eight questions, 95%). Re-check after the content freeze.
- [ ] The devs: key term `suppose` on `deriv_quotient_1`, the retry graded with 13/36, `/intake` live (`dev-requirements.md`).
- [ ] The app URL → QR code on slide 7 (live per `docs/DEPLOY.md`: https://d2h3fdsl95u9lj.cloudfront.net).
- [x] Language-model comparison numbers (A7) → backup B5 and `submission/LEAN_AI.md`.
- [ ] Rebuild the PowerPoint, PDF and PNGs (`slides/source/`, needs Node): slides 5, 7, B5 and B6 changed.
- [ ] Benchmark re-run with the app’s engine: ready in `../IMC/evidence/benchmark_app/` (the “0%” becomes about 1 in 10; a fixed test about 1 in 4). Update slide 6 and B4 once the question bank is final (`../AFTER_CONTENT_FREEZE.md`).
- [ ] Teammate playtest recorded in `docs/TESTING.md`.
- [ ] Record the two videos, put them in `slides/videos/` and rebuild the PowerPoint (`slides/source/README.md`).
- [ ] Fill the `[…]` in `submission/` with the devs; put those files where Reply’s submission asks.
- [ ] Decide roles; rehearse to 2:45–2:55 twice in a row.

## Ground rules

- Every number we say is in `edurism_reply_sources.md`. A new number goes there first, with its source.
- Never claim international students drop out more **at TUM**; never use the old 41% vs 28% as today’s figure.
- Never imply contact or a pilot agreement with TUM, the Vorkurs organisers or Reply.
- Videos: “a student like me”, never “this is me”: the answers are scripted.
