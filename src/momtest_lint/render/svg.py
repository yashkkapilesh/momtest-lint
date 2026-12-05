"""1200x630 SVG share card: the graded interview paper on a red-pen field.

Self-contained: the only font is the bundled Schibsted Grotesk as a data URI, there
are no external images, and every string is escaped and fitted to its box.
"""

from __future__ import annotations

from typing import Any

from . import esc
from .fonts import SANS, fit_headline, fit_text, font_face_css, text_width
from .paper import PEN, grade_stamp, strip
from .story import fmt_time, headline, interviewer_name, participant_name

W, H, M = 1200, 630, 64
PAPER_TOP = 268

CARD_CSS = (
    ".pi{fill:#111111}.pp{fill:#C2C2C2}.pr{stroke:#E4E4E4;stroke-width:1}"
    f".pen{{fill:none;stroke:{PEN};stroke-width:2.6;stroke-linecap:round;stroke-linejoin:round}}"
    f".stamp{{stroke-width:4}}.pent{{fill:{PEN}}}.t2{{fill:#555555}}.pm{{stroke:{PEN};stroke-opacity:.35;stroke-width:1.5}}"
)


def render_svg(result: dict[str, Any]) -> str:
    score = int(result["score"])
    m = result["metrics"]

    # Hero number, top right, white on the red field.
    hero = str(score)
    hero_size = 168
    hero_w = text_width(hero, hero_size, 900)
    head_w = W - 2 * M - hero_w - 56
    size, lines = fit_headline(headline(result), head_w, sizes=(60, 56, 52, 48))
    lh = round(size * 1.06)
    head = "".join(
        f'<text x="{M}" y="{M + size * 0.78 + i * lh:.0f}" font-size="{size:g}" font-weight="800" letter-spacing="-1">{esc(line)}</text>'
        for i, line in enumerate(lines)
    )
    hero_label = f"Interviewer Score, out of 100. Grade {result['grade']}"
    hero_label = fit_text(hero_label, 400, 22, 400)

    # The paper sheet rising from the bottom edge.
    px0, px1 = M, W - M
    margin_x = px0 + 112
    iv, pv = interviewer_name(result), participant_name(result)
    title = fit_text(f"Interview with {pv}" if iv.startswith("The ") else f"{iv} interviews {pv}", 600, 26, 700)
    dur = fmt_time(m.get("duration_seconds")) if m.get("duration_seconds") else ""
    meta = f"{result['source']}, {m['turns']} turns" + (f", {dur}" if dur else "")
    meta = fit_text(meta, 600, 20, 400)
    strip_w = px1 - 48 - margin_x
    body, sh = strip(result, strip_w, 1, lane=26, note_size=19, label_size=16, margin=0, circles=3, row_gap=0)
    foot_y = H - 34
    legend_y = foot_y - 50
    top_y = PAPER_TOP + 96
    strip_y = round(top_y + max(0, (legend_y - 30 - top_y - sh) / 2))
    legend = fit_text(
        f"Each block is one turn, as wide as its word count: {iv.lower() if iv.startswith('The ') else iv} above the line, {pv} below.",
        strip_w,
        19,
        400,
    )
    stamp_r = 52
    stamp = grade_stamp(result["grade"], px1 - 40 - stamp_r, PAPER_TOP + 70, stamp_r, 76)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Interviewer Score {score} out of 100, grade {esc(result["grade"])}. {esc(headline(result))}">
<title>Interviewer Score {score}/100: {esc(headline(result))}</title>
<style>{font_face_css()}{CARD_CSS}</style>
<rect width="{W}" height="{H}" fill="{PEN}"/>
<g font-family='{SANS}' fill="#FFFFFF">
{head}
<text x="{W - M}" y="{M + hero_size * 0.72:.0f}" font-size="{hero_size}" font-weight="900" text-anchor="end" letter-spacing="-4">{esc(hero)}</text>
<text x="{W - M}" y="{M + hero_size * 0.72 + 38:.0f}" font-size="22" text-anchor="end">{esc(hero_label)}</text>
</g>
<rect x="{px0}" y="{PAPER_TOP}" width="{px1 - px0}" height="{H - PAPER_TOP + 10}" fill="#FFFFFF"/>
<line x1="{margin_x - 12}" y1="{PAPER_TOP}" x2="{margin_x - 12}" y2="{H}" class="pm"/>
<g font-family='{SANS}'>
<text x="{margin_x}" y="{PAPER_TOP + 50}" font-size="26" font-weight="700" fill="#111111">{esc(title)}</text>
<text x="{margin_x}" y="{PAPER_TOP + 80}" font-size="20" fill="#555555">{esc(meta)}</text>
{stamp}
<g transform="translate({margin_x} {strip_y})">
{body}
</g>
<text x="{margin_x}" y="{legend_y}" font-size="19" fill="#555555">{esc(legend)}</text>
<text x="{margin_x}" y="{foot_y}" font-size="20" fill="#555555"><tspan font-weight="700" fill="#111111">momtest-lint</tspan><tspan dx="18">Part of the PM tools family</tspan><tspan dx="18">github.com/yashkkapilesh/momtest-lint</tspan></text>
</g>
</svg>
"""
