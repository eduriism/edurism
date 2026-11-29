# Reply pitch — the two demo videos

> **Outdated:** the question-by-question tables below are for the old content (derivative, fractions, garden), which is no longer in the app. To record the videos, follow [`../VIDEO_RECORDING.md`](../VIDEO_RECORDING.md).

Two **silent, pre-recorded videos** played inside the slides while the presenter talks. Reply's jury said they prefer videos to a live demo. The real app stays open on the laptop, and the QR on slide 7 lets the jury try it on their phones.

Both use the **start flow**: on `/start` the student types or pastes the exercise they got wrong (with their answer) and picks their two languages; `POST /intake` reads it once and picks the starting exercise; then the probabilistic engine runs the diagnosis with no AI calls. Both use **English as the class language** and **Spanish as the language the student thinks in**, with `?demo=1` (seed 2026).

## Before recording

- **Freeze the content first.** The routes below were checked on 28 Nov with the engine the app ships and `content/content.json` as of commit `96fb00a`. Any change to the questions of these concepts changes the order. After the devs' last content change, ask for the routes to be re-checked before recording.
- If a question appears that isn't in the tables, or in another order, stop: something changed. Don't improvise answers.
- **Decide the interface language.** Picking Spanish as the thinking language switches the app's interface to Spanish. Either accept it (“it even talks to you in your language”) or ask the devs for a way to keep the interface in English for the recording.

**Type on `/start` (both videos)**, with the build that has `/intake` on (`VITE_INTAKE_ENABLED=1`).

> Find the derivative of f(x) = x/(x+1) − 1/x and calculate f'(2).

**Answer given:** `2/13` (the right answer is 13/36). `/intake` should return Leo's derivative exercise (`entry_derivative`, concept *the quotient rule*); the exercise screen shows it with the student's text under “What you wrote”.

## Video 1 · Student 1, the language case (`Reply-demo-1-language.mp4`, slide 3, about 30 s)

The persona: solid maths, but English sentences that start with “Suppose…” trip them up. Everything in Spanish, and every short English “Let… Calculate…” question, is right.

| # | Asked in | Question (as it should appear) | Type | Result |
|---|---|---|---|---|
| 1 | Spanish | ¿Qué número va en el recuadro? x/2 + x/3 = □x/6 | `5` | right |
| 2 | Spanish | Sea f(x) = x³. Calcula f'(2). | `12` | right |
| 3 | Spanish | Supón que u(2) = 3, u'(2) = 1, v(2) = 4 y v'(2) = 5. Sea f(x) = u(x) · v(x). Calcula f'(2). | `19` | right |
| 4 | Spanish | Sea f(x) = x/(x+1). Calcula f'(1). | `1/4` | right |
| 5 | English | Suppose u(1) = 2, u'(1) = 3, v(1) = 1 and v'(1) = 4. Let f(x) = u(x)/v(x). Calculate f'(1). | `3/4` | **wrong** |
| 6 | Spanish | Supongamos que u(1) = 2, u'(1) = 3, v(1) = 1 y v'(1) = 4. Sea f(x) = u(x)/v(x). Calcula f'(1). | `-5` | **right: the same question** |
| 7 | English | Calculate 4 − 9. | `-5` | right |
| 8 | English | Let f(x) = (x+2)/x. Calculate f'(2). | `-1/2` | right |
| 9 | English | Let f(x) = x/(x+1). Calculate f'(1). | `1/4` | right |
| 10 | English | Suppose g'(2) = 3 and h'(2) = 5. Let f(x) = g(x) + h(x). Calculate f'(2). | `15` | wrong |
| 11 | English | Suppose g'(1) = 4 and h'(1) = −1. Let f(x) = g(x) − h(x). Calculate f'(1). | `3` | wrong |

**Expected verdict:** “It's not the math. It's the language.” · **92%** · **11 questions** · the word: **Suppose → Supongamos**, then the retry in English.

**Needs from the devs:** today question 5 has no key terms, so the words screen would say it found no specific words. Ask them to add the key term `suppose` (en “Suppose”, es “Supongamos”, de “Es gilt”, tr “olsun”, each written as it appears in that question's text).

**Screen by screen:**
1. Landing → **Start**.
2. `/start`: language you think in **Spanish (Español)**, class language **English**; paste the derivative exercise and the answer `2/13` → submit.
3. Exercise screen (the exercise and “What you wrote”) → **Find my next step**.
4. Diagnosis: the 11 questions in the table above, typing exactly those answers → **Next** each time.
5. “Where do you think it broke?” → **Quotient rule** → **Show my next step**. (The result then says the maths there is fine and the words got in the way: a nice moment to hold.)
6. Result: “It's not the math. It's the language.”, 92% → **See the words**.
7. Words: **Suppose → Supongamos** → **Try again in English** → type `13/36` → “You solved it!”.

Button labels are the app's current English ones; if the redesign renames a button, click the one in the same place. If the interface switches to Spanish because the student thinks in Spanish, the labels are the Spanish ones in the same places.

**What to show:** the English exercise typed on `/start` and 2/13 → questions 1–4 fast (Spanish, all right) → question 5 wrong and question 6 right (hold both) → jump cut → the verdict with the confidence (hold about 3 s) → the word → the retry in English.

## Video 2 · Student 2, the maths case (`Reply-demo-2-maths.mp4`, slide 4, about 15 s)

Same exercise, same answer, same languages. The persona: reads English fine, but adds fractions top plus top, bottom plus bottom, in any language.

| # | Asked in | Question (as it should appear) | Type | Result |
|---|---|---|---|---|
| 1 | Spanish | ¿Qué número va en el recuadro? x/2 + x/3 = □x/6 | `2` | wrong |
| 2 | Spanish | Sea f(x) = x³. Calcula f'(2). | `12` | right |
| 3 | Spanish | Calcula 2/3 · 3/4. | `1/2` | right |
| 4 | Spanish | Calcula 2/5 + 1/10. | `3/15` | **wrong, in Spanish** |
| 5 | English | Calculate 2/3 · 3/4. | `1/2` | right |
| 6 | Spanish | Calcula 1/3 + 1/4. | `2/7` | **wrong, in Spanish** |
| 7 | English | Calculate 1/2 · 4/7. | `2/7` | right |
| 8 | English | Suppose u(1) = 2, u'(1) = 3, v(1) = 5 and v'(1) = −1. Let f(x) = u(x) · v(x). Calculate f'(1). | `13` | right |

**Expected result:** next step *Adding fractions* · **95%** · **8 questions** · the map · the three-step path (adding fractions → algebraic fractions → back to the quotient rule) · then the original exercise, solved with `13/36`.

**Needs from the devs:** the retry must be graded with the exercise's own answer (13/36). Today it is graded with another question's answer (−5), so typing 13/36 says “not yet”. For a pasted exercise, confirm what the retry shows.

**Screen by screen:**
1. Landing → **Start**.
2. `/start`: thinks in **Spanish**, class **English**; paste the derivative exercise and `2/13` → submit.
3. Exercise screen → **Find my next step**.
4. Diagnosis: the 8 questions in the table above → **Next** each time.
5. “Where do you think it broke?” → **Quotient rule** → **Show my next step**. (The result then says: the questions point to Adding fractions. The gap was lower than they thought.)
6. Result: “Your next step: Adding fractions.”, 95%, the map → **Start your steps**.
7. The path back, two exercises per step, then **Next step**:
   - Step 1, *Adding fractions: same denominator first*: `7/10` (1/2 + 1/5), `5/6` (2/3 + 1/6)
   - Step 2, *Adding algebraic fractions*: `3`, `3` (the numbers in the boxes)
   - Step 3, *Back to the quotient rule*: `-5/4`, `17/36` → **Try the original exercise**
8. Retry: type `13/36` → “You solved it!” (hold about 2 s).

Button labels are the app's current English ones; if the redesign renames a button, click the one in the same place.

**What to show:** the typed exercise → questions 4 and 6 (wrong even in Spanish) → jump cut → the result and the map → the three steps → the retry, solved (hold about 2 s).

## How to record

1. Browser in full screen, zoom so text reads from 5 m (125–150%), bookmarks bar hidden, notifications off.
2. 1920×1080, 30 fps, MP4 (H.264), no sound. Mac: ⌘⇧5 · Windows: Win+G or OBS · Linux: OBS.
3. Type the answers from the tables. Read the script aloud (muted) while recording, so the pauses fit the speech.
4. Slow mouse, no stray clicks. Trim start and end; keep the cleanest of a few takes.
5. Record the IMC videos in the same session (`../IMC/demo-videos.md`).

## Put them in the slides

- **Easiest:** save them as `slides/videos/Reply-demo-1-language.mp4` and `slides/videos/Reply-demo-2-maths.mp4` (exact names) and rebuild: `cd slides/source && node build-pptx.js project ../Reply-pitch-deck.pptx ../videos`. They go full-slide on slides 3 and 4. In PowerPoint, check Playback › Start: Automatically (or On Click).
- **By hand:** in `slides/Reply-pitch-deck.pptx`, on slides 3 and 4: Insert › Video › This Device, stretch to the full slide, start automatically, muted; delete the dashed placeholder box. Save.
- PDF backup: no video; tell the steps over slides 3 and 4.

## Where to keep them

Inside the PowerPoint, plus the MP4s on the laptop, a USB stick and a phone. Not in git (`*.mp4` in `.gitignore`, or Git LFS). They can double as the submission's demo video.

## Check

- [ ] Content frozen and routes re-checked after the devs' last change.
- [ ] The Spanish of every question in both tables read by a Spanish speaker.
- [ ] Both play inside the PowerPoint, in presentation mode, without internet.
- [ ] Every frame is readable from the back of the room.
- [ ] The numbers and the word on screen match the script (eleven questions, 92%, “Suppose”; eight questions, 95%). If not, change `script.md` and the slide notes to what the video shows.
- [ ] Re-record if the app changes.
