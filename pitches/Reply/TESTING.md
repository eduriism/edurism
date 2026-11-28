# Testing notes — hackaTUM, Sat 28 Nov 2026

**Why this file exists:** the Reply challenge (Level 2) asks for testing feedback to be recorded: observations, screenshots and issues found. The pitch takes its testing numbers from here, so write down only what really happened.

**Build tested:** [commit or URL] · **Devices:** [phone / laptop] · **Testers:** [names of the team members running the test]

---

## Protocol (5–7 minutes per person)

**Who:** teammates are enough (Reply asks for “teammate playtesting or a short test with other users”): each tries the flows they didn't build. Anyone else nearby who has 5 minutes is a bonus.
Ask before writing down what they say. Use first names only, or none. No personal data in this file.
**Build:** the deployed URL with `/start` and `/intake` live, in a private window. Don't explain the app first: say only “type or paste an exercise you got wrong and follow the screens”.

**Task A: the language moment (2 min)**
- Class language: Turkish, or any language the tester can't read. “Language you think in”: their own.
- Paste a word problem in that class language (e.g. the Turkish garden exercise in `../IMC/demo-videos.md`) and type any answer.
- They answer honestly.
- Expected outcome: “it's the language”, with the words.
- Watch: do they understand what the paste screen wants? Do they notice that some questions come in their own language?

**Task B: play the fractions student (2 min)**
- Class language: English. Language you think in: their own (Spanish if they read it).
- Paste the derivative exercise from `demo-videos.md`, answer `2/13`.
- They answer honestly, with one exception: when a sum of fractions appears, they add the tops and the bottoms (1/3 + 1/4 = 2/7).
- Expected outcome: root “adding fractions”, the repair path, then the retry.

**Task C: their own exercise (1–2 min)**
- They paste a real exercise they once got wrong, any topic, any language.
- Expected outcome: a diagnosis if it's on the map (fractions to derivatives), or the “not covered yet” screen.
- Watch: was the topic placed right? If not covered, did the screen feel honest or disappointing? Write down the topic either way: it tells us what to add next.

**Task D, optional: be yourself**
- Class language: English or German. Language you think in: their own. They answer honestly.
- Expected outcome: probably “no gap found”.

**Afterwards, ask three questions (1 min):**
1. Did the result match what you'd expect? (yes / partly / no)
2. Which question or word confused you?
3. Was it clear what to paste, and did Edurism place your exercise where you expected?
4. Would you use this before an exercise sheet or an exam? Why, or why not?

**The observer writes down:** time to the result, number of questions, where they hesitated, any bug, the topic placed by Edurism (or “not covered”), and a screenshot of the result screen (save it in `docs/testing/`).

---

## Results

| # | Tester (first language · studies) | Task | Topic placed (or not covered) | Outcome shown | Matched what they expected? | Questions | Time | What confused them | Would they use it? | Bugs / notes |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | | | | | | | | | | |
| 2 | | | | | | | | | | |
| 3 | | | | | | | | | | |
| 4 | | | | | | | | | | |
| 5 | | | | | | | | | | |
| 6 | | | | | | | | | | |
| 7 | | | | | | | | | | |
| 8 | | | | | | | | | | |

## Quotes (with permission)

- “…” — [first name or “Tester 3”], [first language], [programme]
- “…” — 

## Issues found

| Issue | Seen by (#) | Severity (blocks / annoys / cosmetic) | Fixed? (commit) |
|---|---|---|---|
| | | | |

## What we changed after testing

- 

---

## Optional: quick poll of international TUM students

Not required by Reply and not in the pitch. Only if you have spare time: post the three questions once in the hackathon chat; with about 20 answers it could go back on slide 2. Anonymous, one minute each, no names.

**Rules**
- Ask **before** you explain Edurism, so nobody answers to please you.
- Count everyone who passes question 0, including every “no”.
- Aim for 20 or more. With fewer than about 15 answers, or a weak result, the slide stays as it is.

**Ask**
0. Do you study at TUM, and are your maths courses in a language that isn’t your first? (If not, thank them and don’t count them.)
1. Have you ever lost marks in a maths exercise or exam at TUM because of the wording — the English or the German — and not the maths itself? (yes / not sure / no)
2. If yes: at the time, could you tell it was the language and not the maths? (yes / no / not sure)
3. If yes: which course, and what tripped you up? A word, a sentence?

| # | Thinks in | Course language | Programme | Q1 lost marks to wording? | Q2 could tell at the time? | Q3 course and what tripped them up |
|---|---|---|---|---|---|---|
| 1 | | | | | | |
| 2 | | | | | | |
| 3 | | | | | | |
| 4 | | | | | | |
| 5 | | | | | | |
| 6 | | | | | | |
| 7 | | | | | | |
| 8 | | | | | | |
| 9 | | | | | | |
| 10 | | | | | | |
| 11 | | | | | | |
| 12 | | | | | | |
| 13 | | | | | | |
| 14 | | | | | | |
| 15 | | | | | | |
| 16 | | | | | | |
| 17 | | | | | | |
| 18 | | | | | | |
| 19 | | | | | | |
| 20 | | | | | | |

**Result:** Q1: [k] of [N] yes · [x] not sure · [y] no. Q2, of the [k]: [m] couldn’t tell at the time.
**Limits:** a small, self-selected group at a hackathon; it shows the problem exists, not how big it is.

## Summary for the pitch

Fill this in after the last test. Only real numbers.

- We tested with **[N]** people; **[k]** of [N] got the outcome we expected.
- **[m]** of [N] said they would use it before an exercise sheet or an exam.
- Poll: **[k] of [N]** international TUM students have lost marks in maths because of the wording; **[m]** of them couldn’t tell at the time.
- Edurism placed **[p] of [q]** pasted exercises on the topic the tester expected; **[r]** got “not covered yet” (topics: …).
- The main thing we changed after testing: …
- **Limits:** the testers were hackathon participants, not first-semester students who are struggling, and task B uses a scripted persona.
