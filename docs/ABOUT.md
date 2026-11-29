# Edurism

**Find where learning broke. Grow from there.**

## Inspiration

Some of us are international students. We know what it's like to fail an exercise without knowing why. Was it the math, or the language it was written in? One of us has tutored for years and sees the same thing with children: the mistake shows up in this year's topic, but the cause is a concept from years earlier.

A good tutor spends the first few sessions finding that cause. Most learners never get those sessions. They re-study the wrong thing, or get labelled "weak at math" when the real problem was the language.

## What it does

When a learner fails an exercise, Edurism asks a few short questions and finds two things:

- **Where their knowledge broke:** the earliest concept on the map that the learner hasn't mastered yet.
- **Whether the problem is the math or the language** of the exercise.

Then it shows the next step. That's either the words that blocked them, translated, before they try again in the class language, or the earlier concept on the map where their knowledge broke: what the official standard says it means, one practice question, and then the original exercise again.

The learner solves every question. Edurism never hands out answers. It only decides what to ask next.

For teachers and tutors, it shows where a group tends to break, and which learners need language support rather than more math.

## How it works

- **A map of concepts:** for school and high school, the whole Math Coherence Map (Student Achievement Partners, via the Learning Commons Knowledge Graph); for university, a map drafted with AI and checked in code. The learner pastes the problem they got wrong, or says what they struggle with, in any language; Edurism places it on the map and the learner confirms. If a step has no exercises yet, or it isn't maths, Edurism says so.
- **Halving the suspects:** each answer rules out part of the map, and Edurism picks the question that tells it the most. A diagnosis takes at most 12 questions.
- **The same question in your language:** if a learner fails in the class language, Edurism asks the same question in their own language. If they solve it, the problem is the language, not the math.

## Where AI fits

AI never decides an answer. Offline, AI writes short text-only questions, drafts the university map and translates; code computes every answer with sympy, a second AI pass must solve each question to the same value, and a linter rejects long, visual or multi-part items. Online, AI is used once at the start to place the learner's problem on the map, and to translate into languages we haven't prepared. Translations are always labelled "auto-translated", and code checks every one: same numbers, same maths, same key terms, and the answer never comes from the model.

During a diagnosis there are no AI calls. The search runs in the browser, so it's instant, works offline, costs almost nothing per learner and gives the same result every time. It can also explain why it reached that result.

## Who it's for

- **Students** who failed an exercise and don't know why, especially in their first semester or studying in a second language.
- **Teachers and tutors** who have many learners and no time for one-to-one diagnosis.
- **Children** learning math in a language they're still learning, and the schools and charities that support them.

There are no accounts and no personal data. It runs in any browser.

## How we built it

The frontend is React and TypeScript, and the diagnosis engine runs in the browser. A Python twin of the engine runs the benchmark, and a parity test keeps the two identical. The expert graph and the imported questions are openly licensed (credits on `/credits` and in `content/SOURCES.md`). Amazon Bedrock writes and translates, and code checks every output before it is used.

## Challenges

- **Noisy answers:** learners make careless mistakes and lucky guesses, so the engine has to tell the math from the language without trusting any single answer.
- **Trustworthy content:** a wrong question gives a wrong diagnosis. Our first version used unchecked AI-written questions; we removed all of them. The question bank is now rebuilt with answers computed by code, a second AI pass that must agree, and lint rules that reject anything long, visual or multi-part.

## Accomplishments

On the same 20 simulated learners, the engine got both the gap and the language right 90% of the time, against 35% for Claude Haiku doing the diagnosis itself, with 0 instead of about 12 model calls per diagnosis (v2 content pack; simulated learners test the search, not the teaching; details in `backend/benchmark/results/comparison.md`). Earlier, on a derivative map (before the rebuild), we tested the engine on simulated learners with known gaps. It was as accurate as asking every question on the map, with about a third of the questions. Without the language check, every learner whose only problem was the language got a math diagnosis instead.

## What's next

- Compare Edurism's diagnosis with a human tutor's on real learners.
- Pilot it in a university tutorial and in a tutoring programme.
- Add worked examples and more topics, from curated, licensed material, and have tutors review the generated questions and the university map.
- Have people review the translations of the prepared languages.
