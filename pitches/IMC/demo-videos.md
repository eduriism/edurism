# IMC pitch — the two demo videos

> **Outdated:** the question-by-question tables below are for the old content (derivative, fractions, garden), which is no longer in the app. To record the videos, follow [`../VIDEO_RECORDING.md`](../VIDEO_RECORDING.md).

The demo is two **silent, pre-recorded videos** played inside the slides while the presenter talks over them. A live demo doesn’t fit in 3 minutes. The real app stays open on the laptop so the jury can try it after the pitch.

Both videos use the **start flow**: on `/start` the pupil types the problem they’re stuck on (with their answer) and picks their two languages; `POST /intake` reads it once and picks the starting exercise; then the probabilistic engine runs the diagnosis with no AI calls.

## Before recording

- Use the deployed build with `/intake` switched on (`VITE_INTAKE_ENABLED=1` at build time), opened with `?demo=1` (seed 2026), in a private window.
- **Freeze the content first.** The routes below were checked on 28 Nov with the engine the app ships and `content/content.json` as of commit `96fb00a`. Any change to the questions of these concepts changes the order. After the devs’ last content change, ask for the routes to be re-checked (the check script runs in a second) before recording.
- If a question appears that isn’t in the tables below, or in another order, stop: something changed. Don’t improvise answers, or the verdict and numbers on the slides won’t match.

## Video 1 · Pupil 1, the language case (`IMC-demo-1-language.mp4`, slide 2, about 28 s)

**Languages:** thinks in **English**, class in **Turkish** (the jury can read the English questions).
**Type on `/start`:** the garden exercise in Turkish, with the answer:

> Dikdörtgen biçimindeki bir bahçenin uzunluğu 8 m, genişliği 5 m'dir. Bahçenin alanı kaç m²'dir?

**Answer given:** `26` (the perimeter, not the area). `/intake` should return the garden exercise (`entry_rectangle`, concept *area of a rectangle, word problem*). The exercise screen shows it, with the pupil’s text under “What you wrote”.

| # | Asked in | Question (as it should appear) | Type | Result |
|---|---|---|---|---|
| 1 | English | Rectangle: a = 9, b = 6. Calculate A = a · b. | `54` | right |
| 2 | English | A rug has a length of 5 m and a width of 3 m. What is its area in m²? | `15` | right |
| 3 | Turkish | Bir odanın uzunluğu 6 m, genişliği 4 m'dir. Odanın çevresi 20 m'dir. Odanın alanı kaç m²'dir? | `20` | wrong (took the perimeter) |
| 4 | English | A rectangular flower bed has an area of 32 m² and a length of 8 m. What is its width in m? | `4` | right |
| 5 | Turkish | 7 · 8 işlemini hesapla. | `56` | right (no words, no problem) |
| 6 | Turkish | Bir halının uzunluğu 5 m, genişliği 3 m'dir. Halının alanı kaç m²'dir? | `16` | wrong |
| 7 | English | A room has a length of 6 m and a width of 4 m. Its perimeter is 20 m. What is its area in m²? | `24` | right |

**Expected verdict:** “It’s not the math. It’s the language.” · **94%** · **7 questions** · words: uzunluk (length), genişlik (width), alan (area), çevre (perimeter).

**Screen by screen:**
1. Landing → **Start**.
2. `/start`: language you think in **English**, class language **Turkish**; paste the Turkish garden exercise and the answer `26` → submit.
3. Exercise screen (the exercise and “What you wrote”) → **Find my next step**.
4. Diagnosis: the 7 questions in the table above, typing exactly those answers → **Next** each time.
5. “Where do you think it broke?” → **Rectangle word problems** → **Show my next step**. (The result then says the maths there is fine and the words got in the way.)
6. Result: “It's not the math. It's the language.”, 94% → **See the words**.
7. Words: uzunluk, genişlik, alan, çevre, each with its English translation. Optional ending: **Try again in Turkish** → type `40` → “You solved it!”.

Button labels are the app's current English ones; if the redesign renames a button, click the one in the same place.

**What to show:** the Turkish exercise typed on `/start` (hold about 3 s) → the exercise screen with the answer 26 → jump cut through the questions (keep 3 → 4 and 6 → 7 on screen: Turkish wrong, English right) → the verdict with the confidence (hold about 3 s) → the words.

## Video 2 · Pupil 2, the maths case at 1F level (`IMC-demo-2-maths.mp4`, slide 4, about 20 s)

**Languages:** the same classroom: thinks in **English**, class in **Turkish**.
**Type on `/start`:** a fraction word problem. English version, and a draft Turkish version that **a native speaker must check** before recording:

> A cake recipe uses 1/3 of a cup of milk and 1/4 of a cup of water. How many cups of liquid is that in total?
>
> *(draft)* Bir kek tarifinde 1/3 bardak süt ve 1/4 bardak su kullanılıyor. Toplam kaç bardak sıvı kullanılıyor?

**Answer given:** `2/7` (added tops and bottoms). `/intake` should return an adding-fractions exercise. **That exercise doesn’t exist yet:** today the content has only two starting exercises (the derivative and the garden). The devs must add one with concept `frac_add` (for example this cake problem, answer `7/12`, attempt `2/7`), or `/intake` can’t land here.

| # | Asked in | Question (as it should appear) | Type | Result |
|---|---|---|---|---|
| 1 | English | Which number goes in the box? 18/24 = 3/□ | `4` | right |
| 2 | English | Calculate 1/3 + 1/4. | `2/7` | wrong, even in English |
| 3 | Turkish | Kutunun içine hangi sayı gelir? 18/24 = 3/□ | `4` | right |
| 4 | Turkish | 3/4 kesrini paydası 20 olacak şekilde yeniden yazın. Yeni pay kaçtır? | `15` | right, in Turkish |
| 5 | English | Calculate 2/5 + 1/10. | `3/15` | wrong |
| 6 | Turkish | Kutunun içine hangi sayı gelir? 2/3 = □/12 | `8` | right |

**Expected result:** next step *Adding fractions* · **95%** · **6 questions** · the map of four concepts (multiplication, what a fraction is, equivalent fractions, adding fractions) · the path back: *Adding fractions: same denominator first*, with the worked example 1/3 + 1/4 = 7/12.

**Screen by screen:**
1. Landing → **Start**.
2. `/start`: thinks in **English**, class **Turkish**; paste the (checked) Turkish cake problem and the answer `2/7` → submit.
3. Exercise screen → **Find my next step**.
4. Diagnosis: the 6 questions in the table above → **Next** each time.
5. “Where do you think it broke?” → **I'm not sure** → **Show my next step**. (The result then says: now you know where to start.)
6. Result: “Your next step: Adding fractions.”, 95%, the map of four concepts → **Start your steps**.
7. Step 1, *Adding fractions: same denominator first*: hold on the worked example (1/3 + 1/4 = 7/12). If you show the exercises: `7/10` (1/2 + 1/5) and `5/6` (2/3 + 1/6). The video ends here.

Button labels are the app's current English ones; if the redesign renames a button, click the one in the same place.

**What to show:** the problem typed on `/start` and 2/7 → jump cut → the result screen with the confidence → the map (hold about 3 s) → the first repair step.

**Check with the devs:** the repair path must stop at adding fractions for this pupil. Today it continues to algebraic fractions and the quotient rule (a university topic), which must not appear in this video.

## How to record

1. Browser in full screen, zoom so text reads from 5 m (try 125–150%), bookmarks bar hidden, notifications off.
2. Record at 1920×1080, 30 fps, MP4 (H.264), no sound. Mac: ⌘⇧5 · Windows: Win+G or OBS · Linux: OBS or SimpleScreenRecorder.
3. Type the answers from the tables. Read the script aloud (muted) while recording, so the pauses fit the speech.
4. Move the mouse slowly; no stray clicks. Jump cuts are fine; keep the decisive moments on screen long enough to read.
5. Trim the start and the end. Record a few takes and keep the cleanest. Record the Reply videos in the same session (`../Reply/demo-videos.md`).

## Put them in the slides

- **PowerPoint (`slides/IMC-pitch-deck.pptx`):** on slides 2 and 4, Insert › Video › from file, stretch it to the full slide, start **automatically** (or on click), muted. Save.
- **PDF backup:** has no video. If you end up on the PDF, tell the steps over slides 2 and 4.

## Where to keep them

Inside the PowerPoint, plus the two MP4 files on the laptop, a USB stick and a phone. Not in git (`*.mp4` in `.gitignore`, or Git LFS). They can double as the submission’s demo video **[check the submission rules]**.

## Check

- [ ] Content frozen and routes re-checked after the devs’ last change (`python3 -B pitches/tools/check_video_routes.py`).
- [ ] `/intake` returns the garden exercise for video 1 and the new fractions exercise for video 2.
- [ ] The Turkish word problem for Pupil 2 checked by a native speaker.
- [ ] Both play from inside the PowerPoint, in presentation mode, without internet.
- [ ] Every frame is readable from the back of the room.
- [ ] The numbers on screen match the script (seven questions, 94%; six questions, 95%). If not, change `script.md` and the slide notes to what the video shows.
- [ ] Re-record if the app changes.
