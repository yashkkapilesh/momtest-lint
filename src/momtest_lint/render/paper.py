"""The signature picture: the transcript as a graded paper.

Every turn is a block on a ruled line, as wide as its word count: interviewer turns
sit above the line in ink, participant turns hang below it in grey. Red-pen marks are
drawn from real findings: the worst turns are circled with a margin note, every other
flagged turn is underlined, and credited questions get a tick.

The markup uses CSS classes (``pi``, ``pp``, ``pr``, ``pen``, ``pent``, ``t2``, ``pm``)
so the HTML report can theme it for dark mode and the share card can fix its colours.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from . import esc
from .fonts import MONO, SANS, fit_text, text_width
from .story import credited_turns, fmt_time, margin_label

PEN = "#D7261E"


@dataclass
class Segment:
    turn: int
    row: int
    x0: float
    x1: float
    first: bool  # segment holds the start of its turn


def _solve_scale(words: list[int], capacity: float, min_w: float, gap: float) -> float:
    total_gap = gap * max(0, len(words) - 1)

    def length(k: float) -> float:
        return sum(max(min_w, w * k) for w in words) + total_gap

    lo, hi = 0.0, capacity / max(1, sum(words)) + 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if length(mid) > capacity:
            hi = mid
        else:
            lo = mid
    return lo


def layout_strip(
    words: list[int], row_width: float, rows: int, min_w: float = 3.0, gap: float = 2.0
) -> tuple[int, list[Segment]]:
    """Lay turns end to end across ``rows`` lines of ``row_width`` px, wrapping like text.

    Returns the number of rows actually used (more than asked when there are too many
    turns to fit at the minimum width) and the segments, with x relative to the row.
    """
    if not words:
        return 1, []
    floor = len(words) * min_w + gap * (len(words) - 1)
    rows = max(rows, math.ceil(floor / (row_width * 0.92)))
    capacity = rows * row_width - 0.5
    k = _solve_scale(words, capacity, min_w, gap)
    segments: list[Segment] = []
    pos = 0.0
    for i, w in enumerate(words):
        start, end = pos, pos + max(min_w, w * k)
        first = True
        while start < end - 0.01:
            row = min(rows - 1, int(start // row_width))
            row_end = (row + 1) * row_width
            seg_end = min(end, row_end) if row < rows - 1 else end
            segments.append(Segment(i, row, start - row * row_width, seg_end - row * row_width, first))
            first = False
            start = seg_end
            if row == rows - 1:
                break
        pos = end + gap
    return rows, segments


def pen_loop(cx: float, cy: float, rx: float, ry: float, seed: int = 0) -> str:
    """A hand-drawn ellipse: slightly more than one turn, slowly widening, like a pen circle."""
    a0 = math.radians(200 + (seed * 47) % 70)
    tilt = math.radians(-3 + (seed * 13) % 6)
    pts = []
    n = 40
    for j in range(n + 1):
        t = j / n
        a = a0 + t * math.radians(392)
        grow = 1 + 0.09 * t
        x, y = rx * grow * math.cos(a), ry * (1 + 0.14 * t) * math.sin(a)
        xr = x * math.cos(tilt) - y * math.sin(tilt)
        yr = x * math.sin(tilt) + y * math.cos(tilt)
        pts.append(f"{cx + xr:.1f} {cy + yr:.1f}")
    return "M" + " L".join(pts)


def tick_path(x: float, y: float, s: float = 1.0) -> str:
    """A red-pen tick whose top-left corner is at (x, y)."""
    return f"M{x:.1f} {y + 7 * s:.1f} L{x + 5 * s:.1f} {y + 12 * s:.1f} L{x + 15 * s:.1f} {y:.1f}"


def _weights(result: dict[str, Any]) -> dict[str, float]:
    return {r["id"]: float(r["per_hit"]) for r in result["rules"]}


def turn_marks(result: dict[str, Any]) -> dict[int, list[str]]:
    """Rule ids flagged on each turn, in finding order."""
    marks: dict[int, list[str]] = {}
    for f in result["findings"]:
        if f["kind"] == "anti":
            marks.setdefault(f["turn_index"], []).append(f["rule_id"])
    return marks


def worst_turns(result: dict[str, Any], n: int) -> list[int]:
    """The ``n`` flagged turns that cost the most (ties: earlier first)."""
    w = _weights(result)
    cost: dict[int, float] = {}
    for f in result["findings"]:
        if f["kind"] == "anti":
            cost[f["turn_index"]] = cost.get(f["turn_index"], 0.0) + (w.get(f["rule_id"], 1.0) if f["scored"] else 5.0)
    return [t for t, _ in sorted(cost.items(), key=lambda kv: (-kv[1], kv[0]))[:n]]


def strip(
    result: dict[str, Any],
    width: float,
    rows: int,
    *,
    lane: float = 22,
    note_size: float = 15,
    label_size: float = 13,
    margin: float = 64,
    circles: int = 4,
    row_gap: float = 22,
    margin_line: bool = True,
) -> tuple[str, float]:
    """Return (svg markup without the outer <svg>, height) for the graded transcript strip."""
    turns = result["turns"]
    words = [max(1, len(t["text"].split())) for t in turns]
    row_w = width - margin
    rows, segs = layout_strip(words, row_w, rows)
    marks = turn_marks(result)
    circled = set(worst_turns(result, circles))
    good = credited_turns(result)

    note_lh = note_size * 1.2
    note_band = note_lh * 2 + 18
    below_band = note_lh + 10 if any(turns[t]["role"] != "I" for t in circled) else 4
    row_h = note_band + 2 * lane + 1 + below_band
    height = rows * row_h + (rows - 1) * row_gap

    def top(row: int) -> float:
        return row * (row_h + row_gap)

    out: list[str] = []
    if margin and margin_line:
        out.append(f'<line class="pm" x1="{margin - 12:.1f}" y1="0" x2="{margin - 12:.1f}" y2="{height:.1f}"/>')
    for r in range(rows):
        base = top(r) + note_band + lane
        out.append(
            f'<line class="pr" x1="{max(0, margin - 12):.1f}" y1="{base + 0.5:.1f}" x2="{width:.1f}" y2="{base + 0.5:.1f}"/>'
        )
        if margin:
            first = next((s for s in segs if s.row == r), None)
            if first is not None:
                t = turns[first.turn]
                label = fmt_time(t.get("start")) or f"#{first.turn + 1}"
                out.append(
                    f'<text class="t2" x="{margin - 22:.1f}" y="{base + label_size * 0.36:.1f}" text-anchor="end" '
                    f"font-family='{MONO}' font-size=\"{label_size:g}\">{esc(label)}</text>"
                )

    # Blocks.
    for s in segs:
        t = turns[s.turn]
        base = top(s.row) + note_band + lane
        x, w = margin + s.x0, max(1.0, s.x1 - s.x0)
        if t["role"] == "I":
            out.append(f'<rect class="pi" x="{x:.1f}" y="{base - lane:.1f}" width="{w:.1f}" height="{lane:g}"/>')
        else:
            out.append(f'<rect class="pp" x="{x:.1f}" y="{base + 1:.1f}" width="{w:.1f}" height="{lane:g}"/>')

    # Red pen: circle the worst turns (on their longest segment), underline the rest, tick the credited.
    longest: dict[int, Segment] = {}
    for s in segs:
        if s.turn not in longest or (s.x1 - s.x0) > (longest[s.turn].x1 - longest[s.turn].x0):
            longest[s.turn] = s
    notes: list[tuple[int, float, float, str, bool]] = []  # row, cx, circle edge, label, above
    for s in segs:
        t = turns[s.turn]
        if s.turn not in marks:
            continue
        base = top(s.row) + note_band + lane
        x0, x1 = margin + s.x0, margin + s.x1
        cy = base - lane / 2 if t["role"] == "I" else base + 1 + lane / 2
        if s.turn in circled and longest[s.turn] is s:
            rx, ry = (x1 - x0) / 2 + 7, lane / 2 + 8
            out.append(f'<path class="pen" d="{pen_loop((x0 + x1) / 2, cy, rx, ry, s.turn)}"/>')
            above = t["role"] == "I"
            notes.append((s.row, (x0 + x1) / 2, cy - ry - 2 if above else cy + ry + 2, margin_label(marks[s.turn]), above))
        elif s.turn not in circled:
            y = base + 6 if t["role"] == "I" else base + lane + 7
            out.append(
                f'<path class="pen" d="M{x0 - 1:.1f} {y:.1f} Q{(x0 + x1) / 2:.1f} {y + 1.6:.1f} {x1 + 1:.1f} {y - 0.4:.1f}"/>'
            )
    taken: dict[tuple[int, int], list[tuple[float, float]]] = {}
    for s in segs:
        if s.turn in good and s.first:
            base = top(s.row) + note_band + lane
            cx = margin + (s.x0 + s.x1) / 2
            out.append(f'<path class="pen" d="{tick_path(cx - 7.5, base - lane - 17)}"/>')
            taken.setdefault((s.row, 0), []).append((cx - 8, cx + 8))

    # Margin notes: above the line for interviewer turns (two levels), below it for participant turns.
    for row, cx, edge, label, above in sorted(notes, key=lambda n: (n[0], n[1])):
        label = fit_text(label, min(row_w, note_size * 22), note_size, 700)
        w = text_width(label, note_size, 700)
        x = min(max(cx - w / 2, margin), width - w)
        for level in (0, 1) if above else (2,):
            spans = taken.setdefault((row, level), [])
            if all(x + w + 10 < a or x > b + 10 for a, b in spans):
                spans.append((x, x + w))
                y = min(top(row) + note_band - 14, edge - 4) - level * note_lh if above else edge + note_size * 0.9
                out.append(
                    f'<text class="pent" x="{x:.1f}" y="{y:.1f}" font-family=\'{SANS}\' font-size="{note_size:g}" '
                    f'font-weight="700">{esc(label)}</text>'
                )
                break
    return "\n".join(out), height


def grade_stamp(letter: str, cx: float, cy: float, r: float, size: float) -> str:
    """The grade letter circled in red pen."""
    return (
        f'<path class="pen stamp" d="{pen_loop(cx, cy, r, r * 0.94, 3)}"/>'
        f'<text class="pent" x="{cx:.1f}" y="{cy + size * 0.36:.1f}" text-anchor="middle" font-family=\'{SANS}\' '
        f'font-size="{size:g}" font-weight="900">{esc(letter)}</text>'
    )
