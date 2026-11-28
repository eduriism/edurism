# Reply pitch — the two demo videos

Two **silent, pre-recorded videos** played inside the slides while the presenter talks. Reply's jury said they prefer videos to a live demo. The real app stays open on the laptop, and the QR on slide 7 lets the jury try it on their phones.

## What to record

Both use **English as the class language** and **Spanish as the language the student thinks in**, with the demo seed.

| Video | Slide | Content | Target length |
|---|---|---|---|
| `Reply-demo-1-language.mp4` | 3 | Onboarding with “Español” picked from the language list (shows any language works) → a covered topic picked (e.g. conditional probability) → its entry problem in English, answered wrong → a question in English, wrong → the same question in Spanish, right → jump cut → the verdict “it's the English, not the maths”, with confidence, number of questions and the words with their Spanish translation (hold about 3 s) → the retry in English | about 30 s |
| `Reply-demo-2-maths.mp4` | 4 | The same exercise → a question in English, wrong → the same in Spanish, also wrong → jump cut → the result: the root concept (an earlier step on the map), language ruled out, the map → the official standard for that concept and one practice question → the original exercise again (hold about 2 s). *(v2: no multi-step repair path; the old “adding fractions” route is gone.)* | about 15 s |

The lines over each video are in `script.md`. Record at that pace. Jump cuts are fine; keep the decisive moments (wrong in English, the Spanish version, the verdict) on screen long enough to read.

## How to record

1. Use the build, seed and scripted answers the devs confirm (`dev-requirements.md`).
2. Browser in full screen, zoom so text reads from 5 m (125–150%), bookmarks bar hidden, notifications off.
3. 1920×1080, 30 fps, MP4 (H.264), no sound. Mac: ⌘⇧5 · Windows: Win+G or OBS · Linux: OBS.
4. Read the script aloud (muted) while recording, so the pauses fit the speech.
5. Slow mouse, no stray clicks. Trim start and end; keep the cleanest of a few takes.
6. Record the IMC videos in the same session (`../IMC/demo-videos.md`).

## Put them in the slides

- **Easiest:** save them as `slides/videos/Reply-demo-1-language.mp4` and `slides/videos/Reply-demo-2-maths.mp4` (exact names) and rebuild: `cd slides/source && node build-pptx.js project ../Reply-pitch-deck.pptx ../videos`. They go full-slide on slides 3 and 4. In PowerPoint, check Playback › Start: Automatically (or On Click, if the presenter prefers).
- **By hand:** in `slides/Reply-pitch-deck.pptx`, on slides 3 and 4: Insert › Video › This Device, stretch to the full slide, start automatically, muted; delete the dashed placeholder box. Save.
- The Slides artifact itself can't hold a video file: if you present from it, play the videos from a second window.
- PDF backup: no video; tell the steps over slides 3 and 4.

## Where to keep them

Inside the PowerPoint, plus the MP4s on the laptop, a USB stick and a phone. Not in git (`*.mp4` in `.gitignore`, or Git LFS). They can double as the submission's demo video.

## Check

- [ ] Both play inside the PowerPoint, in presentation mode, without internet.
- [ ] Every frame is readable from the back of the room.
- [ ] The numbers and words on screen match what the presenter says; fill `[Four]`, `[94%]` in `script.md` from them.
- [ ] Re-record if the app changes.
