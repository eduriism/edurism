# Deck source

The content of the Slides artifact “Edurism — Reply pitch”, v1 (28 Nov 2026).

| Path | What it is |
|---|---|
| `project/deck.json` | Index: title, slide order, sections, fonts |
| `project/deck.css` | Shared styles: palette, type scale, components |
| `project/slides/<id>.html` | One slide per file; the `<aside>` holds the speaker notes (same text as `../../script.md`) |
| `export.js` | Renders `../Reply-pitch-deck.pdf` and `../png/` |
| `build-pptx.js` | Builds the editable `../Reply-pitch-deck.pptx`, with the videos from `../videos/` if present |

## Regenerate

```
npm install playwright @fontsource/domine @fontsource/nunito-sans pptxgenjs
npx playwright install chromium
node export.js                                              # PDF + PNGs
node build-pptx.js project ../Reply-pitch-deck.pptx ../videos
zip -dq ../Reply-pitch-deck.pptx '*/'                       # remove folder entries (cloud apps choke on them)
```

`build-pptx.js` writes layout and on-screen text itself and reads only the notes from the HTML: after changing a slide's text, change it in both.

## Rules when editing the HTML

One `<section id>` per file (file name = id); notes in one last `<aside>`, ≤ 4,000 characters; 1920×1080, 128px margins, no text under 24px; shared looks in `deck.css`; table fills on `<tr>`, no `colspan`; blue = maths `#2F6DB0`, orange = language `#C4651E`; typographic apostrophes (’).
