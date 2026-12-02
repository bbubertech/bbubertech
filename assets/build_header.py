"""Draws the profile header as SVG with text converted to outlines.

Text is turned into paths so the header looks the same everywhere: GitHub
serves README images as <img>, which cannot load web fonts.
"""

from __future__ import annotations

import io
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

FONTS = Path("node_modules/@fontsource-variable/ibm-plex-sans/files")
OUT = Path(__file__).parent


def load(subset: str, weight: int) -> tuple[TTFont, bytes]:
    font = TTFont(FONTS / f"ibm-plex-sans-{subset}-wght-normal.woff2")
    font.flavor = None
    static = instantiateVariableFont(font, {"wght": weight})
    buf = io.BytesIO()
    static.save(buf)
    data = buf.getvalue()
    return TTFont(io.BytesIO(data)), data


_cache: dict[tuple[str, int], tuple[TTFont, bytes]] = {}


def font_for(text: str, weight: int) -> tuple[TTFont, bytes]:
    for subset in ("latin", "latin-ext"):
        key = (subset, weight)
        if key not in _cache:
            _cache[key] = load(subset, weight)
        font, data = _cache[key]
        cmap = font.getBestCmap()
        if all(ord(ch) in cmap for ch in text if ch != " "):
            return font, data
    raise ValueError(f"no subset covers {text!r}")


def subset_of(ch: str, weight: int) -> str:
    for subset in ("latin", "latin-ext"):
        key = (subset, weight)
        if key not in _cache:
            _cache[key] = load(subset, weight)
        if ch == " " or ord(ch) in _cache[key][0].getBestCmap():
            return subset
    raise ValueError(f"no subset covers {ch!r}")


def text_path(text: str, x: float, y: float, size: float, weight: int = 400, tracking: float = 0) -> tuple[str, float]:
    """Shape the text run by run (the font is split into latin and latin-ext files)."""
    runs: list[tuple[str, str]] = []
    for ch in text:
        sub = subset_of(ch, weight)
        if runs and (runs[-1][0] == sub or ch == " "):
            runs[-1] = (runs[-1][0], runs[-1][1] + ch)
        else:
            runs.append((sub, ch))
    parts, total = [], 0.0
    for sub, run in runs:
        d, width = _shape(run, _cache[(sub, weight)], x + total, y, size, tracking)
        if d:
            parts.append(d)
        total += width
    return " ".join(parts), total


def _shape(text: str, loaded: tuple[TTFont, bytes], x: float, y: float, size: float, tracking: float) -> tuple[str, float]:
    font, data = loaded
    upem = font["head"].unitsPerEm
    scale = size / upem

    face = hb.Face(data)
    hb_font = hb.Font(face)
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(hb_font, buf, {"kern": True, "liga": True})

    glyph_set = font.getGlyphSet()
    order = font.getGlyphOrder()
    parts = []
    pen_x = 0.0
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        name = order[info.codepoint]
        pen = SVGPathPen(glyph_set)
        t = TransformPen(pen, (scale, 0, 0, -scale, x + (pen_x + pos.x_offset) * scale, y - pos.y_offset * scale))
        glyph_set[name].draw(t)
        d = pen.getCommands()
        if d:
            parts.append(d)
        pen_x += pos.x_advance + tracking * upem
    return " ".join(parts), pen_x * scale


def banner(theme: str) -> str:
    dark = theme == "dark"
    bg = "#0d1117" if dark else "#ffffff"
    ink = "#e6edf3" if dark else "#16202a"
    muted = "#8b98a5" if dark else "#5a6875"
    rule = "#30363d" if dark else "#d9e0e5"
    amber = "#d99a1e"

    w, h = 1200, 340
    left = 64
    name, _ = text_path("Barbaros Büber", left, 128, 64, 600, tracking=-0.015)
    line1, _ = text_path("Backend and full-stack developer in İzmir.", left, 182, 24, 400)
    line2, _ = text_path("PHP, Python and TypeScript, since 2017.", left, 216, 24, 400)

    # The career as a ruler: one major tick per year, the amber mark at today.
    x0, x1, base = left, w - left, 284
    years = list(range(2017, 2028))
    step = (x1 - x0) / (len(years) - 1)
    ticks, labels = [], []
    for i, year in enumerate(years):
        x = x0 + i * step
        ticks.append(f'<line x1="{x:.1f}" y1="{base}" x2="{x:.1f}" y2="{base - 14}" />')
        for q in (1, 2, 3):
            if i < len(years) - 1:
                xq = x + step * q / 4
                ticks.append(f'<line x1="{xq:.1f}" y1="{base}" x2="{xq:.1f}" y2="{base - (8 if q == 2 else 5)}" />')
        if year == years[-1]:
            continue
        d, width = text_path(str(year), 0, 0, 13, 450)
        lx = x - width / 2
        labels.append(f'<path transform="translate({lx:.1f} {base + 24})" d="{d}" />')

    now_x = x0 + (2026 + 11 / 12 - 2017) * step
    status, status_w = text_path("Open to remote work", 0, 0, 16, 450)
    status_x = x1 - status_w
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="Barbaros Büber. Backend and full-stack developer in İzmir. PHP, Python and TypeScript, since 2017.">
  <rect width="{w}" height="{h}" fill="{bg}" />
  <path d="{name}" fill="{ink}" />
  <path d="{line1}" fill="{muted}" />
  <path d="{line2}" fill="{muted}" />
  <g stroke="{rule}" stroke-width="1.25" stroke-linecap="round">
    <line x1="{x0}" y1="{base}" x2="{x1}" y2="{base}" />
    {''.join(ticks)}
  </g>
  <g fill="{muted}">{''.join(labels)}</g>
  <line x1="{x0}" y1="{base}" x2="{now_x:.1f}" y2="{base}" stroke="{ink}" stroke-width="1.5" opacity="0.55" />
  <rect x="{now_x - 1.5:.1f}" y="{base - 30}" width="3" height="40" rx="1.5" fill="{amber}" />
  <circle cx="{status_x - 14:.1f}" cy="{122}" r="4" fill="{amber}" />
  <path transform="translate({status_x:.1f} 128)" d="{status}" fill="{muted}" />
</svg>
"""


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for theme in ("light", "dark"):
        (OUT / f"header-{theme}.svg").write_text(banner(theme))
    print("ok")
