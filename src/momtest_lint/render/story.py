"""Plain-language wording shared by every visual surface: the finding, its context and the margin notes.

Everything here is derived deterministically from the analysis result. It describes
interviewing technique, never the person.
"""

from __future__ import annotations

from typing import Any

SHORT = {
    "ML001": "Leading",
    "ML002": "Future-tense",
    "ML003": "Pitching",
    "ML004": "Compliment fishing",
    "ML005": "Closed",
    "ML006": "Monologue",
    "ML007": "Stacked",
    "ML008": "Missed follow-up",
    "GB001": "Past-specific",
    "GB002": "Walk-through",
    "GB003": "Dug deeper",
    "GB004": "Workaround probe",
}

# Lower-case noun phrases for running text ("most points went on pitching").
NOUN = {
    "ML001": "leading questions",
    "ML002": "future-tense traps",
    "ML003": "pitching",
    "ML004": "compliment fishing",
    "ML005": "closed questions",
    "ML006": "talking too much",
    "ML007": "stacked questions",
    "ML008": "missed follow-ups",
}

# One habit per rule, written as the teacher's note at the foot of the paper.
HABIT = {
    "ML001": "Ask neutrally and let them supply the adjectives.",
    "ML002": "Ask about the last time it happened, not what they would do.",
    "ML003": "Save the pitch for the last five minutes, if at all.",
    "ML004": "Compliments are not data. Ask what they did instead.",
    "ML005": "Swap yes/no openers for how, what and tell me about.",
    "ML006": "Ask one short question, then stop talking.",
    "ML007": "One question per turn, then wait.",
    "ML008": "When they show emotion or a workaround, ask why.",
}

_ROLE_NAMES = {"interviewer", "moderator", "researcher", "host", "facilitator", "q", "int"}


def _join(names: list[str]) -> str:
    names = [n for n in names if n]
    if not names:
        return ""
    if len(names) == 1:
        return names[0]
    return ", ".join(names[:-1]) + " and " + names[-1]


def interviewer_name(result: dict[str, Any], capital: bool = True) -> str:
    names = list(result.get("interviewer") or [])
    if not names or (len(names) == 1 and names[0].strip().lower() in _ROLE_NAMES):
        return "The interviewer" if capital else "the interviewer"
    return _join(names)


def participant_name(result: dict[str, Any]) -> str:
    names = list(result.get("participants") or [])
    if not names:
        return "the participant"
    if len(names) > 2:
        return "the participants"
    return _join(names)


def penalised_rules(result: dict[str, Any]) -> list[dict[str, Any]]:
    """Anti-pattern rules that cost points, biggest penalty first (stable on rule order)."""
    rules = [r for r in result["rules"] if r["penalty"] > 0]
    return sorted(rules, key=lambda r: -r["penalty"])


def headline(result: dict[str, Any]) -> str:
    """The finding, phrased as a title: what the interviewer did most."""
    iv = interviewer_name(result)
    talk = result["metrics"]["talk_ratio_pct"]
    target = result["scoring"]["talk_target_pct"]
    top = penalised_rules(result)
    if result["score"] >= 90 or not top:
        if talk <= target:
            return f"{iv} let {participant_name(result)} do the talking"
        return f"{iv} kept the questions about real, past events"
    rule = top[0]
    rid, n = rule["id"], rule["count"]
    times = "once" if n == 1 else ("twice" if n == 2 else f"{n} times")
    if rid == "ML001":
        return f"{iv} asked {n} leading question{'s' if n != 1 else ''}"
    if rid == "ML002":
        return f"{iv} asked about the future, not the past"
    if rid == "ML003":
        return f"{iv} pitched more than they listened" if talk > 50 else f"{iv} pitched the product mid-interview"
    if rid == "ML004":
        return f"{iv} fished for compliments {times}"
    if rid == "ML005":
        return f"{iv} asked {n} yes/no question{'s' if n != 1 else ''} where a story was waiting"
    if rid == "ML006":
        return f"{iv} did {talk:g}% of the talking"
    if rid == "ML007":
        return f"{iv} asked two questions at once, {times}"
    if rid == "ML008":
        return f"{iv} missed {n} chance{'s' if n != 1 else ''} to dig deeper"
    return f"{iv} lost the most points on {rule['name'].lower()}"


def flagged_turns(result: dict[str, Any]) -> set[int]:
    return {f["turn_index"] for f in result["findings"] if f["kind"] == "anti"}


def credited_turns(result: dict[str, Any]) -> set[int]:
    return {f["turn_index"] for f in result["findings"] if f["kind"] == "good"} - flagged_turns(result)


def context(result: dict[str, Any]) -> str:
    """One sentence of context under the headline."""
    m = result["metrics"]
    marks = sum(1 for f in result["findings"] if f["kind"] == "anti")
    top = penalised_rules(result)[:2]
    turns = f"{m['turns']} turn{'s' if m['turns'] != 1 else ''}"
    if result["score"] >= 90 or not top:
        good = m["good_questions"]
        tail = f"{good} question{'s' if good != 1 else ''} credited as good"
        if top:
            tail += f"; the only slip cost {top[0]['penalty']:g} point{'s' if top[0]['penalty'] != 1 else ''}"
        return f"Grade {result['grade']}: {result['grade_label']}. Across {turns}, {tail}."
    parts = [f"{NOUN.get(r['id'], r['name'].lower())} (−{r['penalty']:g})" for r in top]
    return (
        f"Grade {result['grade']}: {result['grade_label']}. {marks} red-pen mark{'s' if marks != 1 else ''} "
        f"across {turns}; most points went on {' and '.join(parts)}."
    )


def teacher_note(result: dict[str, Any]) -> str:
    """The comment written at the foot of the graded paper."""
    top = penalised_rules(result)
    if result["score"] >= 90 or not top:
        good = result["metrics"]["good_questions"]
        return f"Clean paper. {good} good question{'s' if good != 1 else ''}. Keep asking about specific past events."
    return f"Next time: {HABIT.get(top[0]['id'], 'Ask about their life, not your idea.')}"


def margin_label(rule_ids: list[str], limit: int = 2) -> str:
    """Short margin note for a turn: 'Future-tense ×2, pitching +1'."""
    counts: dict[str, int] = {}
    for rid in rule_ids:
        counts[rid] = counts.get(rid, 0) + 1
    parts = []
    for i, (rid, n) in enumerate(counts.items()):
        name = SHORT.get(rid, rid)
        if i:
            name = name.lower()
        parts.append(f"{name} ×{n}" if n > 1 else name)
    extra = len(parts) - limit
    text = ", ".join(parts[:limit])
    return f"{text} +{extra}" if extra > 0 else text


def fmt_time(sec: float | None) -> str:
    if sec is None:
        return ""
    s = int(sec)
    return f"{s // 3600:d}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60:d}:{s % 60:02d}"
