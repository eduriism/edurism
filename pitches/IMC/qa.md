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
“An LLM can grade one answer, but it doesn’t plan which question to ask next to separate maths from language — our engine computes that, with a probability you can check. It also means no AI calls during a session: cheaper, private, and the same answers always give the same diagnosis. We only use AI ahead of time, to translate questions, and we cache the translations.”

### 8. Where does the map of concepts come from?
“From an expert graph: the Math Coherence Map by Student Achievement Partners, openly licensed. Each concept, what it builds towards, and at least two short questions per concept, all taken from openly licensed sources — AI only translates them. Today it covers three topics: conditional probability, linear equations and area of rectangles. For The Bridge we’d align it with the Dutch 1F level they already teach to.”
*Counts: `content/sources/README.md` and `content/sources/QUESTIONS.md`; credits: `content/SOURCES.md`.*

### 9. What data do you keep about minors?
“The diagnosis runs in the browser and needs no account and no name. A pilot would run under a data agreement with The Bridge and the consent they already ask from parents.”
*[confirm with the devs what the app stores, and where]*

### 10. What does it cost, and how does it scale?
“Almost nothing per diagnosis, because the engine runs on the pupil’s device. Server costs are hosting, plus translating each new question once — translations are cached. So cost grows with the size of the question bank, not with the number of pupils.”

### 11. What’s real and what’s simulated?
“Real: the app, the engine and the diagnoses you saw. The demo uses a fixed seed and scripted answers so it’s repeatable. Simulated: the benchmark learners. Testing with real pupils is the next step.”

## Questions worth preparing next

- How long does one diagnosis take? *[time it in the app]*
- What happens after the diagnosis: who teaches the gap? *(v2: the app shows the official standard for the gap concept and one practice question, then the retry; teaching it is the tutor's job, and worked examples are planned.)*
- What if the pupil can’t read well in their home language either? *(audio is a possible next step)*
- How do you make questions in many languages, and who checks them? *(The questions come from openly licensed sources in English; AI translates them; code checks every translation: same numbers, same key terms, answer unchanged. No person has reviewed the translations yet.)*
- Doesn’t translating the test just make it easier? *(No: dual-language test booklets did not raise scores (Abedi et al. 2006, CRESST TR 702). We use the pupil’s language to diagnose, then they retry in the class language. Source: section 7 of `edurism_imc_sources.md`.)*
- What if the pupil’s topic isn’t covered? *(The app says “We don’t cover this topic yet” and lists the three it covers. It never shows unrelated sums.)*
- Why would The Bridge pay for this, or who would? *(it’s free to run; the question is who maintains the content)*
