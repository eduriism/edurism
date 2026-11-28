# IMC pitch — the two demo videos

The demo is two **silent, pre-recorded videos** played inside the slides while the presenter talks over them. A live demo doesn’t fit in 3 minutes. The real app stays open on the laptop so the jury can try it after the pitch.

## What to record

| Video | Slide | Content | Target length |
|---|---|---|---|
| `IMC-demo-1-language.mp4` | 2 | Pupil 1: the question in Turkish (hold about 3 s), a wrong answer (marked wrong), the same question in English, the right answer, the next questions, the verdict “it’s the language” with the confidence and the words to work on (hold about 3 s) | about 28 s |
| `IMC-demo-2-maths.mp4` | 4 | Pupil 2: the result screen with the root gap (the earlier concept the app finds), the confidence and the number of questions, then the map of concepts and the way back to the original problem (hold about 3 s) | about 20 s |

The lines the presenter says over each video are in `script.md` and in the slides’ speaker notes. Record at that pace.

## How to record

1. Use the build, seed and data the devs confirm (`dev-requirements.md`).
2. Browser in full screen, zoom so text reads from 5 m (try 125–150%), bookmarks bar hidden, notifications off.
3. Record at 1920×1080, 30 fps, MP4 (H.264), no sound:
   - Mac: ⌘⇧5, “Record selected portion”.
   - Windows: Win+G (Xbox Game Bar), or OBS.
   - Linux: OBS or SimpleScreenRecorder.
4. Read the script aloud (muted) while recording, so the pauses fit the speech.
5. Move the mouse slowly; no stray clicks. Hold the key screens (the Turkish question, the verdict, the path) for about 3 seconds.
6. Trim the start and the end. Record a few takes and keep the cleanest.

## Put them in the slides

- **PowerPoint (`slides/IMC-pitch-deck.pptx`):** on slides 2 and 4, Insert › Video › from file, stretch it to the full slide, set it to start **automatically** (or on click, if the presenter prefers), and mute it. Save. Videos are embedded, so the file grows; that’s fine.
- **Claude Slides artifact:** it can’t hold a video file in this version. If you present from it, play the videos from a second window instead.
- **PDF backup:** has no video. If you end up on the PDF, tell the steps over slides 2 and 4.

## Where to keep them

- Inside the PowerPoint, plus the two MP4 files on the presenting laptop, a USB stick and a phone.
- Large videos don’t belong in git: keep them in the team drive, or use Git LFS. Add `*.mp4` to `.gitignore` if needed.
- They can double as the demo video for the hackathon submission, if one is asked for **[check the submission rules]**.

## Check

- [ ] Both play from inside the PowerPoint, in presentation mode, without internet.
- [ ] Every frame is readable from the back of the room.
- [ ] The numbers on screen match what the presenter says; fill the bracketed numbers in `script.md` from them.
- [ ] Re-record if the app changes.
