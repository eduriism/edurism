# Deck source

The content of the Slides artifact “Edurism — IMC pitch”, version v1 (28 Nov 2026). With these files you can rebuild the deck exactly, regenerate the PDF and PNGs, or recreate the editable deck.

| Path | What it is |
|---|---|
| `project/deck.json` | The index: title, slide order, sections and fonts (Google Fonts links) |
| `project/deck.css` | Shared styles: palette, type scale and every component |
| `project/slides/<id>.html` | One slide per file, a single `<section>`. The `<aside>` at the end holds the speaker notes (same text as `../../script.md`) |
| `export.js` | Renders the deck to `../IMC-pitch-deck.pdf` and `../png/` |

## Regenerate the PDF and PNGs

From this folder:

```
npm install playwright @fontsource/domine @fontsource/nunito-sans
npx playwright install chromium
node export.js
```

The export draws simple versions of the arrow shapes and icons; the Slides artifact draws its own.

## Recreate or update the editable deck

- **The live deck** is a Claude Slides artifact (link in `../../README.md`). Edit it there, then copy the changed files back here and run `node export.js` again.
- **A new copy from these files:** ask Claude to create a deck from the Slides type and publish the `project/` folder as it is.

## Rules when editing the HTML

- One `<section id="…">` per file. The file name is the slide id; keep ids stable.
- Speaker notes are plain text in one `<aside>`, the last child of the section, at most 4,000 characters.
- The canvas is 1920×1080 with 128px margins; no text under 24px.
- Shared looks go in `deck.css` as classes, not in a single slide.
- Blue = maths (`#2F6DB0`), orange = language (`#C4651E`), everywhere.
- Images and fonts can’t be loaded from arbitrary web addresses: fonts come from the Google Fonts links in `deck.json`.

## Rebuild the PowerPoint

`build-pptx.js` builds `../IMC-pitch-deck.pptx` from `project/` (speaker notes are read from each slide's `<aside>`; layout and text are written in the script, so update both after changes):

```
npm install pptxgenjs react react-dom react-icons sharp
node build-pptx.js project ../IMC-pitch-deck.pptx
```
