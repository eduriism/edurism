# Working on the Reply pitch (`pitches/Reply/`)

Read `README.md` in this folder first: it indexes everything here, with the run of show, the decisions taken and the open items. Then read `HANDOFF.md`: how the pitch was researched and built, and why. Then the app's own docs (`docs/PRODUCT.md`, `docs/DECISIONS.md`, `docs/BUILD_PLAN.md`) for what the prototype really does.

## What this folder is

The Reply “AI on Campus” pitch for Edurism: up to 3 minutes (the clock turns orange at 30 s left), then questions. The demo is two silent pre-recorded videos (slides 3 and 4) that the presenter talks over; no live demo. Criteria: creativity 40%, impact 20%, technical 20%, presentation 20%. All material is in English. It is separate from the IMC pitch (`../IMC/`); the two share the design and the benchmark only.

## Source of truth

- **Slides:** `slides/source/project/` (one HTML file per slide, plus `deck.css` and `deck.json`). After any slide change, regenerate the PDF and PNGs: `cd slides/source && node export.js` (setup at the top of `export.js`).
- **PowerPoint:** `slides/Reply-pitch-deck.pptx` is built by `slides/source/build-pptx.js`, which writes the layout and on-screen text itself and reads the speaker notes from the HTML. After changing a slide, change the script too and rebuild: `node build-pptx.js project ../Reply-pitch-deck.pptx ../videos`, then `zip -dq ../Reply-pitch-deck.pptx '*/'`.
- **Speech:** `script.md`. The same text is in each slide's `<aside>` speaker notes: change both together.
- **`slides.md`** mirrors the on-screen text: update it when a slide changes.
- The Claude Slides artifact linked in `README.md` is the editable deck, v1. It is not synced with these files automatically: if you change one, change the other (or republish the source to the artifact).
- **Written deliverables:** `submission/`. They describe the app: check every claim against the code before submitting.

## Facts

- Every number or claim must come from `edurism_reply_sources.md`, cited by ID (U3, L2, …). A new fact goes there first, with its source.
- **No dropout numbers in the pitch.** TUM publishes none by nationality, and its own 2017 analysis found no systematic difference in master's (U9, U11). The newest national figure (16% vs 13%, U10) is for Q&A only, and the old 41% vs 28% (U2) is never shown as today's figure.
- Benchmark numbers (slide 6, backup B4) must come from the engine the app ships: `../IMC/evidence/benchmark/README.md`, including the limits to admit.
- Numbers in square brackets (`[94%]`, `[Four]`, `[—]`) are placeholders: replace them with real values or delete them. Never invent one.
- Never imply contact or an agreement with TUM, the Vorkurs organisers or Reply.
- The presenter's story stays true and small. The video students are scripted personas: “a student like me”, never “this is me”.

## Slide rules

- 1920×1080 canvas, 128px margins, no text under 24px, one idea per slide, short titles.
- Typefaces: Domine for headings, Nunito Sans for text. Colours (from `branding/README.md`, the same palette as the app): ink Midnight Navy `#102C40`, paper Cloud White `#F7FAFC`, cards Mist `#DDE5EC`, soft text Slate `#566B7E`; maths = navy `#102C40` (Electric Lime `#DBFF00` on dark grounds), language = coral `#F2603F` (`#B8401F` for text on light grounds), closing statement on Harbor `#1F4A68`. Lime is never text on a light ground, everywhere.
- Shared looks go in `deck.css` as classes. One `<section id>` per file, the file name is the id, notes in one `<aside>` (last child, at most 4,000 characters). Typographic apostrophes and quotes (’ “ ”) in all text.
- Tables: fills go on `<tr>`, not cells; no `colspan` (the Slides app drops both).

## Timing

The speech is about 370 words for 3:00 including the videos. Anything added needs a cut elsewhere: use the cut list in `script.md`.
