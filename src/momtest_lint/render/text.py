"""Plain-text terminal renderer (the "Interviewer Score card")."""

from __future__ import annotations

from typing import Any


def _turn_label(result: dict[str, Any], idx: int) -> str:
    t = result["turns"][idx]
    return f"#{idx + 1} {t['speaker']}"


def render_text(result: dict[str, Any], max_fixes: int = 8) -> str:
    m = result["metrics"]
    h = result["hook"]
    lines = [
        f"momtest-lint {result['version']} · {result['source']}",
        f"Interviewer: {', '.join(result['interviewer'])} (detected by {result['interviewer_detection']})"
        f" · Participants: {', '.join(result['participants']) or '-'}",
        "",
        "  +-------------------------------------------+",
        f"  |  INTERVIEWER SCORE  {result['score']:>3}/100   grade {result['grade']}     |",
        f"  |  {result['grade_label']:<41}|",
        "  +-------------------------------------------+",
        f"  Leading questions       {h['leading_questions']}",
        f"  Interviewer talk time   {h['talk_ratio_pct']}%  (target <= {result['scoring']['talk_target_pct']}%)",
        f"  Future-tense traps      {h['future_tense_traps']}",
        f"  Questions asked         {m['questions']}  ({m['good_questions']} credited as good)",
        "",
        "  Rule                          Count   Penalty",
    ]
    for r in result["rules"]:
        lines.append(f"  {r['id']} {r['name']:<24}{r.get('display', r['count']):>5}   -{r['penalty']:g} (cap {r['cap']:g})")
    lines.append(
        f"  Good-behaviour bonus          {m['good_questions']:>5}   +{result['scoring']['bonus']:g} (cap {result['scoring']['bonus_cap']:g})"
    )
    fixes = [f for f in result["findings"] if f["kind"] == "anti" and f["suggestion"]]
    if fixes:
        lines += ["", f"Top fixes ({min(len(fixes), max_fixes)} of {len(fixes)}):"]
        for f in fixes[:max_fixes]:
            lines.append(f"  {_turn_label(result, f['turn_index'])} [{f['rule_id']} {f['rule_name']}]")
            lines.append(f'     "{f["quote"]}"')
            lines.append(f"     -> {f['suggestion']}")
    good = [f for f in result["findings"] if f["kind"] == "good"]
    if good:
        lines += ["", "Keep doing:"]
        for f in good[:3]:
            lines.append(f'  {_turn_label(result, f["turn_index"])} [{f["rule_name"]}] "{f["quote"]}"')
    if result.get("llm"):
        llm = result["llm"]
        lines += ["", f"LLM coaching notes ({llm.get('provider')}; does not change the score):", f"  {llm.get('coaching', '')}"]
        if llm.get("habit"):
            lines.append(f"  Habit to practise: {llm['habit']}")
    return "\n".join(lines) + "\n"
