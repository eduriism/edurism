# Reply pitch — slides

The editable deck is the Slides artifact “Edurism — Reply pitch” (link in `README.md`). `slides/Reply-pitch-deck.pdf` and `slides/png/` are rendered copies of v1. The speech for each slide is in `script.md` and in the deck's speaker notes.

## Look

Same as the IMC deck: Domine (headings, 700) and Nunito Sans (text); palette from `branding/README.md`, the same as the app: ink Midnight Navy `#102C40`, paper Cloud White `#F7FAFC`, card Mist `#DDE5EC`, soft text Slate `#566B7E`; **maths = navy (Electric Lime `#DBFF00` on dark grounds), language = coral `#F2603F` (`#B8401F` as text on light grounds)** everywhere, always with words too. Navy backgrounds for the cover and demo slides, Cloud White for content, Harbor `#1F4A68` for the close. Type sizes 96 / 64 / 44 / 32 / 24 px on 1920×1080.

## Presented slides

### 1 · Cover (dark)
- Eyebrow: EDURISM · AI ON CAMPUS · HACKATUM 2026
- Title: **Is it the maths, or the English?** (“maths” in lime, “English” in coral)
- Line: Edurism asks the same question in your own language — and finds out in about ten questions.
- Footer: Aditya · Daniel · Furkan · Jesus

### 2 · The problem is real (paper)
- Eyebrow: WHY IT MATTERS AT TUM
- Four cards, 2 × 2:
  - **45%** of TUM's students are international (grey edge)
  - **10–15%** lower scores on the same maths test, taken in a second language (coral)
  - **4,500+** international students surveyed: language and the first semesters are the critical points (coral)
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
- Band: AI works around the diagnosis, not inside it: it reads the problem you type, once, to find where to start, and it translates the questions. Code checks every output. The diagnosis makes no language-model calls.

### 6 · Why a normal test can't do this (paper)
- Title: **A fixed test still gets it wrong**
- Chart “Full diagnosis correct” (1,000 simulated students, 30% with a language barrier): Edurism · 10.6 questions **82.2%** (navy) · Fixed test · all 32 questions 81.6% · Walking back one step at a time · 6.7 questions 39.2%
- Callout: Students whose only problem was language, labelled “bad at maths”: **15.4%** fixed test · **0%** Edurism
- Footer: Our simulation · answer noise deliberately misspecified · the language-only group is small · not yet tested with real students
- The language-model comparison (A7) is on backup B5, not on this slide.

### 7 · Close (Harbor)
- Title: **Is it the maths, or the language? Edurism finds out in about ten questions.**
- Three columns: **Who it's for** Any exercise on the map / Any language, on your phone / No account, no data stored · **Not yet** Students weak in both languages / Two gaps at once / Topics off the map: it says so · **Not only maths** Any skill with prerequisites: a failed deployment can be Docker, networking — or the English in the docs
- Next: a pilot in a TUM maths prep course, checked against tutors' judgement.
- QR box “Try it now” (placeholder until the app URL is known) · Aditya · Daniel · Furkan · Jesus · Thank you

## Backup slides (8–13, only if asked)

- **B1 · Every explanation, weighed at once:** a hypothesis = where it broke × language yes/no; Bayes' rule; a grid where student 2 lands on “Adding fractions × no” and student 1 on “Nowhere × yes”.
- **B2 · How likely is a right answer?** Table: not mastered 8% / 8%; mastered but language in the way 30% / 90%; mastered, no language problem 90% / 90% (class language / own language). Band: wrong in English, right in Spanish makes “language in the way” 7× more likely than a slip and about 8½× more likely than a maths gap.
- **B3 · Which question next?** Expected information gain formula; halving the map and the language check come from one rule; stop at 90% or 12; TypeScript in the browser, Python reference, parity on 20 cases.
- **B4 · The full benchmark:** main test and stress test, all four strategies, with the setup and the limits.
- **B5 · Lean AI:** which tasks use a language model (map: by hand in this build; questions: team + model; translation; reading the typed problem, once per session, POST /intake) and which don't (choosing the next question, checking an answer). Band: a language model choosing the questions itself, same 20 simulated students: 40% vs 75% full diagnosis right · 10.8 model calls vs 0 · 13.7 s vs 12 ms · USD 0.0017 vs 0 per diagnosis.
- **B6 · How it's built:** browser (the diagnosis needs no server) → API on Lambda (reads a typed problem once, POST /intake; translates new languages) → Bedrock (EU inference profile, called from Ireland) → DynamoDB cache; band: no accounts, no names, answers never leave the browser, only the typed problem and question text go to the model. Hosting S3 + CloudFront, eu-west-1.

### 14 · Run of show (team only, not presented)
The timing table from `README.md`; its notes hold the Q&A owners and the checks with the devs.

## Editing rules

One idea per slide; a new number needs a source in `edurism_reply_sources.md` first; keep navy/lime = maths and coral = language.
