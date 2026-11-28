# IMC pitch — Q&A (2 minutes)

Each answer is 15–20 seconds. Answer, give one fact, stop. Source IDs refer to `edurism_imc_sources.md`.

**If you don’t know:** “We haven’t tested that yet — here’s how we would.” Never invent a number.

## For the presenter

### 1. Have you talked to The Bridge?
“Not yet. We built this from what they publish: their website and the trial of their programme. We’d love an intro to test it with their tutors.”
*Backing: B12 (they say they’re always looking for new partners). Don’t imply any contact or partnership.*

### 2. What if the pupil only speaks Dutch?
“Then the other version is the same sum without words — exactly how the trial of their programme measured it, with a test without text. That’s our next step; it isn’t built yet.”
*Backing: B4.*

### 3. Would this work in Haiti right now?
“The language problem is real there: Bon Timoun’s lessons are in Creole and French, and 95% of Haitians are fluent only in Creole. But their priority today is keeping children safe and fed. We’d only go there with them, with an offline version, and with the Creole checked by native speakers.”
*Backing: C3, H3, C4, C5. Don’t use violence figures.*

### 4. Isn’t the gap between 0.44 and 0.72 just because word problems are harder?
“Partly, yes: word problems also ask you to turn a story into a sum. That’s exactly why we never diagnose from one wrong answer: we test the same maths with and without the language, pupil by pupil.”
*Backing: B5. The researchers expected language to be an obstacle for some pupils; don’t claim the whole gap is language.*

### 5. What about Weekendschool?
“IMC’s Weekendschool pupils face the same language gap, and Edurism could serve them. But their programme is about motivation and careers, not maths tutoring, so The Bridge is where the problem is clearest.”
*Don’t say Weekendschool works with newcomers: that programme stopped in Sept 2024.*

### 5b. Can we try it?
“Of course — it’s open on this laptop.” Hand it over on Pupil 1’s first question.
*Why: the demo was videos for time; offering the real app shows it works.*

## For a developer

### 6. How do you know it’s right?
“We benchmarked it on 1,000 simulated learners, 30% with a language barrier, with answer noise deliberately different from what the engine assumes. It gets the full diagnosis right 82% of the time with about 10 questions — as well as asking all 32. We haven’t tested it with real pupils yet; that’s the first step of a pilot, measured against tutors’ judgement.”
*Backing: `evidence/benchmark/` (also 92.6% correct root concept). Limits to admit if asked: with two gaps at once, asking everything is more accurate (77.3% vs 71.2%, with three times the questions); the benchmark map goes up to a university target, not The Bridge’s 1F level.*

### 7. Why not just use an LLM?
“We measured it. On the same 20 simulated learners, an LLM choosing the questions got the full diagnosis right 40% of the time, our engine 75% — and the LLM needed about 11 calls and 14 seconds per diagnosis, our engine none. So we use AI only before the diagnosis, where it’s good: reading the problem the pupil types, and translating questions. Code checks both. The diagnosis itself is maths you can check, and the same answers always give the same result.”
*Backing: `backend/benchmark/results/comparison.md` (Claude Haiku 5.5 on Bedrock, n=20, wide intervals: say “on 20 learners”). Cost: USD 0.0017 per LLM diagnosis vs 0.*

### 8. Where does the map of concepts come from?
“It’s a prerequisite graph: each concept, what it builds on, and a few short questions per concept in the class language and the pupil’s language. People decide the map, not an AI [if the devs import it: new school topics follow the Coherence Map, an open map of prerequisites built by curriculum experts, Q1]. For The Bridge we’d align it with the Dutch 1F level they already teach to.”
*The fractions-to-derivatives part was built by our team; the Coherence Map covers school maths, not calculus. Bank size: fill from `../AFTER_CONTENT_FREEZE.md` step 1.*

### 9. What data do you keep about minors?
“No account and no name. The problem the pupil types is read once to find where to start, and never logged; the pupil’s answers never leave the browser. A pilot would run under a data agreement with The Bridge and the consent they already ask from parents.”

### 10. What does it cost, and how does it scale?
“Almost nothing per diagnosis, because the engine runs on the pupil’s device. Per session there is one small AI call to read the problem; translating a question is paid once and cached; the diagnosis itself makes no AI calls. So cost grows with the question bank, not with the number of pupils.”

### 11. What’s real and what’s simulated?
“Real: the app, the step that reads the typed problem, the engine and the diagnoses you saw. The demo uses a fixed seed and scripted answers so it’s repeatable. Simulated: the benchmark learners. Testing with real pupils is the next step.”

### 11b. Where do the questions come from?
“Each concept has a few short questions with one exact answer, in several languages, and code checks every answer and every translation before it reaches the app. New topics use openly licensed questions [Q5], and some word problems come with translations made by people [Q4].”
*Only say “openly licensed” and “made by people” for what the devs actually added (`content/SOURCES.md`). If the seed questions were drafted with AI assistance, say so if asked: “drafted with AI help, every answer verified by code, pending teacher review”. Never “no AI-written questions”.*

### 12. What if a topic isn’t there?
“Then Edurism says it couldn’t find a topic it covers, and offers the examples. It never makes up questions on the spot: every question in a diagnosis comes from our checked bank. Adding a topic means adding its prerequisites and a few checked questions.”
*[confirm the topics at the freeze: fractions to derivatives, plus whatever the devs add.]*

### 13. So where is the AI?
“Two kinds. The engine itself is probabilistic AI: it picks every question — the one expected to tell us the most — and decides when it’s sure. A language model only works before the diagnosis: it reads the problem you type, once, to pick where to start, and it translates questions, once. Code checks both. No language-model call during a diagnosis.”

## Questions worth preparing next

- How long does one diagnosis take? *[time it in the app: six to seven questions in the demo routes]*
- What happens after the diagnosis: who teaches the repair path?
- What if the pupil can’t read well in their home language either? *(audio is a possible next step)*
- How do you make questions in many languages, and who checks them?
- Why would The Bridge pay for this, or who would? *(it’s free to run; the question is who maintains the content)*
