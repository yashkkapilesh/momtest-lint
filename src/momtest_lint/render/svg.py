"""1200x630 SVG share card. No external fonts or images; all text escaped."""

from __future__ import annotations

import math
from typing import Any

from . import color_for, esc, score_color

FONT = "system-ui,-apple-system,'Segoe UI',Roboto,Helvetica,Arial,sans-serif"
SHORT = {
    "ML001": "Leading",
    "ML002": "Future-tense",
    "ML003": "Pitching",
    "ML004": "Compliment fishing",
    "ML005": "Closed",
    "ML006": "Monologues",
    "ML007": "Stacked",
    "ML008": "Missed follow-ups",
}


def _trunc(s: str, n: int) -> str:
    return s if len(s) <= n else s[: n - 1] + "…"


def render_svg(result: dict[str, Any]) -> str:
    score = int(result["score"])
    col = score_color(score)
    h = result["hook"]
    r = 120
    circ = 2 * math.pi * r
    dash = circ * score / 100
    stats = [
        ("Leading questions", str(h["leading_questions"])),
        ("Interviewer talk time", f"{h['talk_ratio_pct']:g}%"),
        ("Future-tense traps", str(h["future_tense_traps"])),
    ]
    tiles = []
    for i, (label, value) in enumerate(stats):
        x = 470 + i * 240
        tiles.append(
            f'<rect x="{x}" y="90" width="220" height="150" rx="18" fill="#ffffff" fill-opacity="0.06" stroke="#ffffff" stroke-opacity="0.12"/>'
            f'<text x="{x + 20}" y="130" font-size="20" fill="#a1a1aa">{esc(label)}</text>'
            f'<text x="{x + 20}" y="210" font-size="54" font-weight="800" fill="#fafafa">{esc(value)}</text>'
        )
    bars = []
    max_count = max([b["count"] for b in result["rules"]] + [1])
    for i, rule in enumerate(result["rules"][:8]):
        col_i, row = i % 2, i // 2
        x = 470 + col_i * 360
        y = 290 + row * 52
        w = 0 if rule["count"] == 0 else max(8, int(200 * rule["count"] / max_count))
        bars.append(
            f'<text x="{x}" y="{y + 18}" font-size="18" fill="#d4d4d8">{esc(SHORT.get(rule["id"], rule["name"]))}</text>'
            f'<rect x="{x + 170}" y="{y + 4}" width="130" height="16" rx="8" fill="#ffffff" fill-opacity="0.08"/>'
            f'<rect x="{x + 170}" y="{y + 4}" width="{min(130, w * 130 // 200)}" height="16" rx="8" fill="{color_for(rule["id"])}"/>'
            f'<text x="{x + 312}" y="{y + 18}" font-size="18" font-weight="700" fill="#fafafa">{rule["count"]}</text>'
        )
    src = esc(_trunc(str(result["source"]), 48))
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630" role="img" aria-label="Interviewer Score {score} out of 100">
<title>Interviewer Score {score}/100</title>
<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#18181b"/><stop offset="1" stop-color="#27272a"/></linearGradient></defs>
<rect width="1200" height="630" fill="url(#bg)"/>
<g font-family="{FONT}">
<text x="60" y="70" font-size="22" font-weight="700" letter-spacing="3" fill="#a1a1aa">INTERVIEWER SCORE</text>
<circle cx="220" cy="270" r="{r}" fill="none" stroke="#ffffff" stroke-opacity="0.08" stroke-width="22"/>
<circle cx="220" cy="270" r="{r}" fill="none" stroke="{col}" stroke-width="22" stroke-linecap="round" stroke-dasharray="{dash:.1f} {circ:.1f}" transform="rotate(-90 220 270)"/>
<text x="220" y="292" font-size="92" font-weight="800" fill="#fafafa" text-anchor="middle">{score}</text>
<text x="220" y="332" font-size="22" fill="#a1a1aa" text-anchor="middle">out of 100</text>
<rect x="140" y="425" width="160" height="46" rx="23" fill="{col}"/>
<text x="220" y="456" font-size="24" font-weight="700" fill="#ffffff" text-anchor="middle">Grade {esc(result["grade"])}</text>
<text x="220" y="508" font-size="20" fill="#d4d4d8" text-anchor="middle">{esc(_trunc(result["grade_label"], 34))}</text>
{"".join(tiles)}
{"".join(bars)}
<text x="60" y="580" font-size="20" fill="#a1a1aa">{src}</text>
<text x="1140" y="580" font-size="20" fill="#d4d4d8" text-anchor="end">momtest-lint · grades the interviewer, not the interview</text>
</g>
</svg>
"""
