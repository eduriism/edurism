# Edurism: roadmap

**Where we are:** a working prototype, built at hackaTUM 2026. It has the diagnosis engine (in the browser, no AI call during a diagnosis), an open-ended start with intake, a merged concept graph with a checked question bank, on-demand translation, a simulated teacher view and a benchmark against an LLM diagnoser. What is built and what is not: the root [`README.md`](../README.md).

---

## Next: pilot (the first 1–3 months after the hackathon)

- **Validate the diagnosis against humans.** Compare Edurism's root-concept and language verdicts with an experienced tutor's diagnosis on real learners. This is the key metric.
- **Pilot with university tutorials:** one first-semester math course, tutors use the teacher view before sessions.
- **Pilot with education charities:** free tutoring and newcomer programmes use it as a first-session diagnosis. Any number of charities can join without integration work.
- **Community-reviewed languages:** native speakers review machine translations, which then move from `machine` → `reviewed`.
- **Measure the repair:** does the retry success rate rise after the repair path? Do learners repaired at the root do better on the next exercise sheet?

## Later: scale (3–12 months)

- **Any course → a map:** tutors paste a syllabus or lecture notes, AI drafts the concept map and questions, and a human reviews before publishing.
- **More subjects:** physics, chemistry, programming fundamentals. The engine stays the same; only the map changes.
- **Multiple roots:** handle more than one gap in a single session.
- **Offline and paper modes:** a printable diagnosis for classrooms without devices, with answers entered later.
- **Teacher tools:** class-level reports over time, export, and optional connection to course platforms (e.g. Moodle).
- **Accessibility:** a screen-reader-first mode, with read-aloud questions and spoken answers.
- **Open content:** publish reviewed maps and questions under an open licence so charities can reuse and extend them.

## Principles that don't change
- The learner solves every step. Edurism never hands out answers.
- No "you're X years behind" labels, only "your next step".
- No personal data needed to get a diagnosis.
- Cheap enough per learner that any charity can use it.
