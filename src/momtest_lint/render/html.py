"""Self-contained HTML report, laid out as a graded interview paper.

No JavaScript, no external fonts, images or CDNs: the fonts are embedded as data URIs,
a strict CSP meta tag is set and every piece of transcript-derived text goes through
``esc``. Light and dark themes follow ``prefers-color-scheme`` or ``data-theme`` on
``<html>``.
"""

from __future__ import annotations

from itertools import pairwise
from typing import Any

from . import esc
from .fonts import MONO, SANS, font_face_css
from .paper import grade_stamp, strip, tick_path, turn_marks
from .presentation import enhance_report
from .story import SHORT, context, credited_turns, fmt_time, headline, interviewer_name, participant_name, teacher_note

CSP = "default-src 'none'; style-src 'unsafe-inline'; img-src data:; font-src data:"

DETECTION = {
    "flag": "set with --interviewer",
    "label": "labelled in the transcript",
    "most-questions": "guessed: asks the most questions",
}

# Strip variants: (class, viewBox width, base rows, turns per row, lane, note size, margin, circles).
VARIANTS = (
    ("s-l", 1040, 2, 24, 22, 15, 64, 4),
    ("s-m", 720, 3, 14, 20, 15, 56, 3),
    ("s-s", 520, 4, 10, 18, 14, 52, 3),
    ("s-xs", 336, 5, 6, 16, 13, 48, 2),
)

CSS = """
:root{--ground:#FFFFFF;--sheet:#FFFFFF;--ink:#111111;--ink2:#555555;--rule:#E4E4E4;--pen:#D7261E;--pent:#D7261E;
--band:#D7261E;--onband:#FFFFFF;--bandrule:rgba(255,255,255,.55);--lanep:#C2C2C2;--margin:rgba(215,38,30,.35);
--sans:SANS_STACK;--mono:MONO_STACK;--gutter:max(5vw,16px);color-scheme:light}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--ground:#121212;--sheet:#1B1B1B;--ink:#F2F2F2;
--ink2:#ABABAB;--rule:#333333;--pent:#F2554C;--band:#B81F18;--lanep:#5C5C5C;--margin:rgba(242,85,76,.4);color-scheme:dark}}
:root[data-theme=dark]{--ground:#121212;--sheet:#1B1B1B;--ink:#F2F2F2;--ink2:#ABABAB;--rule:#333333;--pent:#F2554C;
--band:#B81F18;--lanep:#5C5C5C;--margin:rgba(242,85,76,.4);color-scheme:dark}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--ground);color:var(--ink);font:400 16px/1.55 var(--sans);font-feature-settings:"tnum" 0}
.wrap{width:min(1120px,calc(100% - 2*var(--gutter)));margin-inline:auto}
a{color:inherit;text-underline-offset:3px}
.mono,code{font-family:var(--mono);font-size:13px}
/* 1. Band */
.band{background:var(--band);color:var(--onband);padding:32px 0 144px}
.kicker{margin:0 0 12px;font-size:16px;overflow-wrap:anywhere}
h1{margin:0;font-size:clamp(36px,5.2vw,52px);line-height:1.05;letter-spacing:-.02em;font-weight:800;max-width:22ch;text-wrap:balance}
.lede{margin:12px 0 0;max-width:70ch;text-wrap:pretty}
.figs{display:flex;flex-wrap:wrap;align-items:stretch;margin:24px 0 0;padding:0;gap:16px 0}
.fig{display:flex;flex-direction:column;justify-content:flex-end;min-width:0;padding:0 32px;border-left:1px solid var(--bandrule)}
.fig:first-child{padding-left:0;border-left:0}
.num{font-size:44px;font-weight:800;line-height:1;letter-spacing:-.02em;font-variant-numeric:tabular-nums}
.hero .num{font-size:96px;font-weight:900;letter-spacing:-.04em;margin-bottom:-.08em}
.num small{font-size:24px;font-weight:700;letter-spacing:0}
.lab{margin-top:8px;font-size:13px;line-height:1.35;min-height:2.7em}
/* 2. The graded paper */
.paper{position:relative;margin:-112px 0 0;background:var(--sheet);border:1px solid var(--rule);padding:32px 40px 32px}
.paper-head{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:24px;align-items:start}
.fields{margin:0;display:grid;grid-template-columns:minmax(0,.9fr) minmax(0,.6fr) minmax(0,1.5fr);gap:8px 24px;align-self:center}
.fields div{display:flex;flex-direction:column;min-width:0;border-bottom:1px solid var(--rule);padding-bottom:6px}
.fields dt{font-size:13px;color:var(--ink2)}
.fields dd{margin:0;font-weight:700;overflow-wrap:anywhere}
.fields dd span{display:block;font-weight:400;color:var(--ink2);font-size:13px}
.grade{display:flex;align-items:center;gap:8px;color:var(--pent)}
.grade svg{width:112px;height:112px;display:block}
.grade p{margin:0;font-weight:700;font-size:24px;line-height:1.1;font-variant-numeric:tabular-nums}
.grade p span{display:block;font-size:13px;font-weight:700}
.strip{margin:16px 0 0}
.strip svg{display:block;width:100%;height:auto;overflow:visible}
.s-m,.s-s,.s-xs{display:none}
.pi{fill:var(--ink)}.pp{fill:var(--lanep)}.pr{stroke:var(--rule);stroke-width:1}
.pen{fill:none;stroke:var(--pen);stroke-width:2.4;stroke-linecap:round;stroke-linejoin:round}
.stamp{stroke-width:4}.pent{fill:var(--pent)}.t2{fill:var(--ink2)}.pm{stroke:var(--margin);stroke-width:1.5}
.legend{margin:16px 0 0;font-size:13px;color:var(--ink2);max-width:90ch}
.teacher{margin:16px 0 0;color:var(--pent);font-weight:700;font-size:24px;line-height:1.25;letter-spacing:-.01em}
/* 3. Details */
section{margin-top:64px}
h2{font-size:24px;font-weight:700;line-height:1.2;margin:0 0 8px;letter-spacing:-.01em}
.intro{margin:0 0 24px;color:var(--ink2);max-width:70ch}
.scroll{overflow-x:auto;-webkit-overflow-scrolling:touch}
table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
th{font-size:13px;font-weight:400;color:var(--ink2);text-align:left;padding:8px 16px 8px 0;border-bottom:1px solid var(--ink)}
td{padding:12px 16px 12px 0;border-bottom:1px solid var(--rule);vertical-align:top}
th.n,td.n{text-align:right}
td .id{color:var(--ink2);margin-left:8px}
td .d{display:block;font-size:13px;color:var(--ink2);max-width:60ch}
td.w{font-size:13px;color:var(--ink2);white-space:nowrap}
td.pen-cell{white-space:nowrap;width:168px}
.pts{display:inline-block;min-width:5ch;text-align:right}.meter{display:inline-block;width:88px;height:8px;background:var(--rule);vertical-align:middle;margin-right:12px}
.meter i{display:block;height:100%;background:var(--pen)}
tr.total td{border-bottom:0;border-top:1px solid var(--ink);font-weight:700}tr.total .d{font-weight:400}
.formula{margin:16px 0 0;color:var(--ink2);font-size:13px}
.formula code{display:block;margin-top:4px;white-space:pre-wrap;overflow-wrap:anywhere}
.group{padding:24px 0;border-top:1px solid var(--rule)}
.group:first-of-type{border-top:1px solid var(--ink)}
h3{margin:0;font-size:16px;font-weight:700;display:flex;flex-wrap:wrap;gap:4px 16px;align-items:baseline}
h3 span{font-weight:400;color:var(--ink2);font-size:13px}
.group > p{margin:4px 0 0;color:var(--ink2);font-size:13px;max-width:70ch}
.fixes{list-style:none;margin:16px 0 0;padding:0;display:grid;gap:16px}
.fixes li{display:grid;grid-template-columns:136px minmax(0,1fr);gap:16px}
.ref{font-family:var(--mono);font-size:13px;color:var(--ink2);text-decoration:none;padding-top:2px;white-space:nowrap}
a.ref:hover,a.ref:focus-visible{color:var(--pent);text-decoration:underline}
.fixes q{display:block;max-width:70ch;overflow-wrap:anywhere}
.fixes q.inline{display:inline}.fixes q::before{content:"\\201C"}.fixes q::after{content:"\\201D"}
.try{margin:4px 0 0;max-width:70ch}
.try b{color:var(--pent)}
.tick{width:16px;height:14px;vertical-align:-1px;margin-right:6px}
.tick path{fill:none;stroke:var(--pen);stroke-width:2.4;stroke-linecap:round;stroke-linejoin:round}
.transcript{list-style:none;margin:0;padding:0;border-top:1px solid var(--ink)}
.turn{display:grid;grid-template-columns:96px minmax(0,70ch) minmax(160px,1fr);gap:8px 24px;padding:16px 0;border-bottom:1px solid var(--rule)}
.turn:target{background:color-mix(in srgb,var(--pen) 7%,transparent)}
.tref{font-family:var(--mono);font-size:13px;color:var(--ink2);display:flex;flex-direction:column;align-items:flex-start;gap:2px}
.no{display:inline-grid;place-items:center;min-width:30px;height:30px;border-radius:50%;border:2px solid transparent;color:var(--ink);font-weight:700;font-variant-numeric:tabular-nums}
.flag .no{border:2px solid var(--pen);color:var(--pent)}
.who{margin:0;font-weight:700}
.who span{font-weight:400;color:var(--ink2);font-size:13px;margin-left:8px}
.text{margin:4px 0 0;overflow-wrap:anywhere}
.P .text{color:var(--ink)}
mark{background:none;color:inherit;text-decoration:underline;text-decoration-color:var(--pen);text-decoration-thickness:2px;text-underline-offset:4px;text-decoration-skip-ink:none}
mark.good{text-decoration-style:dotted;text-decoration-color:var(--ink2)}
.notes{display:flex;flex-direction:column;gap:2px;color:var(--pent);font-weight:700;font-size:16px;line-height:1.4;padding-top:2px}
.notes p{margin:0}
.llm p{max-width:70ch}.llm ul{padding-left:20px}
/* 4. Footer lockup */
.lockup{margin-top:80px;padding:24px 0 48px;border-top:1px solid var(--rule);font-size:13px;color:var(--ink2)}
.lockup p{margin:0;display:flex;flex-wrap:wrap;gap:4px 16px}
.lockup b{color:var(--ink)}
.lockup .privacy{margin-top:8px;display:block;max-width:90ch}
@media (max-width:1119px){.s-l{display:none}.s-m{display:block}}
@media (max-width:999px){.fields{grid-template-columns:1fr 1fr}.fields div:last-child{grid-column:1/-1}
.figs{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px 24px}
.fig{padding:12px 0 0;border-left:0;border-top:1px solid var(--bandrule)}.fig.hero{grid-column:1/-1;border-top:0;padding-top:0}}
@media (max-width:759px){.s-m{display:none}.s-s{display:block}.paper{padding:24px}
.turn{grid-template-columns:72px minmax(0,1fr)}.notes{grid-column:2;flex-direction:row;flex-wrap:wrap;gap:4px 16px}
.fixes li{grid-template-columns:1fr;gap:4px}}
@media (max-width:559px){.s-s{display:none}.s-xs{display:block}.paper{padding:16px;margin-top:-120px}
.band{padding:32px 0 144px}.figs{grid-template-columns:1fr 1fr}
.num{font-size:32px}.hero .num{font-size:72px}.lab{min-height:0}.fig{justify-content:flex-start}.figs{margin-top:16px;gap:12px}
.paper-head{grid-template-columns:minmax(0,1fr) 96px;gap:12px}.grade{flex-direction:column;gap:0}
.grade svg{width:88px;height:88px}.grade p{font-size:16px;text-align:center}
.fields{grid-template-columns:1fr}.teacher{font-size:16px}td.pen-cell{width:auto}.meter{display:none}.w{display:none}
.turn{grid-template-columns:44px minmax(0,1fr);gap:4px 12px}}
@media (prefers-reduced-motion:no-preference){html{scroll-behavior:smooth}}
""".replace("SANS_STACK", SANS).replace("MONO_STACK", MONO)


def _highlight(text: str, marks: list[tuple[int, int, str, str]]) -> str:
    """Wrap spans in <mark>. ``marks`` = (start, end, kind, title). Text is escaped segment by segment."""
    if not marks:
        return esc(text)
    points = sorted({0, len(text), *[min(len(text), max(0, p)) for a, b, _, _ in marks for p in (a, b)]})
    out = []
    for a, b in pairwise(points):
        if a >= b:
            continue
        seg = esc(text[a:b])
        cover = [mk for mk in marks if mk[0] <= a and mk[1] >= b]
        if cover:
            anti = [mk for mk in cover if mk[2] == "anti"]
            kind, title = (anti or cover)[0][2], (anti or cover)[0][3]
            cls = "" if kind == "anti" else ' class="good"'
            out.append(f'<mark{cls} title="{esc(title)}">{seg}</mark>')
        else:
            out.append(seg)
    return "".join(out)


def _tick() -> str:
    return f'<svg class="tick" viewBox="0 0 18 14" aria-hidden="true"><path d="{tick_path(1.5, 1)}"/></svg>'


def _figures(result: dict[str, Any]) -> str:
    h, m = result["hook"], result["metrics"]
    target = result["scoring"]["talk_target_pct"]
    figs = [
        ("hero", f"{result['score']}<small>/100</small>", f"Interviewer Score, grade {esc(result['grade'])}"),
        ("", f"{h['talk_ratio_pct']:g}%", f"Interviewer talk time,<br>target {target}% or less"),
        ("", str(h["leading_questions"]), "Leading questions"),
        ("", str(h["future_tense_traps"]), "Future-tense traps"),
        ("", str(m["good_questions"]), "Questions credited<br>as good"),
    ]
    return "".join(
        f'<div class="fig {cls}"><span class="num">{num}</span><span class="lab">{lab}</span></div>' for cls, num, lab in figs
    )


def _paper(result: dict[str, Any]) -> str:
    m = result["metrics"]
    iv, pv = interviewer_name(result), participant_name(result)
    dur = fmt_time(m.get("duration_seconds")) if m.get("duration_seconds") else ""
    transcript = f"{result['source']}, {m['turns']} turns" + (f", {dur}" if dur else "")
    participants = ", ".join(result["participants"]) or "-"
    fields = (
        f"<div><dt>Interviewer</dt><dd>{esc(', '.join(result['interviewer']))}"
        f"<span>{esc(DETECTION.get(result['interviewer_detection'], result['interviewer_detection']))}</span></dd></div>"
        f"<div><dt>Participant{'s' if len(result['participants']) > 1 else ''}</dt><dd>{esc(participants)}</dd></div>"
        f"<div><dt>Transcript</dt><dd>{esc(transcript)}</dd></div>"
    )
    stamp = (
        f'<svg viewBox="0 0 140 140" role="img" aria-label="Grade {esc(result["grade"])}">'
        f"{grade_stamp(result['grade'], 70, 70, 54, 84)}</svg>"
    )
    strips = []
    n = len(result["turns"])
    for cls, width, base_rows, per_row, lane, note, margin, circles in VARIANTS:
        rows = min(8, max(base_rows, -(-n // per_row)))
        body, height = strip(result, width, rows, lane=lane, note_size=note, label_size=13, margin=margin, circles=circles)
        strips.append(
            f'<div class="strip {cls}"><svg viewBox="0 -2 {width} {height + 4:.0f}" role="img" '
            f'aria-labelledby="legend">{body}</svg></div>'
        )
    flagged = len(turn_marks(result))
    credited = len(credited_turns(result))
    who_i = iv if not iv.startswith("The ") else "The interviewer"
    legend = (
        f"The transcript, turn by turn: each block is as wide as its word count. {esc(who_i)}'s turns sit above the line in ink, "
        f"{esc(pv)}'s hang below it in grey. {flagged} turn{'s' if flagged != 1 else ''} carry red-pen marks (the costliest are "
        f"circled, the rest underlined) and {credited} question{'s' if credited != 1 else ''} earned a tick."
    )
    return (
        f'<figure class="paper" aria-label="Graded transcript">'
        f'<div class="paper-head"><dl class="fields">{fields}</dl>'
        f'<div class="grade">{stamp}<p>{result["score"]}/100<span>{esc(result["grade_label"])}</span></p></div></div>'
        f"{''.join(strips)}"
        f'<figcaption class="legend" id="legend">{legend}</figcaption>'
        f'<p class="teacher">{esc(teacher_note(result))}</p>'
        f"</figure>"
    )


def _table(result: dict[str, Any]) -> str:
    rows = []
    for r in result["rules"]:
        weight = "0 at target, cap at 60%" if r["id"] == "ML006" else f"−{r['per_hit']:g} each, cap {r['cap']:g}"
        share = 0 if not r["cap"] else min(100, round(100 * r["penalty"] / r["cap"]))
        pen = f"−{r['penalty']:g}" if r["penalty"] else "0"
        meter = f"<span class='meter' aria-hidden='true'><i style='width:{share}%'></i></span>" if r["penalty"] else ""
        rows.append(
            f"<tr><td><b>{esc(r['name'])}</b><span class='id mono'>{esc(r['id'])}</span>"
            f"<span class='d'>{esc(r['description'])}</span></td>"
            f"<td class='n'>{esc(r.get('display', r['count']))}</td><td class='w'>{esc(weight)}</td>"
            f"<td class='n pen-cell'>{meter}<span class='pts'>{pen}</span></td></tr>"
        )
    for g in result["good_behaviours"]:
        rows.append(
            f"<tr><td><b>{esc(g['name'])}</b><span class='id mono'>{esc(g['id'])}</span>"
            f"<span class='d'>{esc(g['description'])}</span></td>"
            f"<td class='n'>{g['count']}</td><td class='w'>+{g['per_hit']:g} each</td><td class='n pen-cell'></td></tr>"
        )
    s = result["scoring"]
    rows.append(
        f"<tr><td>Good-behaviour bonus <span class='d'>Capped at +{s['bonus_cap']:g}</span></td><td></td><td class='w'></td>"
        f"<td class='n pen-cell'>+{s['bonus']:g}</td></tr>"
    )
    rows.append(
        f"<tr class='total'><td>Interviewer Score<span class='d'>100 − {s['total_penalty']:g} + {s['bonus']:g}</span></td><td></td><td class='w'></td>"
        f"<td class='n pen-cell'>{result['score']}</td></tr>"
    )
    return (
        '<div class="scroll"><table><thead><tr><th>Rule</th><th class="n">Count</th><th class="w">Weight</th>'
        f'<th class="n">Points</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>'
        f'<p class="formula">Formula, clamped to 0 to 100:<code>{esc(s["formula"])}</code></p>'
    )


def _ref(result: dict[str, Any], idx: int) -> str:
    t = result["turns"][idx]
    bits = [f"#{idx + 1}", f"line {t['line']}"]
    if t.get("start") is not None:
        bits.append(fmt_time(t["start"]))
    return f'<a class="ref" href="#t{idx + 1}">{esc(" · ".join(bits[:2]))}</a>'


def _fixes(result: dict[str, Any]) -> str:
    by_rule: dict[str, list[dict[str, Any]]] = {}
    for f in result["findings"]:
        by_rule.setdefault(f["rule_id"], []).append(f)
    groups = []
    for r in sorted(result["rules"], key=lambda r: (-r["penalty"], -r["count"])):
        fs = by_rule.get(r["id"], [])
        if not fs:
            continue
        times = f"{r['display']} of words" if r["id"] == "ML006" else f"{len(fs)} time{'s' if len(fs) != 1 else ''}"
        items = "".join(
            f"<li>{_ref(result, f['turn_index'])}<div><q>{esc(f['quote'])}</q>"
            + (f"<p class='try'><b>Try:</b> {esc(f['suggestion'])}</p>" if f["suggestion"] else "")
            + "</div></li>"
            for f in fs
        )
        groups.append(
            f"<div class='group'><h3>{esc(r['name'])}<span>{esc(times)}, −{r['penalty']:g} of {r['cap']:g} possible</span></h3>"
            f"<p>{esc(r['description'])}</p><ol class='fixes'>{items}</ol></div>"
        )
    for g in result["good_behaviours"]:
        fs = by_rule.get(g["id"], [])
        if not fs:
            continue
        items = "".join(
            f"<li>{_ref(result, f['turn_index'])}<div>{_tick()}<q class='inline'>{esc(f['quote'])}</q></div></li>" for f in fs
        )
        groups.append(
            f"<div class='group'><h3>{_tick()}{esc(g['name'])}<span>{len(fs)} credited, +{g['per_hit']:g} each</span></h3>"
            f"<p>{esc(g['description'])}</p><ol class='fixes'>{items}</ol></div>"
        )
    if not groups:
        return "<p class='intro'>No questions to mark.</p>"
    return "".join(groups)


def _transcript(result: dict[str, Any]) -> str:
    by_turn: dict[int, list[dict[str, Any]]] = {}
    for f in result["findings"]:
        by_turn.setdefault(f["turn_index"], []).append(f)
    out = []
    for t in result["turns"]:
        fs = by_turn.get(t["index"], [])
        anti = [f for f in fs if f["kind"] == "anti"]
        good = [f for f in fs if f["kind"] == "good"]
        marks = [(a, b, f["kind"], f"{f['rule_id']} {f['rule_name']}") for f in fs for a, b in f["spans"]]
        notes = []
        for f in anti:
            label = esc(SHORT.get(f["rule_id"], f["rule_name"]))
            if label not in notes:
                notes.append(label)
        notes += [f"{_tick()}{esc(SHORT.get(f['rule_id'], f['rule_name']))}" for f in good if not anti]
        role = "interviewer" if t["role"] == "I" else "participant"
        time = fmt_time(t.get("start"))
        cls = f"turn {t['role']}" + (" flag" if anti else "")
        out.append(
            f'<li class="{cls}" id="t{t["index"] + 1}"><div class="tref"><span class="no">{t["index"] + 1}</span>'
            f"{f'<span>{esc(time)}</span>' if time else ''}<span>line {t['line']}</span></div>"
            f'<div><p class="who">{esc(t["speaker"])}<span>{role}</span></p><p class="text">{_highlight(t["text"], marks)}</p></div>'
            f'<div class="notes">{"".join(f"<p>{n}</p>" for n in notes)}</div></li>'
        )
    return f'<ol class="transcript">{"".join(out)}</ol>'


def _llm(result: dict[str, Any]) -> str:
    llm = result.get("llm")
    if not llm:
        return ""
    labels = "".join(
        f"<li><span class='mono'>#{esc(x['turn'])} {esc(x['label'])}</span> {esc(x['question'])} "
        f"<span class='d'>{esc(x['why'])}</span></li>"
        for x in llm.get("labels", [])
    )
    return (
        f"<section class='llm'><h2>LLM coaching notes</h2><p class='intro'>From {esc(llm.get('provider', ''))}. "
        "Advisory only: these notes never change the score above.</p>"
        f"<p>{esc(llm.get('coaching', ''))}</p>"
        + (f"<p><b>Habit to practise:</b> {esc(llm.get('habit', ''))}</p>" if llm.get("habit") else "")
        + (f"<ul>{labels}</ul>" if labels else "")
        + "</section>"
    )


@enhance_report
def render_html(result: dict[str, Any]) -> str:
    score = result["score"]
    title = headline(result)
    sent = (
        "Only the LLM notes section involved a network call, at your request."
        if result.get("llm")
        else "Nothing was sent anywhere."
    )
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer">
<meta name="color-scheme" content="light dark">
<title>{esc(title)}: Interviewer Score {score}/100</title>
<style>{font_face_css(mono=True)}{CSS}</style></head>
<body>
<header class="band"><div class="wrap">
<p class="kicker">momtest-lint report for {esc(result["source"])}</p>
<h1>{esc(title)}</h1>
<p class="lede">{esc(context(result))}</p>
<div class="figs">{_figures(result)}</div>
</div></header>
<main class="wrap">
{_paper(result)}
<section><h2>Where the marks went</h2>
<p class="intro">Every rule, how often it fired and what it cost. The bars show each penalty against its cap.</p>
{_table(result)}</section>
<section><h2>Fixes, grouped by rule</h2>
<p class="intro">Each flagged question with a better one to ask next time. Turn numbers link to the transcript below.</p>
{_fixes(result)}</section>
<section><h2>Marked transcript</h2>
<p class="intro">Red underlines show the words that triggered a rule; the margin names it. Circled numbers are flagged turns.</p>
{_transcript(result)}</section>
{_llm(result)}
</main>
<footer class="wrap lockup"><p><b>momtest-lint</b><span>Part of the PM tools family</span><span>github.com/yashkkapilesh/momtest-lint</span></p>
<p class="privacy">Generated locally by momtest-lint {esc(result["version"])}. {sent} Deterministic: the same transcript always gets the same score. It grades interviewing technique, never people.</p></footer>
</body></html>
"""
