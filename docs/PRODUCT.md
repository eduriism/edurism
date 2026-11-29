# Edurism: product idea

## In one sentence
When a learner fails a maths exercise, Edurism finds out in a few short questions **whether the real problem is the math or the language** the exercise was written in, and if it's the math, **where their knowledge actually broke** (an earlier concept on the map, sometimes from years before).

There's no chatbot. The learner solves every question. Edurism only decides which question to ask next, and shows where to start.

> **Where it stands:** the learner can start from the exercise they got wrong, in any language; the map is the whole Math Coherence Map for school and high school plus an AI-drafted university map; every question's answer is computed by code and re-solved by a second AI pass; AI is also used once at the start (intake) and for on-demand translation, never during a diagnosis. See "What's built" below.

---

## The problem

**At university.** A first-semester student fails a derivative. The visible mistake is at the top, but the cause is often far below: fractions, powers, rearranging an equation. For international students, it can also be the language of the exercise. Nobody has time to find the cause. A tutor has around 30 students in a tutorial, so the student re-studies the wrong thing. About half of German university bachelor students in mathematics and natural sciences drop out (DZHW 2022, 2020 cohort).

**For children.** A child who arrived recently fails math word problems and gets labelled "weak at math". Or the opposite happens: they only get language support, because everyone assumes the problem is the language. Finding where a child's knowledge broke is what a private tutor does in the first few sessions. Families who can't pay for one never get that diagnosis.

**The evidence that language hides the math.** In North Rhine-Westphalia's grade-10 central maths exam (ZP10, n = 1,495), German language skill predicted results more strongly than migration background, social status or home language: weak German averaged 37.3 points (about grade 5), strong German 50.3 (about grade 3) (Gürsoy, Benholz, Renk, Prediger & Büchter 2013). In PISA 2022, students in Germany with a migration background scored 53 points lower in maths (448 vs 501), with home language part of the explanation (Lewalter et al. 2023). Simplifying only the language of maths items helped English learners (about 0.16 SD) without changing the construct (Sato et al. 2010). But translating a test doesn't raise scores on its own (Abedi et al. 2006, CRESST TR 702), so Edurism uses the home language to **diagnose**, and the learner then retries **in the class language**. Full citations: `docs/DECISIONS.md`, "Claims we can defend".

**Why not just use an AI tutor?** In a field experiment with about 1,000 high-school students (Bastani et al., PNAS 2025), students who practised with an unguarded GPT-4 assistant scored 17% lower than the control group once the assistant was taken away. TUM's own randomised trial of AI tutors (Bassner et al. 2026) found much higher exercise scores but no measurable difference in learning. AI that hands out explanations doesn't find the cause, and it can make learning worse.

---

## Who it's for

| User | Situation | What they get |
|---|---|---|
| **University student** (e.g. first semester, often international; *university calculus, linear algebra, probability & statistics and discrete maths are covered by an AI-drafted map that a tutor has not reviewed yet*) | Failed an exercise and doesn't know why | Whether it's the language, the concept where it broke, what that concept means (the official standard), one practice question, and a retry of the exercise |
| **Tutor or teacher** (university tutorials, schools, tutoring charities) | Many learners, no time for 1:1 diagnosis | An overview of where the group breaks, and who needs language support rather than more math |
| **Child in tutoring or school**, including newcomers | Fails math taught in a language they're still learning | A fair diagnosis that doesn't confuse language with math ability |

**Charities:** Edurism is built to be used by **any number of education charities** (free tutoring programmes, weekend schools, newcomer programmes) without a special partnership or integration. It's a web app with no accounts. It works offline once loaded, has near-zero running cost per learner, and stores no personal data.

---

## How it works

### 1. The map (prepared once, before any learner uses it)
- A **map of concepts** and which ones **build towards** which. It comes from an expert graph, the **Math Coherence Map** (Student Achievement Partners, via the Learning Commons Knowledge Graph, CC0 / CC BY 4.0). We only use links that are in that data.
- It covers **school and high school** (the whole Math Coherence Map) and **university** (calculus, linear algebra, probability & statistics, discrete maths; an AI-drafted map, checked in code, until a tutor reviews it). A concept is offered only if it has at least 2 questions; for anything else Edurism says honestly that it isn't covered yet. Counts: the root `README.md`.
- Each concept has **at least 2 short questions** with a **single numeric answer** (integer, decimal or fraction), so a lucky guess rarely passes.
- **Questions** are short, text-only and have **one numeric answer**. AI writes the question template; **code computes every answer with sympy**; a second AI pass must solve the question to the same value; and a linter rejects long, visual or multi-part items. Curated, openly licensed items (Illustrative Mathematics, CC BY 4.0, and GSM8K, MIT) are kept where they pass the same checks, with their source. AI never decides an answer. Each concept shows a short label we shortened from the official standard text; the full official statement is shown with its source. Credits are on `/credits`; the registry is `content/SOURCES.md`.
- Everything a learner reads exists in **several language versions**: English (the source), plus German, Turkish and Spanish machine-translated in advance. The learner can choose **any language in the world**; other languages are translated on demand. Every machine translation is labelled "auto-translated".
- **Translations are checked in code:** same numbers, same maths, same key terms, and the answer never comes from the model. AI is used offline (questions, university map, labels, translations) and online only for intake (once, before a diagnosis) and on-demand translation. **No AI call during a diagnosis.**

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
- **The map:** each concept is marked from the learner's own answers: green ✓ = answered right, red ✗ = answered wrong, grey = not asked. The next step (the diagnosed gap) is marked separately, and a language badge shows where a question was wrong in the class language but right in the learner's language. Colour is never the only signal.
- **If the root is the language:** the exact words that blocked them, with translations, then the original exercise again **in the class language**.
- **If the root is a concept:** the official standard statement for that concept (in the learner's language where translated, credited "Official standard (Common Core)", English original one click away), then **one new practice question** from that concept, then the learner **retries the original exercise**, graded against its answer. *Planned:* worked examples with labelled sub-steps (cf. Margulieux, Catrambone & Guzdial 2013), from curated, licensed material; there are none yet, because the earlier AI-written repair paths were removed.
- **Teacher view:** the overall picture of the group, e.g. "most failures in linear equations start at an earlier concept; three learners need language support" (sample data).

---

## What's built

- **Onboarding:** "Which language do you think in?" and "Which language is your class in?" come first.
- **Open-ended start:** the learner pastes the problem they got wrong (optionally with their answer) or says what they struggle with, in any language. `POST /intake` places it on the concept graph and names the likely earlier concepts; the learner confirms or picks a step on the map. If it isn't maths, or belongs to a concept without exercises, Edurism says so.
- **Start exercise:** a bank question of the placed concept; the learner's own text is shown as "What you wrote" and never graded.
- **Diagnosis:** the Bayesian engine in the browser, with the "same question in your language" check. No AI calls.
- **Result:** the map (✓ right, ✗ wrong, grey not asked, the next step marked, language badges), then either the language verdict with the blocking words, or the gap step (official standard statement, one practice question); then the retry of the original problem in the class language.
- **Teacher view:** a simulated class, labelled as sample data.
- **Content:** an expert graph plus a checked question bank (`content/README.md`, `content/SOURCES.md`); translations by AI, checked in code, marked `machine`, none human-reviewed yet.
- **Not built yet:** worked examples, human review of questions and translations, answers that aren't a single number, a study with real learners.

## The demo

1. **The language moment:** a juror gets an entry problem in a class language they can't read (Turkish) and fails it. Edurism asks the same maths in their own language and they solve it. The result says: *"It's not the math. It's the language"*, and shows the words that blocked them; then the juror retries in the class language. The juror has just felt what a newcomer child feels.
2. **When it is the maths:** a learner gets a covered problem wrong in both languages. A few questions later the map shows the earlier concept where it broke; the learner reads the official standard for it, solves one practice question, then retries the original problem. *(Which concept and how many questions: say what the app shows.)*
3. **Honest coverage:** describe something that isn't maths, or a step with no exercises yet. Edurism says so, and offers covered neighbouring steps instead of showing unrelated sums.
4. **The numbers:** the benchmarks below, with their caveats.

---

## Does it work? (benchmark from the Python reference engine)

> **Which content:** the engine benchmark (n=500) and the LLM comparison (n=20) were run on the **v2 content** pack. The 1,000-learner robustness benchmark in the table below was run before v2, on an earlier derivative map; it tests the search strategy, not the content.
>
> **v2 content, 500 simulated learners** (engine's own noise model, `backend/benchmark/results/engine.json`): root and language both correct 85.4% (root 93.4%, language 89.6%), 9.2 questions on average.

**v1 history (not a current topic):** the table below is from v1, before the sourced v2 content. Derivatives are not a v2 topic; the run tests the search strategy, not today's content.

1,000 simulated learners who failed a derivative exercise, each with a known gap. Their answers are noisy: slips 5–15% and guesses 3–12%, deliberately different from the engine's own assumptions. 30% have a language barrier.

| Strategy (v1 derivative map) | Correct diagnosis (gap + language) | Questions (avg.) |
|---|---|---|
| **Edurism** | **82%** | **10.6** |
| Ask everything (2 questions per concept) | 82% | 32 |
| Gap finder without a language check | 62% | 8.8 |
| Naive walk back down the map | 39% | 6.7 |

- As accurate as asking everything, with about a third of the questions.
- Without the language check, every learner whose only problem was the language got a math diagnosis instead.
- **Honest limit:** simulated learners test the *search*, not the teaching. Next step: compare Edurism's diagnosis with a human tutor's on real learners.
- **Against an LLM doing the diagnosis** (20 simulated learners, v2 content pack): root and language both correct 90% (engine) vs 35% (Claude Haiku on Bedrock), with 0 vs about 12 model calls per diagnosis. Small sample, wide intervals: `backend/benchmark/results/comparison.md`.

---

## What already exists, and what's different

- **Already on the market:** adaptive gap diagnosis, e.g. ALEKS, Squirrel AI, IXL, and Eedi (diagnostic questions where each wrong answer maps to a misconception). This proves the approach works.
- **What we haven't found in any product:** separating *"doesn't know the concept"* from *"doesn't understand the language"*. It's an active research topic: an EDM 2026 paper (Pureco-Razo & Ceron-Ponce) says no existing educational AI system separates them for each answer (checked in `pitches/Reply/edurism_reply_sources.md`, N1–N2). The closest academic work, **"Mathe sicher können – multilingual"** (Universität Duisburg-Essen and TU Dortmund), uses machine-translated diagnostic tests for newcomers: we cite it as validation of the idea, not as a competitor.
- **Method:** the adaptive diagnosis builds on Knowledge Space Theory (Doignon & Falmagne 1985), the basis of ALEKS. Translating test items while keeping numbers and terms fixed, and checking every version, follows the ITC Guidelines for Translating and Adapting Tests (2nd ed., 2017).
- **What's different about Edurism:**
  1. it separates language from concept, by asking the same maths in two languages;
  2. its content is checked: an expert graph, openly licensed items, and AI-written questions whose answers code computes and a second AI pass confirms;
  3. it makes no AI calls during a session, so it's cheap, works offline and can explain its result.
- **"Isn't this ALEKS?"** *"ALEKS shows adaptive diagnosis works, and we build on the same theory. What we found no product doing is telling you whether you're failing because of the math or because of the language."*

---

## Risks and limits

- **The map is the weakest link.** If it's wrong, the diagnosis is wrong. Mitigation: the school map is an expert graph (the Math Coherence Map) and we only use its own links; the university map is an AI draft, checked in code and marked `ai_draft` until a tutor reviews it; the confidence is shown. Its links mean "builds towards", not a strict prerequisite.
- **Coverage is partial.** Not every concept has exercises yet (see the table in the root `README.md`); everything else gets an honest "not covered yet" screen. Answers must be a single number, so expressions, multiple choice and proofs are out.
- **A diagnosis runs on a slice of the map:** a session pack of at most 12 concepts around the start; a gap deeper than that shows up as the lowest concept in the pack.
- **Translations are machine-made.** They are checked in code, but no person has reviewed them yet. A bad translation would push the diagnosis towards "language", which is why human review of the prepared languages is the next step.
- **One root at a time.** A second gap shows up after the first is repaired, so the learner runs the diagnosis again.
- **Noise parameters are assumptions.** The benchmark varies them on purpose to test robustness.
- **Children and data:** no "you're X years behind" labels, only "your next step". No personal data is stored.
- **Not modelled:** dyscalculia, anxiety, visual impairment. We say so openly.
