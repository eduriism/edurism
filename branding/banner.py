"""Devpost banner (3:2, 1500×1000) for Edurism: navy ground, Sprout logo.

    python branding/banner.py     # needs chromium and internet (Lexend from Google Fonts)
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

from build import CLOUD, LIME, NAVY, NAVY_TINT, root_node, sprout

OUT = Path(__file__).resolve().parent / "banner-devpost.png"
W, H = 1500, 1000

# bg, fg (mark + lines), text, muted text, accent (found node), chip text
COLOURS = (NAVY, CLOUD, CLOUD, NAVY_TINT, LIME, NAVY)

# The diagnosis drawn as a small concept map: failed at the top, found at the bottom.
NODES = {
    "der": (200, 110, "Derivatives"),
    "fun": (70, 270, None),
    "pow": (330, 270, "Powers"),
    "equ": (200, 430, "Equations"),
    "neg": (70, 590, None),
    "rat": (360, 590, None),
    "fra": (200, 730, "Fractions"),
}
EDGES = [("der", "fun"), ("der", "pow"), ("fun", "equ"), ("pow", "equ"), ("equ", "rat"),
         ("equ", "neg"), ("equ", "fra"), ("rat", "fra")]
TRAIL = [("der", "pow"), ("pow", "equ"), ("equ", "fra")]


def concept_map(fg, text, muted, accent, bg, chip):
    out = []
    for a, b in EDGES:
        (x1, y1, _), (x2, y2, _) = NODES[a], NODES[b]
        on = (a, b) in TRAIL
        out.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{fg}" stroke-width="{6 if on else 3}" '
                   f'stroke-linecap="round" opacity="{1 if on else .3}"/>')
    for key, (x, y, label) in NODES.items():
        if key == "fra":
            out.append(f'<circle cx="{x}" cy="{y}" r="44" fill="{accent}" opacity=".22"/>' + root_node(x, y, accent, bg, 26))
        elif key == "der":
            out.append(f'<circle cx="{x}" cy="{y}" r="17" fill="{bg}" stroke="{fg}" stroke-width="6"/>')
        else:
            out.append(f'<circle cx="{x}" cy="{y}" r="{15 if label else 11}" fill="{fg}" opacity="{1 if label else .4}"/>')
        if label:
            big = key == "fra"
            out.append(f'<text x="{x + (50 if big else 36)}" y="{y + 11}" font-size="{36 if big else 30}" '
                       f'font-weight="{700 if big else 500}" fill="{text}">{label}</text>')
    x, y, _ = NODES["der"]
    out.append(f'<text x="{x + 36}" y="{y - 30}" font-size="22" fill="{muted}">Failed exercise</text>')
    x, y, _ = NODES["fra"]
    out.append(f'<rect x="{x + 50}" y="{y + 32}" width="180" height="44" rx="22" fill="{accent}"/>'
               f'<text x="{x + 140}" y="{y + 62}" text-anchor="middle" font-size="22" font-weight="600" fill="{chip}">Start here</text>')
    return "".join(out)


def page() -> str:
    bg, fg, text, muted, accent, chip = COLOURS
    mark = sprout(fg, accent, bg)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Edurism banner</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Lexend:wght@400;500;600;700&display=swap">
<style>
  html, body {{ margin: 0; }}
  body {{ width: {W}px; height: {H}px; background: {bg}; color: {text}; font-family: 'Lexend', 'Noto Sans', sans-serif;
         position: relative; overflow: hidden; }}
  .copy {{ position: absolute; left: 110px; top: 0; bottom: 0; width: 740px; display: flex; flex-direction: column;
          justify-content: center; gap: 44px; }}
  .lockup {{ display: flex; align-items: center; gap: 28px; }}
  .lockup svg {{ width: 128px; height: 128px; flex: none; }}
  .name {{ font-size: 128px; font-weight: 600; letter-spacing: -0.035em; line-height: 1; }}
  .tagline {{ font-size: 54px; white-space: nowrap; font-weight: 500; line-height: 1.22; letter-spacing: -0.01em; margin: 0; }}
  .tagline em {{ font-style: normal; color: {accent}; }}
  .sub {{ font-size: 28px; color: {muted}; line-height: 1.4; margin: 0; max-width: 680px; }}
  .map {{ position: absolute; right: 30px; top: 50%; transform: translateY(-50%); width: 600px; height: 810px; }}
  .map text {{ font-family: 'Lexend', 'Noto Sans', sans-serif; }}
</style></head>
<body>
  <div class="copy">
    <div class="lockup"><svg viewBox="0 0 64 64" aria-hidden="true">{mark}</svg><span class="name">Edurism</span></div>
    <p class="tagline">Find where learning broke.<br><em>Grow from there.</em></p>
    <p class="sub">A few questions find the gap, and whether the problem is the topic or the language. The learner solves every step.</p>
  </div>
  <svg class="map" viewBox="0 0 600 810" aria-hidden="true">{concept_map(fg, text, muted, accent, bg, chip)}</svg>
</body></html>
"""


def main():
    chromium = shutil.which("chromium") or shutil.which("google-chrome")
    if not chromium:
        raise SystemExit("chromium not found")
    with tempfile.TemporaryDirectory() as tmp:
        html_path = Path(tmp) / "banner.html"
        html_path.write_text(page())
        subprocess.run([chromium, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                        f"--window-size={W},{H}", "--virtual-time-budget=5000",
                        f"--screenshot={OUT}", html_path.as_uri()],
                       check=True, capture_output=True, timeout=90)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
