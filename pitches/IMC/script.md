# IMC pitch — script

A 3:00 speech over two silent demo videos, about 400 words. The times are targets: rehearse until it runs 2:50–3:00.

**Cues:** `[SLIDE n]` = show slide n · `[VIDEO n]` = a demo video plays on that slide while you talk · text in square brackets is an action, not words.
**Numbers in brackets** (`[Four]`, `[94%]`, `[Six]`, `[93%]`) and the bracketed answers and concepts (`[wrong answer]`, `[right answer]`, `[covered topic]`, `[root concept]`) come from the prototype: say what the app shows. *(v2: the old demo numbers, 7 cm / 5 cm and adding fractions 1/3 + 1/4 = 2/7, came from AI-written content that was removed.)*
**Sources** for every fact: `edurism_imc_sources.md` (IDs in the margin notes below).

---

## 0:00–0:05 · Cover · `[SLIDE 1]`

“Quick maths test. You have ten seconds.”

`[SLIDE 2]`

## 0:05–0:35 · Pupil 1, the language case · `[SLIDE 2 · VIDEO 1]`

`[Start video 1. The question appears in Turkish. Let it sit about 3 seconds.]`

“Anyone? Hard — but not because of the maths.”

`[Video: the pupil answers [wrong answer]. Wrong.]`

“A pupil answers [wrong answer]. Wrong. Instead of just marking it, Edurism asks the same maths in the pupil’s own language. Now it’s easy: [right answer].”

`[Video: the English version, [right answer], the next questions, the verdict.]`

“[Four] questions later, [94%] sure: it’s not the maths — it’s the language. And here are the exact words to work on.”

“Now flip it: a pupil from Turkey, in a Dutch classroom. Every day.”

`[SLIDE 3]`

## 0:35–1:00 · The real case · `[SLIDE 3]`

“That’s real for The Bridge, a charity IMC sponsors: maths tutoring for Amsterdam’s most vulnerable pupils. They say it themselves — Dutch maths is full of words; they even run a dedicated word-problem day. In the trial of their programme, which included recent immigrants who might speak very little Dutch, pupils gained 0.72 standard deviations on maths without words — but only 0.44 on word problems.”

*Sources: I1, B2, B3, B4, B5.*

`[SLIDE 4]`

## 1:00–1:30 · Pupil 2, when it is the maths · `[SLIDE 4 · VIDEO 2]`

`[Start video 2.]`

“But sometimes it is the maths. This pupil is stuck on [covered topic].”

`[Video: the result screen and the map of concepts.]`

“[Six] questions later, [93%] sure: the gap is [root concept], an earlier step on the map. That’s maths, not language. And the tutor knows where to start.”

`[Video: the map, the official standard for that step and one practice question, then back to the original problem.]`

`[SLIDE 5]`

## 1:30–1:55 · How it works · `[SLIDE 5]`

“How does it decide? Each hypothesis is a pair: where the knowledge broke, and whether language is in the way. Every answer updates the odds, allowing for slips and lucky guesses. The next question is always the one expected to tell us the most, and we stop at 90% sure. It all runs in the browser, with no AI calls during a session: private, and almost free per pupil.”

`[SLIDE 6]`

## 1:55–2:15 · How we tested it · `[SLIDE 6]`

“We tested it on a thousand simulated learners, with answer noise we deliberately got wrong. It’s as accurate as asking all 32 questions, with a third of them. And a gap-finder that ignores language labelled every pupil whose only problem was language as bad at maths. Edurism: none.”

*Our benchmark: 82.2% vs 81.6% full diagnosis correct, 10.6 vs 32 questions; language-only learners labelled “bad at maths”: 100% vs 0%. Measured on the benchmark’s own map (`evidence/benchmark/`), before the v2 content: it tests the search, not the content.*

`[SLIDE 7]`

## 2:15–2:45 · Impact · `[SLIDE 7]`

“For The Bridge, that matters. Their tutors don’t need a teaching degree — they get 48 hours of training — and they want to grow from over 300 pupils a year to 1,500 by 2029. In week one, every tutor gets, for every pupil: where it broke, whether it’s the language, and where to start. And it travels: Bon Timoun, another charity IMC sponsors, supports three primary schools in Haiti, where 95% of people are fluent only in Creole — but lessons and exams are mostly in French.”

*Sources: B9, B10, I1, C1, C3, H3.*

`[SLIDE 8]`

## 2:45–3:00 · Close · `[SLIDE 8]`

“Is it the maths, or the language? Edurism finds out in about ten questions. Next steps: a pilot with The Bridge’s tutors — we’d love an intro — a no-text version for pupils who only speak Dutch, and validation with real pupils against tutors’ judgement. Thank you.”

`[Stay on slide 8 for Q&A → qa.md]`

---

## Delivery notes

- After “You have ten seconds”, really wait. The silence is the hook.
- Slow down on every number: 0.72, 0.44, 90%, a third, 48 hours, 300 to 1,500, 95%.
- Talk to the jury, not to the screen. The videos are recorded at the pace of the lines: if you fall behind, skip a sentence rather than pausing the video.
- Say “The Bridge” and “a charity IMC sponsors” clearly: the jury should connect it to their own company.
- Never read the slides aloud word for word: the slides show numbers, the speech tells the story.

**If you run long, cut in this order:**
1. “And here are the exact words to work on” (the screen shows them).
2. “allowing for slips and lucky guesses”.
3. The Bon Timoun sentence (about 12 seconds).
4. Shorten the next steps to “a pilot with The Bridge’s tutors — we’d love an intro.”

## Cue cards (keywords only)

1. **Cover:** quick maths test · ten seconds
2. **Pupil 1:** anyone? · [wrong answer], wrong · same maths, own language · [right answer] · [Four] questions, [94%] · the words · flip it: Turkey → Dutch classroom
3. **The Bridge:** IMC sponsors · wordy maths · word-problem day · newcomers · 0.72 vs 0.44
4. **Pupil 2:** sometimes it is the maths · [covered topic] · [Six] questions, [93%] · [root concept] · where to start
5. **How:** a pair · update the odds · most informative question · 90% · browser, no AI calls
6. **Tested:** 1,000 simulated · noise wrong on purpose · as accurate as 32, a third · 100% → 0%
7. **Impact:** 48 hours · 300 → 1,500 by 2029 · week one: where, language?, start · Haiti: 95% Creole, French exams
8. **Close:** the line · pilot, intro · no-text version · real pupils · thank you
