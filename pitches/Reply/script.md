# Reply pitch — script

A speech of about 370 words over two silent demo videos. The times are targets: rehearse until it runs 2:45–2:55. The clock turns orange at 2:30: be on slide 7 by then.

**Cues:** `[SLIDE n]` = show slide n · `[VIDEO n]` = a demo video plays on that slide while you talk · text in square brackets is an action or a placeholder, not words.
**Placeholders:** `[Name]`, `[course]`, `[your example]` come from the presenter; `[Four]`, `[94%]`, `[root concept]` come from the video: say what it shows. *(v2: the old “adding fractions” root came from AI-written content that was removed.)*
**Sources** for every fact: `edurism_reply_sources.md` (IDs in the notes below). The same text is in the slides' speaker notes.

---

## 0:00–0:22 · Your story · `[SLIDE 1]`

“I'm [Name], an Erasmus student from Spain, studying [course] at TUM. Sometimes maths is harder for me here, in English, than at home in Spanish. [Your example: one sentence, the exercise or the word that tripped you up.] When I get an exercise wrong, I can't tell: is it the maths, or the English? And in a lecture with over a thousand students, nobody else can tell either.”

*Source: U4. Keep the example true and small: one course, one moment.*

`[SLIDE 2]`

## 0:22–0:50 · The problem is real · `[SLIDE 2]`

“I'm only here for a year. But 45% of TUM's students are international — many doing a whole degree in a language that isn't theirs. And it's not just me: give students the same maths test in two languages, and they score 10 to 15% lower in the second. A study of four and a half thousand international students in Germany found that language and the first semesters are the critical points.”

*Sources: U3, L1, L2, U6 (and U4 on the slide). Never say internationals drop out more at TUM (U9, U11).*

`[SLIDE 3]`

## 0:50–1:22 · Student 1, the language case · `[SLIDE 3 · VIDEO 1]`

`[Start video 1: the exercise in English.]`

“A student like me: wrong in English.”

`[Video: the same question in Spanish.]`

“Instead of just marking it, Edurism asks the same maths in Spanish. Right.”

`[Video: the next questions, the verdict and the words.]`

“[Four] questions later, [94%] sure: it's the English, not the maths — and here are the words to work on, before trying again in English.”

`[SLIDE 4]`

## 1:22–1:37 · Student 2, the maths case · `[SLIDE 4 · VIDEO 2]`

`[Start video 2.]`

“Sometimes it is the maths. Wrong in English — and wrong in Spanish. So it's not the language. The gap is [root concept], an earlier step on the map — and then back to the exercise.”

`[SLIDE 5]`

## 1:37–2:00 · How it decides · `[SLIDE 5]`

“How does it decide? It never gives answers; it asks. Each answer updates the odds of where the knowledge broke and whether language is in the way, and the next question is the one that rules out the most. The questions come from openly licensed sources; AI only translates them beforehand, checked in code. The diagnosis itself makes no calls to a language model.”

`[SLIDE 6]`

## 2:00–2:15 · Why a normal test can't do this · `[SLIDE 6]`

“Couldn't a normal test do this? On a thousand simulated students, a fixed test that asks all 32 questions still calls about one in seven students whose only problem is language bad at maths. Edurism: none — with a third of the questions.”

*Benchmark: 15.4% vs 0%; 82.2% in 10.6 questions vs 81.6% in 32 (`../IMC/evidence/benchmark/`).*

`[SLIDE 7]`

## 2:15–2:45 · Close · `[SLIDE 7]`

“It works in any language, on your phone, with no account — not yet for students weak in both languages. And it isn't only maths: a failed deployment could be Docker, networking, or the English in the docs. Next: a pilot in a TUM maths prep course. Is it the maths, or the language? Edurism finds out in about ten questions. Thank you.”

`[Stay on slide 7 for questions: the jury can scan the QR. Backup slides 8–13 if asked → qa.md]`

---

## Delivery notes

- Slide 1 is yours: say it to the jury, not to the screen, and slowly. It's the hook.
- Slow down on every number: 45%, 10 to 15%, one in seven, a third.
- The videos are recorded at the pace of these lines. If you fall behind, skip a sentence; never pause the video.
- “A student like me”, never “this is me”: the video answers are scripted.

**If you run long, cut in this order:**
1. “— and then back to the exercise” (the screen shows it).
2. “before trying again in English”.
3. The SeSaBa sentence on slide 2.
4. “not yet for students weak in both languages” (keep it for Q&A).

## Cue cards (keywords only)

1. **Story:** Erasmus, Spain, [course] · harder in English · [example] · maths or English? · a thousand students
2. **Problem:** here for a year · 45% · same test, two languages, 10–15% · 4,500 students: language, first semesters
3. **Student 1:** like me · wrong in English · same maths in Spanish · right · [Four], [94%] · the words
4. **Student 2:** sometimes it is the maths · wrong in both · [root concept] · back to the exercise
5. **How:** never answers, asks · odds · rules out the most · licensed questions, AI only translates · no model calls
6. **Test:** fixed test, 32 · one in seven · none · a third
7. **Close:** any language, phone, no account · not yet: both weak · deployment · pilot · the line · thank you
