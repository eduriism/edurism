# IMC pitch — what the app must do

What the IMC demo needs from the app. The demo is recorded as two videos (`demo-videos.md`), so these flows must work reliably for recording, and the app must be ready on the laptop for the jury to try after the pitch. To agree with the devs, together with the Reply pitch’s needs, so one build serves both.

## Must

| # | Need | Done when |
|---|---|---|
| 1 | **Pupil 1, the language case.** Class language Turkish, the pupil’s language English. A wrong answer in Turkish leads to the same question in English, then a verdict: “it’s the language”, with confidence and the words to work on. | Same sequence 3 times out of 3 with the fixed seed; verdict in about 4 questions; readable from 5 m on a 1920×1080 projector |
| 2 | **Pupil 2, the maths case, at 1F level.** A target from a covered topic (v2: area of rectangles or linear equations; adding fractions is no longer a demo route); the result shows the root concept, confidence, number of questions and the map of concepts, then the gap step (the official standard statement and one practice question) and the retry. *(v2 has no multi-step repair paths or worked examples.)* | Opens straight on the finished result, from a link or a button |
| 3 | **Reset** Pupil 1 to its first question, to record several takes. | One click or one URL |
| 4 | **Benchmark numbers from the shipped engine.** The slides say 82.2% / 81.6% / 62.3% / 39.2% full diagnosis correct, 10.6 / 32 / 8.8 / 6.7 questions, and 100% vs 0% language-only learners labelled “bad at maths”. | Confirmed with the parity test, or new numbers sent so the slides can change |
| 5 | **Works once loaded**, or a clear list of what still needs the network. | Tested with the Wi-Fi off |

## Should

| # | Need | Why |
|---|---|---|
| 6 | A **tutor view**: one screen per pupil with where it broke, whether it’s the language and where to start | The impact slide promises exactly this |
| 7 | **Words to work on with their translation** on the verdict screen | It makes the language verdict concrete |
| 8 | **Same colours as the slides:** maths = blue `#2F6DB0`, language = orange `#C4651E` | The demo and the slides read as one story |

## Could

| # | Need | Why |
|---|---|---|
| 9 | **Dutch as class language** for a variant closer to The Bridge | For Q&A, or a later version of the demo |
| 10 | A **no-text version** of questions (the same sum without words) | It’s a next step in the pitch; not needed for the demo |

## Questions the devs should answer before the pitch

- What does the app store about a pupil? Any accounts or names? Where is the data kept?
- How long does one diagnosis take?
- How big are the map of concepts and the question bank?
- Who checked the Turkish and English versions of the demo questions?
- What exactly does Pupil 1 ask after the English question, and what are the right answers?

## Reminder

The product UI should not hard-code charity or event names. The Bridge appears only in the pitch.
