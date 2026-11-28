# Reply pitch — slides

The editable deck is the Slides artifact “Edurism — Reply pitch” (link in `README.md`). `slides/Reply-pitch-deck.pdf` and `slides/png/` are rendered copies of v1. The speech for each slide is in `script.md` and in the deck's speaker notes.

## Look

Same as the IMC deck: Domine (headings, 700) and Nunito Sans (text); ink `#16233A`, paper `#FAF7F0`, card `#F0EADF`, soft text `#4A5568`; **maths = blue `#2F6DB0`, language = orange `#C4651E`** everywhere, always with words too. Dark backgrounds for the cover and demo slides, paper for content, blue for the close. Type sizes 96 / 64 / 44 / 32 / 24 px on 1920×1080.

## Presented slides

### 1 · Cover (dark)
- Eyebrow: EDURISM · AI ON CAMPUS · HACKATUM 2026
- Title: **Is it the maths, or the English?** (“maths” light blue, “English” light orange)
- Line: Edurism asks the same question in your own language — and finds out in about ten questions.
- Footer: [Team names]

### 2 · The problem is real (paper)
- Eyebrow: WHY IT MATTERS AT TUM
- Four cards, 2 × 2:
  - **45%** of TUM's students are international (grey edge)
  - **10–15%** lower scores on the same maths test, taken in a second language (orange)
  - **4,500+** international students surveyed: language and the first semesters are the critical points (orange)
  - **1,000+** students in one TUM intro lecture: far too many to diagnose one by one (grey)
- Footer: Sources: TUM in figures, winter 2025/26 · Neville-Barton & Barton, TLRI, New Zealand · SeSaBa study (DAAD, IHF Bayern, FernUniversität in Hagen) · TUM press release, 17 Jul 2024

### 3 · Demo · Student 1 (dark)
- Title: **When it's the English** · line: Wrong in English. The same maths, asked again in Spanish.
- Video 1 plays here, full screen (`demo-videos.md`).

### 4 · Demo · Student 2 (dark)
- Title: **When it is the maths** · line: Wrong in English, and wrong in Spanish too.
- Video 2 plays here, full screen.

### 5 · How it decides (paper)
- Eyebrow: UNDER THE HOOD · Title: **It never answers. It asks.**
- Pair: **Where did it break?** A concept on the map of prerequisites — or nowhere. **×** **Is language in the way?** Yes or no: the same question, asked in your own language.
- Steps: **1 · Ask** the question expected to rule out the most → **2 · Update** the odds of every pair, allowing for slips and lucky guesses → **3 · Stop** at 90% sure, or after 12 questions
- Band: AI works before the session, not during it: it drafts and translates the questions, code checks them, people review them. The diagnosis makes no language-model calls.
  - **v2 correction (deck not yet updated):** “AI works before the session, not during it: it only translates the questions, which come from openly licensed sources, and code checks every translation. The diagnosis makes no language-model calls.”

### 6 · Why a normal test can't do this (paper)
- Title: **A fixed test still gets it wrong**
- Chart “Full diagnosis correct” (1,000 simulated students, 30% with a language barrier): Edurism · 10.6 questions **82.2%** (blue) · Fixed test · all 32 questions 81.6% · Walking back one step at a time · 6.7 questions 39.2%
- Callout: Students whose only problem was language, labelled “bad at maths”: **15.4%** fixed test · **0%** Edurism
- Footer: Our simulation · answer noise deliberately misspecified · the language-only group is small · not yet tested with real students
- When the language-model comparison (A7) is in, add its bar.

### 7 · Close (blue)
- Title: **Is it the maths, or the language? Edurism finds out in about ten questions.**
- Three columns: **Who it's for** Any language / On your phone / No account, no data stored · **Not yet** Students weak in both languages / Two gaps at once · **Not only maths** Any skill with prerequisites: a failed deployment can be Docker, networking — or the English in the docs
- Next: a pilot in a TUM maths prep course, checked against tutors' judgement.
- QR box “Try it now” (placeholder until the app URL is known) · [Team names] · Thank you

## Backup slides (8–13, only if asked)

- **B1 · Every explanation, weighed at once:** a hypothesis = where it broke × language yes/no; Bayes' rule; a grid where student 2 lands on “Adding fractions × no” and student 1 on “Nowhere × yes”. *(v2: replace “Adding fractions” with the root the v2 demo shows.)*
- **B2 · How likely is a right answer?** Table: not mastered 8% / 8%; mastered but language in the way 30% / 90%; mastered, no language problem 90% / 90% (class language / own language). Band: wrong in English, right in Spanish makes “language in the way” 7× more likely than a slip and about 8½× more likely than a maths gap.
- **B3 · Which question next?** Expected information gain formula; halving the map and the language check come from one rule; stop at 90% or 12; TypeScript in the browser, Python reference, parity on 20 cases.
- **B4 · The full benchmark:** main test and stress test, all four strategies, with the setup and the limits.
- **B5 · Lean AI:** which tasks use a language model and which don't; band with the language-model comparison `[—]` to fill. *(v2: the map comes from an expert graph and the questions from openly licensed sources, so only “translate” uses a model. A7 numbers: `submission/LEAN_AI.md`.)*
- **B6 · How it's built:** browser → API (Lambda) → Bedrock (Frankfurt) → DynamoDB cache; band: no accounts, no names, answers never leave the browser. `[confirm with the devs]` *(Fact check: the region is `eu-west-1`, Ireland, not Frankfurt; the frontend is on S3 + CloudFront.)*

### 14 · Run of show (team only, not presented)
The timing table from `README.md`; its notes hold the Q&A owners and the checks with the devs.

## Editing rules

One idea per slide; a new number needs a source in `edurism_reply_sources.md` first; keep blue = maths and orange = language.
