# Edurism — the idea

**Is it the maths, or the language? Edurism finds out in about ten questions.**

## The problem

When a student fails a maths exercise, the visible mistake is at the top, but the cause is often far below (fractions under a derivative), and for an international student it may not be the maths at all: it may be the language the exercise is written in. Nobody can tell which. A tutor has a whole group; an intro lecture at TUM can have over 1,000 students. So students practise the wrong thing, and an international student can be treated as weak at maths when the problem was the language — or sent to a language course when the gap is fractions.

- 45% of TUM's students are international, and TUM's maths and physics bachelor's are taught in German.
- The same maths test taken in a second language scores 10–15% lower; grammar matters more than vocabulary.
- A study of 4,500+ international students in Germany (SeSaBa) found language and the first semesters to be the critical points, and that international students rarely use the support on offer.

Sources: `../edurism_reply_sources.md` (U3, U4, U6, U8, L1, L2).

## A real moment

An Erasmus student from Spain, in differential geometry at TUM, taught in English, meets the word “chart” in a definition. He is sure it is a new idea and spends days rebuilding the intuition, until he realises it is a *carta*, a concept he already knew in Spanish. The maths was never the problem, but not even he could tell it was the language, and in lectures of over a thousand students nobody else can tell either. (A true story, from our presenter.)

## Target learner and users

- **Learner:** first-year STEM students, above all the international ones studying in a second language (English or German), at the moment they fail an exercise: the prep course in September, the first exercise sheets, or before an exam.
- **Also:** tutors of exercise groups, who get each student's root gap and who needs language support instead of more maths.

## Learning goal

Find, in about ten questions, the earliest concept where the student's knowledge broke and whether language is in the way; then repair from the root up and solve the original exercise.

## The learning interaction

Challenge → action → feedback → reflection → progress:
1. **Challenge:** the exercise the student failed, typed or pasted on the start screen in any language. Edurism picks where on the map to start, or says honestly that it found no topic it covers.
2. **Action:** the student answers short questions (numbers or fractions), one at a time. Some come again in their own language.
3. **Reflection:** before the result, the student guesses where they think it broke.
4. **Feedback:** the map of concepts lights up: the root gap, or “it's the language”, with the words that blocked them and their translation.
5. **Progress:** a 3–5 step repair path from the root (worked example, two exercises per step), or the blocking words; then the original exercise again.

Two different learner paths, same exercise: wrong in English but right in Spanish → “it's the English”; wrong in both → a maths gap (adding fractions) and the way back.

## Role of the AI

- **During a diagnosis, a probabilistic engine** keeps every explanation — where it broke × language yes/no — and updates them after each answer with Bayes' rule, allowing for slips and lucky guesses. It picks the question expected to rule out the most (expected information gain), which is where “the same question in your language” comes from, and stops at 90% confidence or 12 questions. It never gives answers: the student does all the thinking.
- **Once, at the start of a session, a language model** reads the problem the student typed and picks the starting exercise (one we have, checked in code), or says it found no topic. It never picks the questions: the engine does.
- **Before any session, a language model** translates the questions into any language, as structured output. Code checks every version (same numbers, same answer, schema) and results are cached. [After the content freeze: who wrote the questions, and which sources the new topics use.]
- **What AI changes:** a fixed test needs all its questions and still labels about one in seven language-only students “bad at maths” in our simulation; a rule-based walk back down the map gets the diagnosis right 39% of the time. Edurism: 82% in about 10.6 questions, and no language-only student labelled “bad at maths”. A language model choosing the questions itself got 40% of diagnoses fully right against our engine's 75%, on the same 20 simulated students (`LEAN_AI.md`).

## Support, not substitution

Edurism never answers a question for the student. It asks. The student solves every item, reflects before seeing the result, and retries the original exercise. (Field evidence that answer-giving AI can raise practice scores and lower exam scores: A1, A2.)

## Who's in, who's out

- **In:** any exercise on the map (fractions to derivatives today), in any language (four prepared; others auto-translated and labelled), on a phone, no account, no personal data stored. If the server is down, the built-in examples still work.
- **Not yet:** students weak in both languages (the check can't separate them); two gaps at once (one per run); topics outside the map (Edurism says so instead of improvising); dyscalculia, anxiety and visual impairment are not modelled.

## How we'll know it works

- **Done:** a benchmark on 1,000 simulated students with deliberately misspecified answer noise (`../IMC/evidence/benchmark/`), and a teammate playtest (`docs/TESTING.md`).
- **Next, a pilot** in one first-semester course or prep course: (1) does Edurism's root and language verdict match an experienced tutor's diagnosis of the same students? (2) do students who repair from the root solve the original exercise on retry, and do better on the next exercise sheet? (3) do students with a language verdict get language help instead of more maths?
