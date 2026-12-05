"""Self-contained HTML report: score card, breakdown and a highlighted transcript.

No JavaScript, no external fonts, images or CDNs. A strict CSP meta tag is set and
every piece of transcript-derived text goes through ``esc``.
"""

from __future__ import annotations

import base64
from itertools import pairwise
from typing import Any

from . import GOOD_COLOR, RULE_COLORS, color_for, esc, score_color
from .svg import render_svg

CSP = "default-src 'none'; style-src 'unsafe-inline'; img-src data:"

CSS = """
:root{--bg:#f7f7f8;--fg:#1c1c1f;--muted:#6b6b76;--card:#fff;--line:#e4e4e9}
@media (prefers-color-scheme:dark){:root{--bg:#111113;--fg:#ececf0;--muted:#a0a0ab;--card:#1b1b1f;--line:#2e2e35}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);
font:15px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
main{max-width:980px;margin:0 auto;padding:28px 18px 60px}
h1{font-size:22px;margin:0 0 4px}h2{font-size:18px;margin:32px 0 10px}
.muted{color:var(--muted)}.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:18px}
.hero{display:grid;grid-template-columns:200px 1fr;gap:18px;align-items:center}
.score{font-size:64px;font-weight:800;line-height:1}.score small{font-size:20px;color:var(--muted)}
.grade{display:inline-block;margin-top:6px;padding:2px 10px;border-radius:999px;color:#fff;font-weight:700}
.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}
.stat{border:1px solid var(--line);border-radius:10px;padding:10px}.stat b{display:block;font-size:26px}
.bar{height:8px;background:var(--line);border-radius:4px;overflow:hidden;margin-top:6px}
.bar span{display:block;height:100%}
table{width:100%;border-collapse:collapse;font-size:14px}th,td{text-align:left;padding:7px 8px;border-bottom:1px solid var(--line);vertical-align:top}
td.n{text-align:right;font-variant-numeric:tabular-nums}
.dot{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:6px;vertical-align:middle}
.turn{display:grid;grid-template-columns:150px 1fr;gap:12px;padding:10px 12px;border-radius:10px;margin:6px 0}
.turn.I{background:var(--card);border:1px solid var(--line)}
.turn.flag{border-left:5px solid #e5484d}.turn.goodturn{border-left:5px solid #30a46c}
.who{font-weight:650;font-size:13px}.who small{display:block;color:var(--muted);font-weight:400}
mark{background:transparent;border-bottom:2px solid;padding:0 1px;color:inherit}
.tag{display:inline-block;font-size:12px;font-weight:650;color:#fff;border-radius:6px;padding:1px 7px;margin:6px 6px 0 0}
.fix{margin-top:6px;font-size:13.5px;padding:8px 10px;border-radius:8px;background:rgba(48,164,108,.10)}
.note{margin-top:6px;font-size:13.5px;color:var(--muted)}
.llm{border:1px dashed var(--line);border-radius:12px;padding:14px}
code{font-size:12.5px}footer{margin-top:40px;font-size:13px;color:var(--muted)}
@media (max-width:700px){.hero{grid-template-columns:1fr}.turn{grid-template-columns:1fr}.stats{grid-template-columns:1fr}}
"""


def _highlight(text: str, marks: list[tuple[int, int, str, str]]) -> str:
    """Wrap spans in <mark>. ``marks`` = (start, end, rule_id, title). Text is escaped segment by segment."""
    if not marks:
        return esc(text)
    points = sorted({0, len(text), *[p for a, b, _, _ in marks for p in (a, b)]})
    out = []
    for a, b in pairwise(points):
        if a >= b:
            continue
        seg = esc(text[a:b])
        cover = [m for m in marks if m[0] <= a and m[1] >= b]
        if cover:
            anti = [m for m in cover if m[2] in RULE_COLORS]
            rid, title = (anti or cover)[0][2], (anti or cover)[0][3]
            out.append(f'<mark style="border-color:{color_for(rid)}" title="{esc(title)}">{seg}</mark>')
        else:
            out.append(seg)
    return "".join(out)


def _fmt_time(sec: float | None) -> str:
    if sec is None:
        return ""
    s = int(sec)
    return f"{s // 3600:d}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60:d}:{s % 60:02d}"


def render_html(result: dict[str, Any]) -> str:
    score = result["score"]
    h = result["hook"]
    m = result["metrics"]
    by_turn: dict[int, list[dict[str, Any]]] = {}
    for f in result["findings"]:
        by_turn.setdefault(f["turn_index"], []).append(f)

    rows = []
    for r in result["rules"]:
        weight = "scaled: 0 at target, cap at 60%" if r["id"] == "ML006" else f"{r['per_hit']:g} per hit, cap {r['cap']:g}"
        rows.append(
            f"<tr><td><span class='dot' style='background:{color_for(r['id'])}'></span>{esc(r['id'])}</td>"
            f"<td><b>{esc(r['name'])}</b><br><span class='muted'>{esc(r['description'])}</span></td>"
            f"<td class='n'>{esc(r.get('display', r['count']))}</td><td>{esc(weight)}</td><td class='n'>-{r['penalty']:g}</td></tr>"
        )
    for g in result["good_behaviours"]:
        rows.append(
            f"<tr><td><span class='dot' style='background:{GOOD_COLOR}'></span>{esc(g['id'])}</td>"
            f"<td><b>{esc(g['name'])}</b><br><span class='muted'>{esc(g['description'])}</span></td>"
            f"<td class='n'>{g['count']}</td><td>+{g['per_hit']:g} per question</td><td class='n'></td></tr>"
        )
    rows.append(
        f"<tr><td></td><td><b>Good-behaviour bonus</b> (capped at +{result['scoring']['bonus_cap']:g})</td>"
        f"<td></td><td></td><td class='n'>+{result['scoring']['bonus']:g}</td></tr>"
    )

    turns_html = []
    for t in result["turns"]:
        fs = by_turn.get(t["index"], [])
        anti = [f for f in fs if f["kind"] == "anti"]
        good = [f for f in fs if f["kind"] == "good"]
        marks = [(a, b, f["rule_id"], f"{f['rule_id']} {f['rule_name']}") for f in fs for a, b in f["spans"]]
        cls = ["turn", t["role"]]
        if anti:
            cls.append("flag")
        elif good:
            cls.append("goodturn")
        tags = "".join(f"<span class='tag' style='background:{color_for(f['rule_id'])}'>{esc(f['rule_name'])}</span>" for f in fs)
        notes = "".join(
            f"<div class='note'>{esc(f['message'])}</div>"
            + (f"<div class='fix'><b>Try instead:</b> {esc(f['suggestion'])}</div>" if f["suggestion"] else "")
            for f in anti
        )
        role = "Interviewer" if t["role"] == "I" else "Participant"
        turns_html.append(
            f"<div class='{' '.join(cls)}' id='t{t['index'] + 1}'><div class='who'>#{t['index'] + 1} {esc(t['speaker'])}"
            f"<small>{role} {esc(_fmt_time(t['start']))}</small></div>"
            f"<div><div>{_highlight(t['text'], marks)}</div>{tags and '<div>' + tags + '</div>'}{notes}</div></div>"
        )

    llm_html = ""
    if result.get("llm"):
        llm = result["llm"]
        labels = "".join(
            f"<li>#{esc(x['turn'])} <code>{esc(x['label'])}</code> {esc(x['question'])} <span class='muted'>{esc(x['why'])}</span></li>"
            for x in llm.get("labels", [])
        )
        llm_html = (
            f"<h2>LLM coaching notes</h2><div class='llm'><p class='muted'>Provider: {esc(llm.get('provider', ''))}. "
            "These notes are advisory and never change the deterministic score above.</p>"
            f"<p>{esc(llm.get('coaching', ''))}</p>"
            + (f"<p><b>Habit to practise:</b> {esc(llm.get('habit', ''))}</p>" if llm.get("habit") else "")
            + (f"<ul>{labels}</ul>" if labels else "")
            + "</div>"
        )

    card = render_svg(result)
    card_uri = "data:image/svg+xml;base64," + base64.b64encode(card.encode("utf-8")).decode("ascii")
    talk = h["talk_ratio_pct"]
    target = result["scoring"]["talk_target_pct"]
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer">
<title>Interviewer Score {score}/100 - {esc(result["source"])}</title>
<style>{CSS}</style></head>
<body><main>
<h1>Interviewer Score report</h1>
<div class="muted">{esc(result["source"])} · interviewer: {esc(", ".join(result["interviewer"]))} (detected by {esc(result["interviewer_detection"])}) · participants: {esc(", ".join(result["participants"]) or "-")} · momtest-lint {esc(result["version"])}</div>
<h2>Score</h2>
<div class="card hero">
  <div><div class="score" style="color:{score_color(score)}">{score}<small>/100</small></div>
  <span class="grade" style="background:{score_color(score)}">{esc(result["grade"])} · {esc(result["grade_label"])}</span></div>
  <div class="stats">
    <div class="stat"><span class="muted">Leading questions</span><b>{h["leading_questions"]}</b></div>
    <div class="stat"><span class="muted">Interviewer talk time</span><b>{talk}%</b>
      <div class="bar"><span style="width:{min(100, talk)}%;background:{"#30a46c" if talk <= target else "#e5484d"}"></span></div>
      <span class="muted">target &le; {target}%</span></div>
    <div class="stat"><span class="muted">Future-tense traps</span><b>{h["future_tense_traps"]}</b></div>
  </div>
</div>
<p class="muted">{m["questions"]} questions · {m["good_questions"]} credited as good · {m["interviewer_turns"]} interviewer turns · avg participant answer {m["avg_participant_words_per_turn"]} words · longest interviewer turn {m["longest_interviewer_turn_words"]} words</p>
<h2>How the score was computed</h2>
<div class="card"><table><thead><tr><th>Rule</th><th>Pattern</th><th>Count</th><th>Weight</th><th>Penalty</th></tr></thead>
<tbody>{"".join(rows)}</tbody></table>
<p class="muted"><code>{esc(result["scoring"]["formula"])}</code></p></div>
<h2>Highlighted transcript</h2>
<p class="muted">Flagged interviewer turns have a red edge, credited questions a green edge. Hover a highlight to see the rule.</p>
{"".join(turns_html)}
{llm_html}
<h2>Share card</h2>
<img src="{card_uri}" alt="Interviewer Score share card" style="max-width:100%;border-radius:12px">
<footer>Generated locally by momtest-lint. Deterministic: the same transcript always gets the same score. It grades interviewing technique, never people.</footer>
</main></body></html>
"""
