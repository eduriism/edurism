# IMC pitch — slides

The editable deck is the Slides artifact “Edurism — IMC pitch” (link in `README.md`). `slides/IMC-pitch-deck.pdf` and `slides/png/` are rendered copies of version v1. The speech for each slide is in `script.md` and in the deck’s speaker notes.

## Look

- **Typefaces:** Domine (headings, 700) and Nunito Sans (text, 400/600/700), both from Google Fonts.
- **Colours** (`branding/README.md`, same as the app): ink Midnight Navy `#102C40`, paper Cloud White `#F7FAFC`, card Mist `#DDE5EC`, soft text Slate `#566B7E`.
- **Meaning of colour, everywhere:** maths = navy `#102C40` (Electric Lime `#DBFF00` on dark grounds: the found node), language = coral `#F2603F` (`#B8401F` for text on light grounds), as in the app. Lime is never text on a light ground. Labels always say the same thing in words, so colour never carries meaning on its own.
- **Backgrounds:** navy for the cover and demo slides, Cloud White for content, Harbor `#1F4A68` for the closing statement.
- **Type sizes:** 96 / 64 / 44 / 32 / 24 px on a 1920×1080 slide.

## Slide by slide

### 1 · Cover (dark)
- Eyebrow: EDURISM · IMC CHARITY CHALLENGE · HACKATUM 2026
- Title: **Is it the maths, or the language?** (“maths” in lime, “language” in coral)
- Line: Edurism finds where a pupil’s maths broke — and whether language is in the way.
- Footer: Aditya · Daniel · Furkan · Jesus

### 2 · Demo video 1, Pupil 1 (dark)
- Eyebrow: DEMO · PUPIL 1
- Title: **A maths question in a language you can’t read**
- Demo video 1 goes on this slide, full screen (`demo-videos.md`). The title shows until it starts.

### 3 · The real case (paper)
- Eyebrow: THE BRIDGE · A CHARITY IMC SPONSORS
- Title: **A real problem at a charity IMC sponsors**
- Left: **Dutch maths is wordy** — That’s The Bridge’s own description: they teach language too, and run a dedicated word-problem day. / **Newcomers are part of it** — The trial of their programme included recent immigrants who might speak very little Dutch.
- Right, chart “Gains after one semester of tutoring” (standard deviations vs. the control group · trial of The Bridge’s programme, 98 pupils):

| Bar | Value | Colour |
|---|---|---|
| Maths without words | +0.72 | navy (maths) |
| Word problems | +0.44 | coral (language) |

- Footer: Sources: The Bridge, tbli.nl · de Ree, Maggioni, Paulle, Rossignoli & Walentek (2021), SocArXiv

### 4 · Demo video 2, Pupil 2 (dark)
- Eyebrow: DEMO · PUPIL 2
- Title: **When it is the maths**
- Demo video 2 goes on this slide, full screen.

### 5 · How it works (paper)
- Eyebrow: UNDER THE HOOD
- Title: **How Edurism decides**
- Pair of hypotheses: **Where did it break?** A concept on the map of prerequisites — or nowhere. **×** **Is language in the way?** Yes or no: the same maths, asked in the pupil’s own language.
- Three steps with arrows: **1 · Ask** the question expected to tell us the most → **2 · Update** the odds of every pair, allowing for slips and lucky guesses → **3 · Stop** at 90% sure, or after 12 questions
- Band: AI reads the problem once, to find where to start · then no AI calls: in the browser, private, nearly free per pupil

### 6 · How we tested it (paper)
- Eyebrow: HOW WE KNOW IT WORKS
- Title: **How we tested it**
- Chart “Full diagnosis correct” (1,000 simulated learners, 30% with a language barrier):

| Strategy | Correct | Questions | Colour |
|---|---|---|---|
| Edurism (ours) | 82.2% | 10.6 | navy |
| Ask all 32 questions | 81.6% | 32 | grey |
| Gap-finder without a language check | 62.3% | 8.8 | grey |
| Naive walk-back | 39.2% | 6.7 | grey |

- Callout: Pupils whose only problem is language, labelled “bad at maths”: **100%** gap-finder without a language check · **0%** Edurism
- Footer: Our simulation · answer noise deliberately misspecified · language-only group is small · not yet tested with real pupils

### 7 · Impact (paper)
- Eyebrow: IMPACT
- Title: **What changes, at The Bridge and beyond**
- Numbers: **48 hours** of training: tutors need no teaching degree · **300 → 1,500** pupils a year by 2029: their growth goal
- “In week one, for every pupil, every tutor gets:” **Where it broke** (the root concept, not just a score) · **Is it language?** (and the exact words to work on) · **Where to start** (the shortest path back to the goal)
- Band: Beyond Amsterdam: Bon Timoun, also sponsored by IMC, supports three primary schools in Haiti, where 95% are fluent only in Creole but lessons and exams are mostly in French.
- Footer: Sources: The Bridge, tbli.nl · Bon Timoun, bontimoun.com · MIT-Haiti Initiative, haiti.mit.edu

### 8 · Close (Harbor statement)
- Title: **Is it the maths, or the language? Edurism finds out in about ten questions.**
- Next steps: 1. Pilot with The Bridge’s tutors — we’d love an intro · 2. A no-text version for pupils who only speak Dutch · 3. Validate with real pupils against tutors’ judgement
- Footer: Aditya · Daniel · Furkan · Jesus · Thank you

### 9 · Run of show (team only, not presented)
- The timing table from `README.md`. Its speaker notes hold the Q&A owners and the checks with the devs.

## Editing rules

- One idea per slide; keep titles short.
- Keep navy/lime = maths and coral = language everywhere, as in the app.
- A new number on a slide needs a source in `edurism_imc_sources.md` first.
