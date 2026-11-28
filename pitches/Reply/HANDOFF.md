# Reply pitch — handoff: how we got here

Everything a new person (or a new Claude Code session) needs to know about how the Reply pitch was built, and why it looks the way it does. Read `README.md` first for what is in the folder; this file is the story and the reasoning.

## 1. The challenge

- **Reply “AI on Campus”**, Student Tech Clash 2026 (Germany), at hackaTUM. Same project also goes to the IMC Charity Challenge as a 100% separate pitch (`../IMC/`).
- **Task:** a real problem in how students learn, how teachers teach or how learning is assessed (not admin, fees, rooms or logistics), and an AI-based solution.
- **Pitch:** one per team, up to 3 minutes, no more; the clock turns orange at 30 s left. One clear story (problem, who and when; the AI solution; how the prototype works; impact) so that the jury can repeat the idea in their own words. Be ready to defend your choices.
- **Criteria:** creativity 40%, impact 20%, technical 20%, presentation 20%.
- **Judge questions, used at every level:** (1) AI that only speeds up existing processes is interesting; AI that changes what's possible is the goal. (2) Support vs substitution: know which side you are on. (3) Every design choice includes someone and excludes someone: be deliberate.
- **Also in the brief:** explain what AI improves over a simpler non-AI approach (a checklist, a fixed feedback bank, a rule-based workflow); ground it in one course, one exam, one moment; who owns the data, what if the tool goes down the night before an exam, who lacks reliable access.
- **Levels:**
  - Level 1 (the idea): problem and who lives it, idea in plain language, a real moment, target user and context, how you would know it works, 3-minute pitch rehearsed.
  - Level 2 (prototype): a complete learning interaction a juror can try (challenge → action → feedback → reflection → progress); the learner actively does something; at least two different learner paths; README with setup and demo steps; target learner, learning goal, problem, role of the AI; demo with two outcomes; demo guide (functional, mocked, simulated); testing feedback recorded (“teammate playtesting or a short test with other users”); optional architecture diagram, screenshots, prompts overview.
  - Level 3 (optional, evaluated if done): adaptation, multi-agent, integration, structured outputs or lean AI. Lean AI asks for a comparison with a baseline (quality, model calls, tokens, time, cost per interaction), sustainability with proxies (lower cost alone is not proof of lower environmental impact) and the trade-offs.
- **Submission deadline:** Sun 29 Nov, 06:00 (repo `docs/ROADMAP.md`). The pitch is required; project files if possible.

## 2. The product, in one paragraph

Edurism finds where a learner's maths broke and whether language is in the way. Each hypothesis is a pair (root concept on a prerequisite map, or none) × (language barrier yes/no). Every answer updates a Bayesian posterior with a noisy answer model (guess 8%, slip 10%, 30% right in the class language under a barrier). The next question is the one with the highest expected information gain; the “same question in your language” check comes out of that rule. It stops at 90% confidence or 12 questions, then gives the shortest repair path and a retry of the original exercise. No language-model calls during a diagnosis; AI is used ahead of time to draft and translate questions as structured output, checked in code and cached. Details: `docs/PRODUCT.md`, `docs/DECISIONS.md`, `docs/BUILD_PLAN.md`.

## 3. Research and sources

All in `edurism_reply_sources.md`. ✓ = we opened the page and checked the claim word for word on 28 Nov 2026.

- **The problem at university:** half of maths and natural-science bachelor students in Germany drop out (U1); TUM has 45% international students (U3); intro lectures with 1,000+ students (U4); weak school algebra is the biggest first-year calculus hurdle (U5); SeSaBa, 4,500+ international students: language and the first semesters are the critical points, and they rarely use support (U6); first-years' gaps are basic, e.g. 31% of 504 thought 1/(a−b) = 1/a − 1/b in one German entry test (U7); TUM's maths prep courses, taught in German (U8).
- **Language and maths:** the same maths test in Mandarin and English, 15% lower in English (L1); 10–15% across five studies including university; syntax matters more than vocabulary (L2); in German grade-10 exams, academic German was the background factor most linked to maths scores (L3).
- **Why not an AI tutor:** Bastani et al. (practice +48%, exam −17%) (A1); TUM's own RCT: better scores and less frustration, no greater learning (A2).
- **Is it new:** an EDM 2026 paper says no system separates maths from second-language processing per answer; its demo reads the words of each answer and doesn't re-ask in another language (N1, N2); ALEKS does adaptive assessment and one-click Spanish, but we found no product that reports maths vs language (N3).

## 4. The dropout data: what we found, and why the pitch shows none

Reply's booth asked for data showing that international students drop out more than German students **at TUM**. We looked hard:

- **No public TUM or Bavarian figures exist.** The Bavarian government said in 2024 that it has no dropout rates for Bavarian universities, and the DZHW estimates have no breakdown by state (U9).
- **TUM's own cohort analysis** (Sanaa & Kasper, “Erfolgreich studiert?”, TUM 2017, p. 22; the team opened the PDF) says the opposite for master's: nearly 30% of master's first-years were international, and no systematic influence on success rates was found. No bachelor's figures by nationality (U11).
- **The newest official national figure** (DAAD / Wissenschaft weltoffen 2025, Federal Statistical Office data): within the first three semesters, 16% of international bachelor's starters dropped out vs 13% of German ones; the DAAD says rates are lower than previously assumed (U10). The older DZHW estimate of 41% vs 28% (U2) is no longer today's figure.

So: **no dropout numbers in the pitch.** The team found 16% vs 13% too weak to show, and anything stronger would be wrong or unverifiable. The message changed from “internationals drop out more” to: *when an international student fails a maths exercise, nobody can tell whether it's the maths or the language, and maths tests also measure language.* Slide 2 shows 45% (U3), 10–15% (L1, L2), 4,500+ (U6) and 1,000+ (U4). The prepared answer if asked is in `qa.md`.

We also considered a quick poll of international TUM students at the hackathon; dropped for time (Reply doesn't require it). If one is ever run, its template is in `TESTING.md`.

## 5. How the pitch was designed

**v0 (before the booth):** hook “Most AI answers questions. Edurism asks them.”; two TUM personas (Leo: maths root; Elif: German vs Turkish); dropout numbers on slide 2; a slide with the three judge questions.

**v1 (after the booth feedback, now):**
- The language case is the centre; the cover is the presenter's own question, “Is it the maths, or the English?”, and the close generalises: “Is it the maths, or the language? Edurism finds out in about ten questions.”
- Both videos use English as class language and Spanish as the student's language, so the jury can read every screen, and so it matches the presenter's story. Video 2 (maths case) shows the language check ruling language out: being international doesn't mean the problem is the language.
- “It never answers. It asks.” stays as the title of slide 5 (support vs substitution).
- The three judge questions moved into the flow to make room for the story and the data.
- Programming (Reply's deployment example) is one sentence on slide 7.
- Six backup slides for engine questions (B1–B6).
- Things rejected along the way: forced analogies (the IMC team rejected a trading analogy as “forzadísimo”); claiming a TUM dropout gap; a separate slide for the three questions; a live demo.

## 6. How the slides were made

- Built as a Claude Slides artifact (HTML/CSS, one file per slide) with the IMC deck's design system: Domine + Nunito Sans; ink `#16233A`, paper `#FAF7F0`; maths blue `#2F6DB0`, language orange `#C4651E` (validated for colour-blind separation and contrast in the IMC work).
- **28 Nov, evening:** the colours moved to the app's brand palette (`branding/README.md`): navy ink, Cloud White paper, maths = navy (lime on dark), language = coral, close on Harbor. Typefaces unchanged.
- Source in `slides/source/project/`; `export.js` renders the PDF and PNGs with Playwright and local fonts (`@fontsource`), nothing fetched from the network.
- Slides app limits that shaped the code: table fills go on rows, no `colspan`, no text under 24px, notes ≤ 4,000 characters, typographic apostrophes.
- Backup B2's ratios come from the engine's own parameters: wrong in English and right in Spanish is 0.70 × 0.90 = 0.63 under “language in the way”, 0.10 × 0.90 = 0.09 under a slip (×7), 0.92 × 0.08 = 0.0736 under a maths gap (×8.6).
- The editable PowerPoint is built with pptxgenjs (`slides/source/build-pptx.js`), like the IMC one: same layout and text as the HTML, speaker notes read from each `<aside>`, validated with the pptx skill’s checker. If `slides/videos/` holds the two MP4s, the build puts them full-slide on slides 3 and 4; otherwise those slides carry a dashed placeholder saying what to insert.

## 7. Keeping things in sync

- Slide text ↔ `slides.md`; speaker notes ↔ `script.md`; numbers ↔ `edurism_reply_sources.md`; benchmark ↔ `../IMC/evidence/benchmark/` (and the IMC deck, which shows the same numbers).
- The artifact and `slides/source/` are two copies: change both, or republish the source.

## 8. The open-ended change (28 Nov, evening)

The team decided the learner types (or pastes) the problem they're stuck on, instead of picking one of two fixed examples. The frontend (`feat/frontend-redesign`) has a landing page and `/start`; `POST /intake` reads the text **once**, before the diagnosis, and returns a starting exercise that exists in the content (checked in code), or `422 no_topic` / `too_vague`; anything else falls back to the examples. The probabilistic engine then picks every question and decides, with no model calls. Rejected along the way: a language model picking the questions (A7 measured it: 40% vs 75%), and open-ended answers graded by a model during the diagnosis.

What changed in this folder: slide 5's band (“AI works around the diagnosis, not inside it”), slide 7's columns, backups B5 (real A7 numbers) and B6 (eu-west-1, S3 + CloudFront, the paste step), the video scripts with routes checked against the shipped engine (`demo-videos.md`), `qa.md` (19, 20), `dev-requirements.md` and `submission/`. The PowerPoint, PDF and PNGs must be rebuilt from `slides/source/` (needs Node).

## 9. What's still open

See `README.md`, “Open items”. The biggest: the presenter's real example, the app URL for the QR, the language-model comparison numbers (A7), the benchmark re-run with the app's engine, the videos, the teammate playtest, and the `[…]` in `submission/`.
