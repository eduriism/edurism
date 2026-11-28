# Edurism: product roadmap

## Now: hackathon MVP (deadline Sun 29 Nov, 06:00)

| When | Milestone | Done when |
|---|---|---|
| **Now → 12:30** | Setup | Repo cloned by everyone; `content/` format agreed; AWS + OpenRouter keys working locally; `frontend` starts and `backend` `/health` answers |
| **Sat 15:00** | **End-to-end with dummy data** | Onboarding → entry → questions → reflection → result → repair → retry all click through |
| **Sat 18:00** | **Core done** | Real map (~20 concepts); ~60 questions in DE/EN/TR/ES; TS engine matches Python on the parity test; both outcomes work |
| **Sat 20:00** | **User testing** | 5–8 people tested (international students plus a tutor); quotes in `docs/TESTING.md` |
| **Sat 23:00** | **All Reply levels + cloud** | `/translate` live with cache; LLM baseline numbers in; teacher view; deployed on AWS |
| **Sun 01:00** | **Extras** (only if everything above is done) | Live map generation from syllabus text; RTL polish |
| **Sun 03:00** | **Code freeze** | `main` deployed and tagged `v0.1-hackatum` |
| **Sun 03:30** | **Backup video** | Both outcomes recorded |
| **Sun 04:00–05:15** | **Pitch rehearsal** | Both 3-minute pitches, 3 runs each with a timer |
| **Sun 05:30** | **Submit** | Submitted before 06:00, with a buffer |

**If behind, cut in this order:** live map generation → on-demand translation (keep the prepared languages) → teacher view polish → RTL.
**Never cut:** both outcomes, the retry, user testing, rehearsal.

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
