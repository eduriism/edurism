# Reply pitch — Q&A

Each answer is 15–20 seconds: answer, one fact, stop. Source IDs refer to `edurism_reply_sources.md`. Reply says the jury will challenge your reasoning: defending a choice well scores.

**If you don't know:** “We haven't tested that yet — here's how we would.” Never invent a number.

## For the presenter

### 1. Do international students drop out more at TUM?
“TUM doesn't publish it, and its own analysis found no systematic difference in master's programmes. So we're not selling a dropout fix. We fix one specific mistake: reading a language problem as a maths problem.”
*Backing: U9, U11. Only if pressed: across Germany, 16% vs 13% within the first three semesters (U10). Never 41% vs 28% as today's figure.*

### 2. Isn't this just ALEKS, or any adaptive test?
“Adaptive diagnosis exists — ALEKS proves it works. What we found no product doing is telling you whether you failed because of the maths or the language. A paper this year says no system separates them; the one research demo since reads the student's words. We ask the same maths in two languages.”
*Backing: N1, N2, N3. Say “we found no product that does”, not “ALEKS can't”.*

### 3. Why not just give students ChatGPT?
“An assistant that gives answers raised practice scores by 48% and lowered exam scores by 17% in a big field study. TUM's own trial found better scores and less stress, but the same learning. Edurism never answers: the student does all the thinking.”
*Backing: A1 (high school), A2 (CS1 at TUM, not maths).*

### 4. Do first-year students really get fractions wrong?
“Yes: in one German entry test, 31% of 504 first-years thought 1 over a minus b equals 1 over a minus 1 over b. University calculus breaks on school algebra.”
*Backing: U7 (not TUM), U5.*

### 5. Is the language effect real at university, or only at school?
“Across five studies, including one at university, a second language cost 10 to 15% on the same maths, and grammar mattered more than vocabulary. In German school maths exams, language skills were more strongly linked to scores than social background.”
*Backing: L1, L2, L3. The 15% figure is from final-year secondary students.*

### 6. When would a student use it?
“Three moments: the maths prep course in September, the first exercise sheets, and before the exam, as a readiness check that shows which gaps still matter.”
*Backing: U8. Reply's brief suggests a “readiness check” itself. No contact with the Vorkurs: it's a proposal.*

### 7. Who owns the data? What if it's down the night before an exam?
“There's no data to own: no account, no name, the diagnosis runs in the browser. It doesn't need our server, and once loaded it works offline.”
*[Confirm offline and storage with the devs before saying it.]*

### 8. Who does it leave out?
“Students weak in both languages: then the check can't separate anything. Two gaps at once: it finds one per run. Topics outside the three we cover: the app says so honestly. And we don't model dyscalculia or anxiety.”

### 9. Have you tested it with real students?
“Not yet: we playtested it in the team. The first real test is a pilot, comparing Edurism's diagnosis with a tutor's on the same students.”
*Backing: `docs/TESTING.md`.*

### 10. Can we try it?
“Of course: scan the QR, or take the laptop.”

## For a developer

### 11. How do you know the diagnosis is right?
“On 1,000 simulated students with answer noise we deliberately got wrong, it gets the full diagnosis right 82% of the time in about 10 questions, as well as asking all 32. Two limits: with two gaps at once, the fixed test is more accurate, 77 vs 71%; and it reads the language part better, 94 vs 88%, with three times the questions.”
*Backup B4. Use the numbers from the app's engine once re-run.*

### 12. How does it choose the next question?
Backup B1–B3: hypotheses × Bayes; the answer model; expected information gain, from which both the halving of the map and the language check follow.

### 13. Where's the AI? Isn't it just Bayes?
“Choosing the question is probabilistic AI: it plans under uncertainty and can explain every step. We use a language model only where it's needed — translating questions, checked in code; the questions themselves come from openly licensed sources — and we measured a language model doing the whole diagnosis: on 20 simulated students it got 35% fully right against our engine's 90%, with about 12 model calls per diagnosis against none.”
*A7: `backend/benchmark/results/comparison.md`. Measured on the v2 content; n = 20, so the intervals are wide. On 500 simulated students (v2 content) the engine gets 85% fully right.*
*Backup B5.*

### 14. What if a translation is wrong?
“Every translation is checked in code: same numbers, same key terms, same answer. They're machine translations, labelled as such; no person has reviewed them yet. A bad translation would push towards ‘language’, which is why review by native speakers is our next step.”

### 15. Would it work for another course, or for programming?
“The engine only needs a map of what builds on what, and short questions with checkable answers. Today the map comes from an expert graph, the Math Coherence Map, and the questions from openly licensed sources: we don't let AI write them. Another course needs the same: an expert map and sourced questions. We haven't built a programming map yet.”

### 16. What does it cost? Does it scale?
“Almost nothing per diagnosis: it runs on the student's device. Cost grows with the question bank — each question is translated once and cached — not with the number of students.”

### 17. Why Bedrock in Ireland?
“An EU region (`eu-west-1`), and only question text ever goes to the model, never a student's answer.” *Backup B6 still says Frankfurt: correct it if you show it.*

### 18. What's real and what's simulated?
“Real: the app, the engine and the diagnoses you saw. The students in the videos are scripted personas with a fixed seed, so the demo is repeatable. The benchmark students are simulated.”
