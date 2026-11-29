# Recording the four demo videos (everything in one place)

For whoever records the videos. Daniel is asleep: this file is meant to be enough on its own. The details per question are in `IMC/demo-videos.md` and `Reply/demo-videos.md`; this file gives the order, the timing and the settings.

**The four videos**

| File name (exact) | Pitch | Slide | Length | Case |
|---|---|---|---|---|
| `IMC-demo-1-language.mp4` | IMC | 2 | **about 28 s** | Turkish class, thinks in English: “it's the language” |
| `IMC-demo-2-maths.mp4` | IMC | 4 | **about 20 s** | Turkish class, thinks in English: adding fractions |
| `Reply-demo-1-language.mp4` | Reply | 3 | **about 30 s** | English class, thinks in Spanish: “it's the English” |
| `Reply-demo-2-maths.mp4` | Reply | 4 | **about 15 s** | English class, thinks in Spanish: adding fractions |

All four are **silent**. The presenter talks over them live, so the timing below follows the speech: if a moment is on screen when its line is said, the video works.

---

## 0. Before you start (10 minutes)

**The app must have these, or the videos won't match the scripts** (`AFTER_CONTENT_FREEZE.md`, steps 1–4):

- [ ] Content frozen, and the routes re-checked: `python3 -B pitches/tools/check_video_routes.py` ends with **“4 of 4 routes match the pitch”** and no WARNING line.
- [ ] Deployed with `/intake` on (`VITE_INTAKE_ENABLED=1` in the web build).
- [ ] An **adding-fractions starting exercise** exists (needed by IMC video 2).
- [ ] Key term **`suppose`** on `deriv_quotient_1` (needed by Reply video 1's words screen).
- [ ] The retry is graded with the exercise's own answer: the garden says “solved” for `40`, the derivative for `13/36`.
- [ ] The fractions repair path stops at adding fractions for a fractions exercise (IMC video 2).
- [ ] Someone who reads Turkish has checked the cake problem in `IMC/demo-videos.md`. Nobody? Paste the English version: the exercise screen still shows the app's own text.

**If the checker says a route changed:** don't improvise. Follow the new table it prints (it uses the same student behaviour), and write the numbers the app shows (questions and %) in `pitches/VIDEO_NOTES.md`, so the scripts can be updated. Never type an answer just to force a verdict.

**Recording setup:**

- Browser: Chrome or Firefox, a **private window**, full screen (F11), bookmarks bar hidden, other tabs closed, notifications off.
- URL: the deployed web app with **`?demo=1`** (fixed seed 2026), e.g. `https://d2h3fdsl95u9lj.cloudfront.net/?demo=1`. Open a new private window for every take, so nothing from the last take is left over.
- **Zoom 125–150%**, so text reads from the back of a room. Check that the answer field and the buttons still fit on screen.
- Recorder: 1920×1080, 30 fps, MP4 (H.264), **no sound**. OBS (any OS), Mac ⌘⇧5 › “Record selected portion”, Windows Win+G, Linux OBS or SimpleScreenRecorder.
- Move the mouse slowly, no stray clicks, no typing mistakes on screen (redo the take instead).
- Interface language: when the student thinks in Spanish, the app may switch its interface to Spanish. If the app lets you keep it in English, do so for the Reply videos; otherwise record it in Spanish.

**How to make each video:** record one full, calm run (it will be 1–2 minutes), then cut it down to the length above in any editor (Clipchamp, iMovie, DaVinci Resolve, CapCut, or `ffmpeg`). Jump cuts are fine. You may speed up the plain stretches (typing, easy questions) up to 2×, never the moments marked **HOLD**. Record two or three takes and keep the cleanest.

---

## 1. IMC video 1, the language case (about 28 s)

Full steps and answers: `IMC/demo-videos.md`, video 1. Languages: thinks in **English**, class **Turkish**. Type on `/start` the Turkish garden exercise and the answer **26**.

| Video time | On screen | The presenter says over it |
|---|---|---|
| 0–4 s | **HOLD** the Turkish exercise typed on `/start` | “Anyone? Hard — but not because of the maths.” |
| 4–7 s | Exercise screen with the answer 26 | “A pupil answers 26. Wrong.” |
| 7–18 s | Jump cut through the questions. Keep on screen: **question 3** (Turkish, answer 20, wrong) → **question 4** (English, right); **question 6** (Turkish, 16, wrong) → **question 7** (English, 24, right) | “Edurism asks short questions, in Turkish and in the pupil's own language. Word problems in Turkish: wrong. The same in English: right.” |
| 18–24 s | **HOLD** the verdict: “It's not the math. It's the language.”, 94% | “Seven questions later, 94% sure: it's not the maths — it's the language.” |
| 24–28 s | The words: uzunluk, genişlik, alan, çevre, with English | “And here are the exact words to work on.” |

The reflection screen (“Where do you think it broke?”: pick **Rectangle word problems**) can be cut out.

## 2. IMC video 2, the maths case (about 20 s)

Full steps and answers: `IMC/demo-videos.md`, video 2. Same languages. Type the cake problem and the answer **2/7**.

| Video time | On screen | The presenter says over it |
|---|---|---|
| 0–3 s | The cake problem typed on `/start`, with 2/7 | “But sometimes it is the maths. This pupil is stuck on fractions.” |
| 3–7 s | Jump cut; keep **question 2** (English: 1/3 + 1/4, answer 2/7, wrong) | |
| 7–15 s | **HOLD** the result: “Your next step: Adding fractions.”, 95%, and the map of four concepts | “Six questions later, 95% sure: the gap is adding fractions — one third plus one quarter, two sevenths, even in English. That's maths, not language.” |
| 15–20 s | Step 1 of the path back, with its worked example (1/3 + 1/4 = 7/12) | “And the tutor knows where to start.” |

Reflection: **I'm not sure** (can be cut). The path must not show algebraic fractions or the quotient rule here.

## 3. Reply video 1, the language case (about 30 s)

Full steps and answers: `Reply/demo-videos.md`, video 1. Languages: thinks in **Spanish**, class **English**. Type the derivative exercise and the answer **2/13**. The student gets every English sentence that starts with “Suppose…” wrong, and everything else right.

| Video time | On screen | The presenter says over it |
|---|---|---|
| 0–4 s | The English exercise typed on `/start`, with 2/13 | “A student like me pastes in an exercise: wrong in English.” |
| 4–10 s | Questions 1–4, in Spanish, all right (speed up) | “In Spanish: right, right, right.” |
| 10–17 s | **HOLD** question 5 (English, “Suppose…”, answer 3/4, wrong) → question 6 (the same in Spanish, −5, right) | “In English: wrong. The same question in Spanish: right.” |
| 17–24 s | Jump cut over questions 7–11; **HOLD** the verdict: “It's the language”, 92% | “Eleven questions later, 92% sure: it's the English, not the maths —” |
| 24–30 s | The word: **Suppose → Supongamos**, then the retry in English with 13/36: “You solved it!” | “— and here's the word to work on, before trying again in English.” |

Reflection: **Quotient rule** (can be cut).

## 4. Reply video 2, the maths case (about 15 s)

Full steps and answers: `Reply/demo-videos.md`, video 2. Same exercise, answer and languages. The student adds fractions top plus top, bottom plus bottom, in any language.

| Video time | On screen | The presenter says over it |
|---|---|---|
| 0–3 s | The exercise typed on `/start`, with 2/13 | “Sometimes it is the maths. Wrong in English —” |
| 3–7 s | **Question 4** (Spanish: 2/5 + 1/10, 3/15, wrong) and **question 6** (Spanish: 1/3 + 1/4, 2/7, wrong) | “— and the fractions are wrong in Spanish too. So it's not the language.” |
| 7–11 s | **HOLD** the result: “Your next step: Adding fractions.”, 95%, the map | “The gap is adding fractions —” |
| 11–15 s | The three steps, fast (answers in `Reply/demo-videos.md`), then the retry with 13/36: “You solved it!” (hold about 2 s) | “— and here's the way back.” |

Reflection: **Quotient rule** (can be cut).

---

## 5. When they're done

- [ ] Each video is close to its length (±3 s), silent, 1920×1080, and every number on screen is readable at a glance.
- [ ] The numbers on screen are the ones in the tables (7 questions / 94%; 6 / 95%; 11 / 92%; 8 / 95%). Any difference goes into `pitches/VIDEO_NOTES.md`.
- [ ] Files named exactly as in the first table.
- [ ] **Not in git** (videos are big): put them in the team's shared drive and send the link to Daniel. For the Reply PowerPoint build, also copy the two Reply videos into `pitches/Reply/slides/videos/` locally (that folder stays out of git).
- [ ] Keep the raw recordings too, in case a cut needs redoing.

Daniel puts them into the PowerPoints in the morning (slides 2 and 4 for IMC; 3 and 4 for Reply: Insert › Video, full slide, start automatically, muted).
