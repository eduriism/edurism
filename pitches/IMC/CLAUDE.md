# Working on the IMC pitch (`pitches/IMC/`)

Read `README.md` in this folder first: it indexes everything here, with the run of show, the decisions taken and the open items. Then read `HANDOFF.md`: how the pitch was researched and built, and why.

## What this folder is

The IMC Charity Challenge pitch for Edurism: 3 minutes with a demo, then 2 minutes of Q&A. The demo is two silent pre-recorded videos (slides 2 and 4) that the presenter talks over; there is no live demo. The jury scores 1–10 on technical solution, impact (reach + depth) and presentation. All material is in English.

## Source of truth

- **Slides:** `slides/source/project/` (one HTML file per slide, plus `deck.css` and `deck.json`). After any slide change, regenerate the PDF and PNGs: `cd slides/source && node export.js` (first-time setup in `slides/source/README.md`).
- **Speech:** `script.md`. The same text is in each slide’s `<aside>` speaker notes: change both together.
- **`slides.md`** mirrors the on-screen text: update it when a slide changes.
- `slides/IMC-pitch-deck.pptx` is the file to present with. It mirrors the HTML source; after slide changes, rebuild it too (pptxgenjs script, see `HANDOFF.md` section 5).
- The Claude Slides artifact linked in `README.md` is a snapshot of v1. It is not synced with these files.

## Facts

- Every number or claim about The Bridge, Bon Timoun, Haiti or Spain must come from `edurism_imc_sources.md`, cited by ID (B5, C3, …). A new fact goes there first, with its source.
- Benchmark numbers (slide 6) must come from the engine the app ships. See `evidence/benchmark/README.md`, including the limits to admit.
- Never say The Bridge or Bon Timoun asked for, use or validated Edurism. No partnership claims.
- The Bridge is the main case. Bon Timoun gets one sentence. Weekendschool is not in the pitch (only an answer in `qa.md`). No violence figures from Haiti as a hook.
- Numbers in square brackets (`[94%]`, `[Four]`) are placeholders from the prototype: replace them with what the app shows.
- The product UI must not hard-code charity or event names; only the pitch names them.

## Slide rules

- 1920×1080 canvas, 128px margins, no text under 24px, one idea per slide, short titles.
- Typefaces: Domine for headings, Nunito Sans for text. Colours (from `branding/README.md`, the same palette as the app): ink Midnight Navy `#102C40`, paper Cloud White `#F7FAFC`, cards Mist `#DDE5EC`, soft text Slate `#566B7E`; maths = navy `#102C40` (Electric Lime `#DBFF00` on dark grounds), language = coral `#F2603F` (`#B8401F` for text on light grounds), closing statement on Harbor `#1F4A68`. Lime is never text on a light ground, everywhere.
- Shared looks go in `deck.css` as classes. One `<section id>` per file, the file name is the id, notes in one `<aside>` (last child, at most 4,000 characters).

## Timing

The speech is about 400 words for 3:00. Anything added needs a cut elsewhere: use the cut list in `script.md`.
