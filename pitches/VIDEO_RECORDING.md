# Recording the four demo videos: general instructions

For whoever records the demo videos. The content changed (new topics: conditional probability, linear equations, area), so there is no fixed question-by-question script any more. Instead, each video has a **story** it must show, a **length**, and **moments that must be on screen** when the presenter says a line. Answer the app's questions **as a consistent student** (rules below), whatever questions it asks, and **write down what the app shows** so the presenter's lines can be updated.

## The four videos

| File name (exact) | Pitch, slide | Length | Classroom language → student thinks in | Topic to use | Story |
|---|---|---|---|---|---|
| `IMC-demo-1-language.mp4` | IMC, slide 2 | **about 28 s** | **Turkish** → **English** | Area (the window problem) | Fails in Turkish, solves the same maths in English: “it's the language”, with the words |
| `IMC-demo-2-maths.mp4` | IMC, slide 4 | **about 20 s** | **Turkish** → **English** | Linear equations (or area) | Fails in **both** languages: a real maths gap, shown on the map, with the first step back |
| `Reply-demo-1-language.mp4` | Reply, slide 3 | **about 30 s** | **English** → **Spanish** | Conditional probability | Fails in English, right in Spanish, the same question in both: “it's the English”, with the words, then the retry |
| `Reply-demo-2-maths.mp4` | Reply, slide 4 | **about 15 s** | **English** → **Spanish** | Conditional probability (or linear equations) | Fails in English **and** in Spanish: a maths gap lower down the map, and the way back |

All four are **silent**: the presenter talks over them live. Use the app's own topics: type the topic's problem on the start screen (or pick its example card if typing a problem doesn't work).

## How to answer: be one consistent student per video

Decide who the student is **before** you start, and answer every question by that rule. Never answer just to force a verdict: the jury may ask, and the numbers must be real.

- **Language student** (IMC 1, Reply 1): knows the maths. **Right** on every question in their own language, and on questions with almost no words (a bare calculation) in any language. **Wrong** on questions in the classroom language that have real sentences to read. When wrong, type a plausible mistake (e.g. the number you'd get by misreading the question), not nonsense.
- **Maths student** (IMC 2, Reply 2): reads both languages fine but has **one gap**, e.g. calculating with fractions, or ratios and percentages. **Wrong** on every question that needs that skill, **in both languages**; **right** on everything else. Use the typical mistake (for fractions: add tops and bottoms, 1/3 + 1/4 = 2/7).

If the verdict doesn't come out as the story says (for example, the language student gets “no gap found”), don't fake it: record another take with the same rule, or a different topic, and note what happened.

## Before you record

- The app works end to end on the deployed URL: start screen → exercise → questions → “Where do you think it broke?” → result → path back or words → retry.
- Open the app with `?demo=1` (fixed seed: the same answers give the same run) in a **new private window for every take**.
- Browser full screen (F11), bookmarks bar hidden, notifications off, **zoom 125–150%** so text reads from the back of a room.
- Recorder: 1920×1080, 30 fps, MP4 (H.264), **no sound**. OBS (any OS), Mac ⌘⇧5, Windows Win+G, Linux OBS or SimpleScreenRecorder.
- Do one calm full run first (no recording) to see which questions come. Then record.
- Record a full run (1–2 minutes), then cut it to the length above in any editor (Clipchamp, iMovie, DaVinci Resolve, CapCut). Jump cuts are fine; you may speed up easy stretches up to 2×, never the moments marked **HOLD**. Keep two or three takes.
- If the interface switches to Spanish when the student thinks in Spanish, keep it in English if the app allows; otherwise that's fine.

## What each video must show, second by second

The “presenter says” column is the speech; the bracketed parts are filled in from what your video shows.

### IMC 1 · language (about 28 s)

| Time | On screen | Presenter says |
|---|---|---|
| 0–4 s | **HOLD** the exercise in Turkish (the window problem) | “Anyone? Hard — but not because of the maths.” |
| 4–7 s | The pupil's wrong answer | “A pupil answers [answer]. Wrong.” |
| 7–18 s | Questions: at least one **word problem in Turkish answered wrong**, then **the same kind of problem in English answered right** (keep both on screen ~2 s each) | “Edurism asks short questions, in Turkish and in the pupil's own language. Word problems in Turkish: wrong. The same in English: right.” |
| 18–24 s | **HOLD** the verdict “it's the language” with the confidence % | “[N] questions later, [X]% sure: it's not the maths — it's the language.” |
| 24–28 s | The words that blocked the pupil, with their English translation | “And here are the exact words to work on.” |

### IMC 2 · maths (about 20 s)

| Time | On screen | Presenter says |
|---|---|---|
| 0–3 s | The problem the pupil is stuck on | “But sometimes it is the maths. This pupil is stuck on [topic].” |
| 3–7 s | A question on the gap answered wrong **in English** (the pupil's own language) | |
| 7–15 s | **HOLD** the result: the next step (the gap), the confidence %, the map | “[N] questions later, [X]% sure: the gap is [gap] — even in English. That's maths, not language.” |
| 15–20 s | The first step of the path back | “And the tutor knows where to start.” |

### Reply 1 · language (about 30 s)

| Time | On screen | Presenter says |
|---|---|---|
| 0–4 s | The exercise typed in English, with the wrong answer | “A student like me pastes in an exercise: wrong in English.” |
| 4–10 s | First questions in Spanish, answered right (speed up) | “In Spanish: right, right, right.” |
| 10–17 s | **HOLD** an English question answered **wrong**, then **the same question in Spanish answered right** | “In English: wrong. The same question in Spanish: right.” |
| 17–24 s | **HOLD** the verdict “it's the language” with the confidence % | “[N] questions later, [X]% sure: it's the English, not the maths —” |
| 24–30 s | The word(s) to work on with the Spanish translation, then the retry in English, solved | “— and here's the word to work on, before trying again in English.” |

### Reply 2 · maths (about 15 s)

| Time | On screen | Presenter says |
|---|---|---|
| 0–3 s | The exercise typed in English, with the wrong answer | “Sometimes it is the maths. Wrong in English —” |
| 3–7 s | One or two questions on the gap answered wrong **in Spanish** | “— and wrong in Spanish too. So it's not the language.” |
| 7–11 s | **HOLD** the result: the gap, the confidence %, the map | “The gap is [gap] —” |
| 11–15 s | The path back (fast), and the retry if the app has one | “— and here's the way back.” |

## Write this down for each video (send it to Daniel)

Put it in `pitches/VIDEO_NOTES.md` or in the team chat, one block per video:

- Topic, classroom language, thinking language.
- The exercise and the wrong answer typed at the start.
- Number of questions and the confidence % shown on the result.
- The verdict, and the gap concept's name exactly as the app shows it (maths videos).
- The words shown on the words screen, with their translations (language videos).
- Anything that didn't go as the story says.

Daniel puts these into the speaker notes (the bracketed parts above) before rehearsing.

## When they're done

- [ ] Each video is close to its length (±3 s), silent, 1920×1080, and every number on screen readable.
- [ ] Files named exactly as in the first table.
- [ ] **Not in git** (they're big): upload them to the team's shared drive and send Daniel the link, with the notes above.
- [ ] Keep the raw recordings too, in case a cut needs redoing.

Daniel puts them into the PowerPoints: IMC slides 2 and 4, Reply slides 3 and 4 (Insert › Video, full slide, start automatically, muted).
