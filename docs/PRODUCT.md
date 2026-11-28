# Edurism: product idea

## In one sentence
When a learner fails an exercise, Edurism finds in about 6–10 questions **where their knowledge actually broke** (usually a concept from years earlier) and **whether the real problem is the math or the language** the exercise was written in.

There's no chatbot. The learner solves every question. Edurism only decides which question to ask next, and shows where to start repairing.

---

## The problem

**At university.** A first-semester student fails a derivative. The visible mistake is at the top, but the cause is often far below: fractions, powers, rearranging an equation. For international students, it can also be the language of the exercise. Nobody has time to find the cause. A tutor has around 30 students in a tutorial, so the student re-studies the wrong thing. About half of German university bachelor students in mathematics and natural sciences drop out (DZHW 2022, 2020 cohort).

**For children.** A child who arrived recently fails math word problems and gets labelled "weak at math". Or the opposite happens: they only get language support, because everyone assumes the problem is the language. Finding where a child's knowledge broke is what a private tutor does in the first few sessions. Families who can't pay for one never get that diagnosis.

**Why not just use an AI tutor?** In a field experiment with about 1,000 high-school students (Bastani et al., PNAS 2025), students who practised with an unguarded GPT-4 assistant scored 17% lower than the control group once the assistant was taken away. TUM's own randomised trial of AI tutors (Bassner et al. 2026) found much higher exercise scores but no measurable difference in learning. AI that hands out explanations doesn't find the cause, and it can make learning worse.

---

## Who it's for

| User | Situation | What they get |
|---|---|---|
| **University student** (e.g. first semester, often international) | Failed an exercise and doesn't know why | The concept where it broke, whether it's the language, and a short repair path |
| **Tutor or teacher** (university tutorials, schools, tutoring charities) | Many learners, no time for 1:1 diagnosis | An overview of where the group breaks, and who needs language support rather than more math |
| **Child in tutoring or school**, including newcomers | Fails math taught in a language they're still learning | A fair diagnosis that doesn't confuse language with math ability |

**Charities:** Edurism is built to be used by **any number of education charities** (free tutoring programmes, weekend schools, newcomer programmes) without a special partnership or integration. It's a web app with no accounts. It works offline once loaded, has near-zero running cost per learner, and stores no personal data.

---

## How it works

### 1. The map (prepared once, before any learner uses it)
- A **prerequisite map** of concepts. For the demo it's about 20 concepts, from fractions up to derivatives.
- AI drafts the map from a syllabus or lecture material, and **a human reviews it** (our team's tutor).
- Each concept has 3–4 short questions with **numeric or short answers**, so they can't be passed by guessing.
- Each question exists in **several language versions**: the class language, plain language, and the learner's own language. The learner can choose **any language in the world**.
- AI generates the questions and translations in a fixed, structured format, and **code checks them**: every version of a question must have the same correct answer (verified with sympy).

### 2. The search (live, with no AI calls)
- The engine keeps a probability for every hypothesis of the form **"the break is at concept X" × "there is or isn't a language barrier"**.
- It allows for **noisy answers**: careless mistakes (slips) and lucky guesses.
- It updates the probabilities with Bayes' rule after every answer.
- The next question is always the one that **reduces uncertainty the most** (expected information gain). Two behaviours come out of that one rule:
  - **halving the map** (binary search): it asks in the middle of the remaining suspect concepts;
  - **"the same question in your language"**: if the learner fails in the class language, they get the same question in their own language. If they solve it, the problem is the language, not the math.
- It stops when it's **90% sure**, or after 12 questions.
- It runs in milliseconds, offline, at almost zero cost per learner.

### 3. The result and the repair
- **Reflection:** before seeing the result, the learner guesses where they think the problem is.
- **The map lights up:** the root concept is highlighted, and mastered concepts are marked.
- **If the root is a concept:** a 3–5 step repair path from the root up to the failed exercise, with a worked example and two exercises per step. At the end, the learner **retries the original exercise**.
- **If the root is the language:** the exact words that blocked them, with translations, then the original exercise again in the class language.
- **Teacher view:** the overall picture of the group, e.g. "most failures in derivatives start at fractions; three learners need language support".

---

## The demo

1. **The language moment:** a juror gets an exercise in **Turkish** and fails it. Edurism gives the same exercise in their own language and they solve it. The result says: *"It's not the math. It's the language"*, and shows the words that blocked them. The juror has just felt what a newcomer child feels.
2. **Leo, first semester** (a simulated learner), fails a derivative. Six questions later the map shows the root: **adding fractions** (Leo writes 1/3 + 1/4 = 2/7). He gets a 3-step repair path and retries the exercise.
3. **The numbers:** a benchmark on 1,000 simulated learners.

---

## Does it work? (benchmark from the Python reference engine)

1,000 simulated learners who failed a derivative exercise, each with a known gap. Their answers are noisy: slips 5–15% and guesses 3–12%, deliberately different from the engine's own assumptions. 30% have a language barrier.

| Strategy | Correct diagnosis (gap + language) | Questions (avg.) |
|---|---|---|
| **Edurism** | **82%** | **10.6** |
| Ask everything (2 questions per concept) | 82% | 32 |
| Gap finder without a language check | 62% | 8.8 |
| Naive walk back down the map | 39% | 6.7 |

- As accurate as asking everything, with about a third of the questions.
- Without the language check, every learner whose only problem was the language got a math diagnosis instead.
- **Honest limit:** simulated learners test the *search*, not the teaching. Next step: compare Edurism's diagnosis with a human tutor's on real learners.

---

## What already exists, and what's different

- **Already on the market:** adaptive gap diagnosis, e.g. ALEKS, Squirrel AI, IXL, and Eedi (diagnostic questions where each wrong answer maps to a misconception). This proves the approach works.
- **What we haven't found in any product:** separating *"doesn't know the concept"* from *"doesn't understand the language"*. It's an active research topic. (Verify the references before citing them, e.g. the EDM 2026 demo paper and Universität Duisburg-Essen's "Mathe sicher können – multilingual".)
- **What's different about Edurism:**
  1. it separates language from concept;
  2. the map can be generated from any course;
  3. it makes no AI calls during a session, so it's cheap, works offline and can explain its result.
- **"Isn't this ALEKS?"** *"ALEKS proves this works with millions of students. What it doesn't do, and nothing else we found does, is tell you whether you're failing because of the math or because of the language."*

---

## Risks and limits

- **The map is the weakest link.** If it's wrong, the diagnosis is wrong. Mitigation: a human-reviewed map, with confidence shown.
- **One root at a time.** A second gap shows up after the first is repaired, so the learner runs the diagnosis again.
- **Noise parameters are assumptions.** The benchmark varies them on purpose to test robustness.
- **Children and data:** no "you're X years behind" labels, only "your next step". No personal data is stored.
- **Not modelled:** dyscalculia, anxiety, visual impairment. We say so openly.
