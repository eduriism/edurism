"""Edurism brand assets: palette and the Sprout logo.

Writes the logo SVGs to branding/logos/. The frontend keeps its own palette
until we migrate it; this file is the source of truth for the brand.

    python branding/build.py
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent

# ── Brand palette: (name, hex, role) ─────────────────────────────────────────
BRAND = [
    ("Midnight Navy", "#102C40", "Primary. Marks, text and dark grounds."),
    ("Cloud White", "#F7FAFC", "Light ground, and text on navy."),
    ("Electric Lime", "#DBFF00", "The found node. Anything on navy; on light grounds only with a navy edge."),
    ("Deep Navy", "#0A1D2B", "Darker ground for dark mode and depth."),
    ("Harbor", "#1F4A68", "Raised surfaces and secondary fills on navy."),
    ("Slate", "#566B7E", "Muted text on light grounds."),
    ("Mist", "#DDE5EC", "Lines, dividers and soft fills."),
    ("Lime Wash", "#F1FFB3", "Highlighter behind navy text on light grounds."),
    ("Coral", "#F2603F", "Rare warm accent, for the language question and alerts."),
]
B = {name: hex_ for name, hex_, _ in BRAND}
NAVY, CLOUD, LIME = B["Midnight Navy"], B["Cloud White"], B["Electric Lime"]
NAVY_TINT = "#A9BDCE"  # muted text on navy


def lum(hex_: str) -> float:
    r, g, b = (int(hex_[i:i + 2], 16) / 255 for i in (1, 3, 5))
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in (r, g, b)]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


# ── The mark (64×64 grid) ────────────────────────────────────────────────────
def root_node(x, y, accent, knockout, r=8):
    """The found node. Lime never sits on a light ground without a navy edge."""
    edge = lum(knockout) > .6 and accent.upper() == LIME
    outer = f' stroke="{NAVY}" stroke-width="{r * .2:.2f}"' if edge else ""
    inner = f' stroke="{NAVY}" stroke-width="{r * .14:.2f}"' if edge else ""
    return (f'<circle cx="{x}" cy="{y}" r="{r}" fill="{accent}"{outer}/>'
            f'<circle cx="{x}" cy="{y}" r="{r * .42:.2f}" fill="{knockout}"{inner}/>')


def sprout(fg, accent, knockout):
    return (f'<path d="M32 50 V22" stroke="{fg}" stroke-width="4" stroke-linecap="round"/>'
            f'<path d="M32 38 C20 38 11 31 11 19 C23 19 32 26 32 38 Z" fill="{fg}"/>'
            f'<path d="M32 29 C41 29 52 23 52 12 C41 12 32 18 32 29 Z" fill="{fg}" opacity=".6"/>'
            + root_node(32, 53, accent, knockout, 8))


# Variants: (tile or None, fg, accent, knockout). "reversed" is the primary logo.
VARIANTS = {
    "reversed": (NAVY, CLOUD, LIME, NAVY),
    "light": (None, NAVY, LIME, "#FFFFFF"),
    "mono": (None, NAVY, NAVY, "#FFFFFF"),
}


def logo_svg(variant: str, size: int | None = None) -> str:
    tile, fg, accent, knock = VARIANTS[variant]
    body = sprout(fg, accent, knock)
    if tile:
        body = f'<rect width="64" height="64" rx="14" fill="{tile}"/><g transform="translate(9.6 9.6) scale(.7)">{body}</g>'
    dims = f' width="{size}" height="{size}"' if size else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"{dims} role="img" aria-label="Edurism">'
            f"<title>Edurism</title>{body}</svg>\n")


def main():
    out = ROOT / "logos"
    out.mkdir(exist_ok=True)
    for v in VARIANTS:
        (out / f"sprout-{v}.svg").write_text(logo_svg(v))
    print(f"{len(VARIANTS)} logos → {out}")


if __name__ == "__main__":
    main()
