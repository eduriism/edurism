# Demo videos

Put the two recorded videos here, with exactly these names:

- `Reply-demo-1-language.mp4` → slide 3
- `Reply-demo-2-maths.mp4` → slide 4

Then rebuild the PowerPoint from `slides/source/`:

```
node build-pptx.js project ../Reply-pitch-deck.pptx ../videos
zip -dq ../Reply-pitch-deck.pptx '*/'
```

Keep the MP4s out of git (add `*.mp4` to `.gitignore`, or use Git LFS). What to record: `../../demo-videos.md`.
