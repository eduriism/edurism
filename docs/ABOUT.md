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

- **A map of concepts from an expert graph:** which ideas build towards which, taken from the Math Coherence Map (Student Achievement Partners, via the Learning Commons Knowledge Graph). Today it covers three topics: conditional probability, solving linear equations and area of rectangles. For anything else, Edurism says honestly that it doesn't cover that topic yet.
- **Halving the suspects:** each answer rules out part of the map, and Edurism picks the question that tells it the most. A diagnosis takes at most 12 questions.
- **The same question in your language:** if a learner fails in the class language, Edurism asks the same question in their own language. If they solve it, the problem is the language, not the math.

## Where AI fits

AI only translates. Every question comes from a cited, openly licensed source (Illustrative Mathematics curricula and the GSM8K dataset; any change is marked), and the map comes from an expert graph: no AI writes questions, answers or explanations. AI translates what learners read into other languages, always labelled "auto-translated", and code checks every translation: same numbers, same maths, same key terms, and the answer never comes from the model.

During a diagnosis there are no AI calls. The search runs in the browser, so it's instant, works offline, costs almost nothing per learner and gives the same result every time. It can also explain why it reached that result.

## Who it's for

- **Students** who failed an exercise and don't know why, especially in their first semester or studying in a second language.
- **Teachers and tutors** who have many learners and no time for one-to-one diagnosis.
- **Children** learning math in a language they're still learning, and the schools and charities that support them.

There are no accounts and no personal data. It runs in any browser.

## How we built it

The frontend is React and TypeScript, and the diagnosis engine runs in the browser. A Python twin of the engine runs the benchmark, and a parity test keeps the two identical. The content is curated from openly licensed sources (credits in `content/SOURCES.md`). Amazon Bedrock translates it, and code checks every translation before it is used.

## Challenges

- **Noisy answers:** learners make careless mistakes and lucky guesses, so the engine has to tell the math from the language without trusting any single answer.
- **Trustworthy content:** a wrong question gives a wrong diagnosis. Our first version used AI-written questions; we removed all of them and rebuilt the content from cited, openly licensed sources, with AI used only to translate.

## Accomplishments

We tested the engine on simulated learners with known gaps (on our earlier content, before the curated rebuild). It was as accurate as asking every question on the map, with about a third of the questions. Without the language check, every learner whose only problem was the language got a math diagnosis instead.

## What's next

- Compare Edurism's diagnosis with a human tutor's on real learners.
- Pilot it in a university tutorial and in a tutoring programme.
- Add repair paths and more topics, from curated, licensed material.
- Have people review the translations of the prepared languages.
