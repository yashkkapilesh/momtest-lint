"""Deterministic analysis engine: roles -> questions -> rules -> score.

The same transcript + config always produces the same result. Nothing here touches
the network; the optional LLM layer (``llm.py``) only appends notes afterwards.
"""

from __future__ import annotations

import re
from typing import Any

from . import __version__
from .models import INTERVIEWER, PARTICIPANT, Finding, Question, Transcript
from .rules import Context, Rule, all_rules
from .text import extract_questions, is_question, sentences

DEFAULT_CONFIG: dict[str, Any] = {
    "talk_target": 0.25,
    "talk_max": 0.60,
    "monologue_words": 70,
    "signal_min_words": 6,
    "good_cap": 5,
    "weights": {},
    "disable": [],
}

GRADES = [
    (90, "A", "Mom Test pro"),
    (75, "B", "Solid listener"),
    (60, "C", "Some bias creeping in"),
    (40, "D", "Mostly validating, not learning"),
    (0, "F", "Pitch, not interview"),
]

ROLE_LABEL = re.compile(r"^(?:interviewer|moderator|researcher|ux researcher|user researcher|host|facilitator|q|int)\b", re.I)


class InterviewerError(ValueError):
    """Raised when the interviewer cannot be identified."""


def merge_config(user: dict[str, Any] | None) -> dict[str, Any]:
    cfg = {**DEFAULT_CONFIG, "weights": {}, "disable": []}
    if user:
        for k, v in user.items():
            if k in cfg:
                cfg[k] = v
    return cfg


def grade_for(score: int) -> tuple[str, str]:
    for floor, letter, label in GRADES:
        if score >= floor:
            return letter, label
    return "F", GRADES[-1][2]


def identify_interviewer(transcript: Transcript, names: list[str] | None = None) -> tuple[list[str], str]:
    speakers = transcript.speakers
    if names:
        wanted = [n.strip().lower() for n in names if n.strip()]
        exact = [s for s in speakers if s.lower() in wanted]
        chosen = exact or [s for s in speakers if any(w in s.lower() for w in wanted)]
        if not chosen:
            raise InterviewerError(
                f"--interviewer {', '.join(names)!r} matched no speaker. Speakers found: {', '.join(speakers)}"
            )
        return chosen, "flag"
    labelled = [s for s in speakers if ROLE_LABEL.match(s)]
    if labelled:
        return labelled, "label"
    counts = {s: 0 for s in speakers}
    for t in transcript.turns:
        counts[t.speaker] += sum(1 for _, _, s in sentences(t.text) if is_question(s))
    best = max(speakers, key=lambda s: (counts[s], -speakers.index(s)))
    return [best], "most-questions"


def _apply_weights(rules: list[Rule], cfg: dict[str, Any]) -> list[Rule]:
    disabled = {d.upper() for d in cfg.get("disable", [])}
    out = []
    for r in rules:
        if r.id in disabled:
            continue
        w = cfg.get("weights", {}).get(r.id, {})
        if "per_hit" in w:
            r.per_hit = float(w["per_hit"])  # type: ignore[misc]
        if "cap" in w:
            r.cap = float(w["cap"])  # type: ignore[misc]
        out.append(r)
    return out


def _question_findings(q: Question, qrules: list[Rule], good_rules: list[Rule], ctx: Context) -> list[Finding]:
    found: list[Finding] = []
    exclusive: list[tuple[Rule, list[tuple[int, int]]]] = []
    for r in qrules:
        spans = r.match_question(q, ctx)
        if not spans:
            continue
        if r.exclusive:
            exclusive.append((r, spans))
        else:
            found.append(_finding(r, q, spans, ctx))
    good: tuple[Rule, list[tuple[int, int]]] | None = None
    for r in sorted(good_rules, key=lambda r: -r.priority):
        spans = r.match_question(q, ctx)
        if spans:
            good = (r, spans)
            break
    if exclusive:
        top = max(exclusive, key=lambda x: x[0].priority)
        if getattr(top[0], "yields_to_good", False) and good:
            exclusive = []
        else:
            found.append(_finding(top[0], q, top[1], ctx))
            return found
    if good and not found:
        found.append(_finding(good[0], q, good[1], ctx))
    return found


def _finding(rule: Rule, q: Question, spans: list[tuple[int, int]], ctx: Context) -> Finding:
    return Finding(
        rule_id=rule.id,
        rule_name=rule.name,
        turn_index=q.turn_index,
        message=rule.message,
        suggestion=rule.suggest(q.text, ctx) if rule.kind == "anti" else "",
        quote=q.text,
        spans=[(q.start + a, q.start + b) for a, b in spans],
        kind=rule.kind,
    )


def analyze(
    transcript: Transcript,
    interviewer: list[str] | None = None,
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    cfg = merge_config(config)
    iv_speakers, method = identify_interviewer(transcript, interviewer)
    for t in transcript.turns:
        t.role = INTERVIEWER if t.speaker in iv_speakers else PARTICIPANT

    questions = {t.index: extract_questions(t) for t in transcript.turns if t.is_interviewer}
    ctx = Context(transcript=transcript, questions=questions, config=cfg)
    rules = _apply_weights(all_rules(), cfg)
    anti = [r for r in rules if r.kind == "anti"]
    good = [r for r in rules if r.kind == "good"]
    qrules = [r for r in anti if r.scope == "question"]
    good_q = [r for r in good if r.scope == "question"]

    findings: list[Finding] = []
    for qs in questions.values():
        for q in qs:
            findings.extend(_question_findings(q, qrules, good_q, ctx))
    for r in rules:
        if r.scope == "turn":
            for t in transcript.turns:
                findings.extend(r.check_turn(t, ctx))
        elif r.scope == "transcript":
            findings.extend(r.check(ctx))
    findings.sort(key=lambda f: (f.turn_index, f.kind != "anti", f.rule_id))

    breakdown = []
    total_penalty = 0.0
    for r in anti:
        fs = [f for f in findings if f.rule_id == r.id]
        pen = round(r.penalty(fs, ctx), 1)
        total_penalty += pen
        breakdown.append(
            {
                "id": r.id,
                "name": r.name,
                "description": r.description,
                "count": len(fs),
                "per_hit": r.per_hit,
                "cap": r.cap,
                "penalty": pen,
                "display": str(len(fs)),
            }
        )
    good_breakdown = []
    bonus_raw = 0.0
    for r in good:
        n = sum(1 for f in findings if f.rule_id == r.id)
        bonus_raw += n * r.per_hit
        good_breakdown.append({"id": r.id, "name": r.name, "description": r.description, "count": n, "per_hit": r.per_hit})
    bonus = round(min(float(cfg["good_cap"]), bonus_raw), 1)
    score = round(max(0.0, min(100.0, 100.0 - total_penalty + bonus)))
    letter, label = grade_for(score)

    iw = sum(t.words for t in transcript.turns if t.is_interviewer)
    pw = sum(t.words for t in transcript.turns if not t.is_interviewer)
    n_questions = sum(len(v) for v in questions.values())
    closed = sum(1 for f in findings if f.rule_id == "ML005")
    p_turns = [t for t in transcript.turns if not t.is_interviewer]
    starts = [t.start for t in transcript.turns if t.start is not None]
    by_id = {b["id"]: b["count"] for b in breakdown}
    for b in breakdown:
        if b["id"] == "ML006":
            b["display"] = f"{round(100 * iw / max(1, iw + pw), 1)}%"
    metrics = {
        "turns": len(transcript.turns),
        "interviewer_turns": sum(1 for t in transcript.turns if t.is_interviewer),
        "participant_turns": len(p_turns),
        "interviewer_words": iw,
        "participant_words": pw,
        "talk_ratio_pct": round(100 * iw / max(1, iw + pw), 1),
        "questions": n_questions,
        "open_questions": max(0, n_questions - closed),
        "good_questions": sum(g["count"] for g in good_breakdown),
        "avg_participant_words_per_turn": round(pw / max(1, len(p_turns)), 1),
        "longest_interviewer_turn_words": max((t.words for t in transcript.turns if t.is_interviewer), default=0),
        "duration_seconds": round(max(starts) - min(starts), 1) if len(starts) > 1 else None,
    }
    return {
        "tool": "momtest-lint",
        "version": __version__,
        "source": transcript.source,
        "format": transcript.fmt,
        "interviewer": iv_speakers,
        "interviewer_detection": method,
        "participants": [s for s in transcript.speakers if s not in iv_speakers],
        "score": score,
        "grade": letter,
        "grade_label": label,
        "scoring": {
            "base": 100,
            "total_penalty": round(total_penalty, 1),
            "bonus": bonus,
            "bonus_cap": cfg["good_cap"],
            "talk_target_pct": round(100 * float(cfg["talk_target"])),
            "formula": "score = clamp(100 - sum(min(cap, per_hit * count)) + min(bonus_cap, 2 * good_questions), 0, 100); "
            "talk-ratio penalty = cap * (ratio - target) / (max - target)",
        },
        "hook": {
            "leading_questions": by_id.get("ML001", 0),
            "talk_ratio_pct": metrics["talk_ratio_pct"],
            "future_tense_traps": by_id.get("ML002", 0),
        },
        "metrics": metrics,
        "rules": breakdown,
        "good_behaviours": good_breakdown,
        "findings": [f.to_dict() for f in findings],
        "turns": [
            {"index": t.index, "speaker": t.speaker, "role": t.role, "text": t.text, "line": t.line, "start": t.start}
            for t in transcript.turns
        ],
    }
