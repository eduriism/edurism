# Reply pitch — Q&A

Each answer is 15–20 seconds: answer, one fact, stop. Source IDs refer to `edurism_reply_sources.md`. Reply says the jury will challenge your reasoning: defending a choice well scores.

**If you don't know:** “We haven't tested that yet — here's how we would.” Never invent a number.

## For the presenter

### 1. Do international students drop out more at TUM?
“TUM doesn't publish it, and its own analysis found no systematic difference in master's programmes. So we're not selling a dropout fix. We fix one specific mistake: reading a language problem as a maths problem.”
*Backing: U9, U11. Only if pressed: across Germany, 16% vs 13% within the first three semesters (U10). Never 41% vs 28% as today's figure.*

### 1b. Wouldn't a dictionary have fixed your ‘chart’ problem?
“Only if I'd known the word was the problem — and I didn't. I thought the idea was new. That's the point: one question in Spanish would have shown me it was the language.”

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
“There's no data to own: no account, no name, and your answers never leave the browser. The problem you type is read once to find where to start, and never logged. If our server is down the night before an exam, the example exercises still work; only typing a new problem needs it.”
*[Confirm with the devs that /intake never logs the text, and what works without the network, before saying it.]*

### 8. Who does it leave out?
“Students weak in both languages: then the check can't separate anything. Two gaps at once: it finds one per run. Topics outside the map. And we don't model dyscalculia or anxiety.”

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
“Choosing the question is probabilistic AI: it plans under uncertainty and can explain every step. We use a language model where it's needed — reading the problem you type, once, and translating questions, all checked in code. And we measured a language model choosing the questions itself: on the same 20 simulated students it got 40% of diagnoses fully right, we got 75%, and it needed about 11 calls and 14 seconds per diagnosis.”
*Backup B5.*

### 14. What if a translation is wrong?
“Every translation is checked in code: same numbers, same key terms, same answer, and machine-made text is labelled. A bad translation would push towards ‘language’, so before a pilot native speakers review the languages we use.”
*Today nothing is human-reviewed (`translation_status: machine`). Don't say “reviewed by people” unless someone has done it.*

### 15. Would it work for another course, or for programming?
“The engine only needs a map of prerequisites and short questions with checkable answers. A language model drafts the map from a syllabus and a lecturer reviews it. We haven't built a programming map yet.”

### 16. What does it cost? Does it scale?
“Almost nothing per diagnosis: it runs on the student's device. Per session there's one small call to read your problem; each question is translated once and cached. So cost grows with the question bank, not with the number of students.”

### 17. Why Bedrock? Where does the data go?
“Amazon Bedrock through its EU inference profile, called from Ireland. Only the problem you type and our question text go to the model, never a student's answer.” *Backup B6.*

### 18. What's real and what's simulated?
“Real: the app, the step that reads your problem, the engine and the diagnoses you saw. The students in the videos are scripted personas with a fixed seed, so the demo is repeatable. The benchmark students are simulated.”

### 18b. Where do the questions come from?
“Each concept has a few short questions with one exact answer, in several languages. They target errors that research has documented [Q…], and code checks every answer and translation before it reaches the app.”
*[Fill from section Q of `edurism_reply_sources.md` when the papers arrive; until then, drop the research clause.]*

### 19. What if my exercise isn't covered?
“Then Edurism says it couldn't find a topic it covers, and offers the examples. It never makes up questions on the spot: every question in a diagnosis comes from our checked bank. Today the map runs from fractions to derivatives: 21 concepts, 68 questions.”

### 20. So the AI picks the questions?
“No. The language model only reads your problem and picks the exercise to start from. From there, the engine picks every question and decides when it's sure. We tried letting a language model pick the questions: it was less accurate, slower and dearer (B5).”
