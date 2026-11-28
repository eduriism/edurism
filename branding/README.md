# Edurism brand

**Logo:** the Sprout. A seedling growing from the found node: find where learning broke, grow from there.
The primary logo is `logos/sprout-reversed.svg` (navy tile). `sprout-light.svg` and `sprout-mono.svg` are for light grounds and one-colour use.

**Tagline:** Find where learning broke. Grow from there.

**Wordmark:** Lexend 600, "Edurism".

## Palette

| Colour | Hex | Use |
|---|---|---|
| Midnight Navy | `#102C40` | Primary. Marks, text and dark grounds |
| Cloud White | `#F7FAFC` | Light ground, and text on navy |
| Electric Lime | `#DBFF00` | The found node. Anything on navy; on light grounds only with a navy edge |
| Deep Navy | `#0A1D2B` | Darker ground for dark mode and depth |
| Harbor | `#1F4A68` | Raised surfaces and secondary fills on navy |
| Slate | `#566B7E` | Muted text on light grounds |
| Mist | `#DDE5EC` | Lines, dividers and soft fills |
| Lime Wash | `#F1FFB3` | Highlighter behind navy text on light grounds |
| Coral | `#F2603F` | Rare warm accent, for the language question and alerts |

Lime is never used as text on white.

## Files

- `build.py`: palette and logo source. `python branding/build.py` rewrites `logos/`.
- `banner.py`: the Devpost banner. `python branding/banner.py` rewrites `banner-devpost.png` (needs chromium).
- The frontend uses this palette and Lexend: tokens live in `frontend/src/index.css` (`@theme`).
