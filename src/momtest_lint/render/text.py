"""Terminal renderer: the finding first, then aligned figures, the marks and the top fixes.

Fits 80 columns. Colour is opt-in (the CLI turns it on for a TTY unless ``NO_COLOR`` is
set): bold for the finding, the red-pen colour for the score, nothing else.
"""

from __future__ import annotations

import textwrap
from typing import Any

from .story import SHORT, headline, participant_name

WIDTH = 80
_RED = "\x1b[1;38;2;215;38;30m"
_BOLD = "\x1b[1m"
_DIM = "\x1b[2m"
_RESET = "\x1b[0m"

DETECTION = {
    "flag": "set with --interviewer",
    "label": "labelled in the transcript",
    "most-questions": "guessed: asks the most questions",
}


def _clip(text: str, width: int) -> str:
    text = str(text).replace("\n", " ")
    return text if len(text) <= width else text[: width - 3].rstrip() + "..."


def _wrap(text: str, indent: int, max_lines: int = 3) -> list[str]:
    pad = " " * indent
    lines = textwrap.wrap(" ".join(str(text).split()), width=WIDTH - indent, break_long_words=True) or [""]
    if len(lines) > max_lines:
        lines = [*lines[: max_lines - 1], _clip(" ".join(lines[max_lines - 1 :]), WIDTH - indent)]
    return [pad + ln for ln in lines]


def render_text(result: dict[str, Any], max_fixes: int = 8, color: bool = False) -> str:
    def c(code: str, s: str) -> str:
        return f"{code}{s}{_RESET}" if color else s

    m, h, s = result["metrics"], result["hook"], result["scoring"]
    detection = DETECTION.get(result["interviewer_detection"], result["interviewer_detection"])
    lines = [
        c(_DIM, _clip(f"momtest-lint {result['version']}   {result['source']}", WIDTH)),
        _clip(f"Interviewer  {', '.join(result['interviewer'])} ({detection})", WIDTH),
        _clip(f"Participant  {', '.join(result['participants']) or participant_name(result)}", WIDTH),
        "",
        c(_BOLD, _clip(headline(result), WIDTH)),
        _clip(f"Interviewer Score  {result['score']}/100  grade {result['grade']}, {result['grade_label']}", WIDTH).replace(
            f"  {result['score']}/100  ", f"  {c(_RED, str(result['score']) + '/100')}  ", 1
        ),
        "",
        f"  {'Interviewer talk time':<26}{h['talk_ratio_pct']:>6g}%  target {s['talk_target_pct']}% or less",
        f"  {'Leading questions':<26}{h['leading_questions']:>7}",
        f"  {'Future-tense traps':<26}{h['future_tense_traps']:>7}",
        f"  {'Questions asked':<26}{m['questions']:>7}  {m['good_questions']} credited as good",
        "",
        c(_BOLD, f"{'Where the marks went':<48}{'Count':>8}{'Points':>9}{'Cap':>7}"),
    ]
    for r in result["rules"]:
        pts = f"-{r['penalty']:g}" if r["penalty"] else "0"
        lines.append(f"  {r['id']:<7}{_clip(r['name'], 39):<39}{r.get('display', r['count']):>8}{pts:>9}{r['cap']:>7g}")
    lines.append(
        f"  {'':<7}{'Good-behaviour bonus':<39}{m['good_questions']:>8}{'+' + format(s['bonus'], 'g'):>9}{s['bonus_cap']:>7g}"
    )
    lines.append(
        f"  {'':<7}{'Interviewer Score, 100 - ' + format(s['total_penalty'], 'g') + ' + ' + format(s['bonus'], 'g'):<47}{result['score']:>9}"
    )

    fixes = [f for f in result["findings"] if f["kind"] == "anti" and f["suggestion"]]
    if fixes and max_fixes > 0:
        lines += ["", c(_BOLD, f"Top fixes, {min(len(fixes), max_fixes)} of {len(fixes)}")]
        for f in fixes[:max_fixes]:
            t = result["turns"][f["turn_index"]]
            ref = f"#{f['turn_index'] + 1}  line {t['line']}"
            lines.append(f"  {ref:<16}{SHORT.get(f['rule_id'], f['rule_name'])}")
            lines += _wrap(f'"{f["quote"]}"', 6, 2)
            lines += _wrap(f"Try: {f['suggestion']}", 6, 3)
    good = [f for f in result["findings"] if f["kind"] == "good"]
    if good:
        lines += ["", c(_BOLD, "Keep doing")]
        for f in good[:3]:
            t = result["turns"][f["turn_index"]]
            ref = f"#{f['turn_index'] + 1}  line {t['line']}"
            lines.append(f"  {ref:<16}{SHORT.get(f['rule_id'], f['rule_name'])}")
            lines += _wrap(f'"{f["quote"]}"', 6, 2)
    if result.get("llm"):
        llm = result["llm"]
        lines += ["", c(_BOLD, f"LLM coaching notes ({llm.get('provider')}; never changes the score)")]
        lines += _wrap(llm.get("coaching", ""), 2, 6)
        if llm.get("habit"):
            lines += _wrap(f"Habit to practise: {llm['habit']}", 2, 3)
    return "\n".join(lines) + "\n"
