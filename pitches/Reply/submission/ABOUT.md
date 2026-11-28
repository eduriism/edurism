# Edurism — the idea

**Is it the maths, or the language? Edurism finds out in at most 12 questions.**

## The problem

When a student fails a maths exercise, the visible mistake is at the top, but the cause is often far below (fractions under a derivative), and for an international student it may not be the maths at all: it may be the language the exercise is written in. Nobody can tell which. A tutor has a whole group; an intro lecture at TUM can have over 1,000 students. So students practise the wrong thing, and an international student can be treated as weak at maths when the problem was the language — or sent to a language course when the gap is fractions.

- 45% of TUM's students are international, and TUM's maths and physics bachelor's are taught in German.
- The same maths test taken in a second language scores 10–15% lower; grammar matters more than vocabulary.
- A study of 4,500+ international students in Germany (SeSaBa) found language and the first semesters to be the critical points, and that international students rarely use the support on offer.

Sources: `../edurism_reply_sources.md` (U3, U4, U6, U8, L1, L2).

## A real moment

An Erasmus student at TUM, in [course], taught in English, gets an exercise wrong that they would solve in Spanish. [The presenter's real example.] They can't tell whether it's the maths or the English, and in a lecture of a thousand students nobody else can either.

## Target learner and users

- **Learner:** first-year STEM students, above all the international ones studying in a second language (English or German), at the moment they fail an exercise: the prep course in September, the first exercise sheets, or before an exam. *v2 topics are school level (grades 3–8 and high-school probability), the basics first-year courses build on; university topics such as derivatives are not covered yet.*
- **Also:** tutors of exercise groups, who get each student's root gap and who needs language support instead of more maths.

## Learning goal

Find, in at most 12 questions, the earliest concept on the map where the student's knowledge broke and whether language is in the way; then the gap step (official standard and one practice question) and a retry of the original exercise.

## The learning interaction

Challenge → action → feedback → reflection → progress:
1. **Challenge:** the exercise the student failed.
2. **Action:** the student answers short questions (numbers or fractions), one at a time. Some come again in their own language.
3. **Reflection:** before the result, the student guesses where they think it broke.
4. **Feedback:** the map of concepts, marked from the student's own answers (✓ answered right, ✗ answered wrong, grey not asked, a language badge where a question was wrong in English but right in their language), with the next step marked; or “it's the language”, with the words that blocked them and their translation.
5. **Progress:** the blocking words with their translation, or, for a maths root, the official standard statement for that concept and one practice question from it; then the original exercise again, in the class language. *(Worked examples from curated material are planned; v2 has none.)*

Two different learner paths, same exercise: wrong in English but right in Spanish → “it's the English”; wrong in both → a maths gap (an earlier concept on the map) and back to the exercise.

## Role of the AI

- **During a diagnosis, a probabilistic engine** keeps every explanation — where it broke × language yes/no — and updates them after each answer with Bayes' rule, allowing for slips and lucky guesses. It picks the question expected to rule out the most (expected information gain), which is where “the same question in your language” comes from, and stops at 90% confidence or 12 questions. It never gives answers: the student does all the thinking.
- **Before any session, a language model only translates.** The concept map comes from an expert graph (the Math Coherence Map) and every question from a cited, openly licensed source; no AI writes questions, answers or explanations. The model translates the questions into any language as structured output, code checks every version (same numbers, same maths, same key terms, answer unchanged), and results are cached. No person has reviewed the translations yet.
- **What AI changes:** a fixed test needs all its questions and still labels about one in seven language-only students “bad at maths” in our simulation; a rule-based walk back down the map gets the diagnosis right 39% of the time. Edurism: 82% in about 10.6 questions, and no language-only student labelled “bad at maths”.

## Support, not substitution

Edurism never answers a question for the student. It asks. The student solves every item, reflects before seeing the result, and retries the original exercise. (Field evidence that answer-giving AI can raise practice scores and lower exam scores: A1, A2.)

## Who's in, who's out

- **In:** three topics (conditional probability, solving linear equations, area of rectangles); any language (German, Turkish and Spanish prepared in advance, others translated on demand, all machine translations, labelled); on a phone, no account, no personal data stored, works offline once loaded [confirm].
- **Not yet:** students weak in both languages (the check can't separate them); two gaps at once (one per run); any other topic (the app says “We don't cover this topic yet”); worked examples (planned); dyscalculia, anxiety and visual impairment are not modelled.

## How we'll know it works

- **Done:** a benchmark on 1,000 simulated students with deliberately misspecified answer noise (`../IMC/evidence/benchmark/`), and a teammate playtest (`docs/TESTING.md`).
- **Next, a pilot** in one first-semester course or prep course: (1) does Edurism's root and language verdict match an experienced tutor's diagnosis of the same students? (2) do students who repair from the root solve the original exercise on retry, and do better on the next exercise sheet? (3) do students with a language verdict get language help instead of more maths?
