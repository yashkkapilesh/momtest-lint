---
name: momtest-lint
description: Audits the interviewer (not the interviewee) in a customer, user-research or discovery interview transcript and produces a deterministic Interviewer Score (0-100) against The Mom Test and Jobs-to-be-Done rules - leading questions, future-tense/hypothetical traps, pitching, compliment fishing, closed questions, talk ratio, stacked questions and missed follow-ups. Use when someone shares a .vtt/.srt/.txt transcript and asks "how did my interview go?", "grade my interview", "audit this interview", "was I leading?", "Mom Test check", "interviewer feedback", or before trusting a synthesis built on an interview.
---

# momtest-lint: grade the interviewer, not the interview

The score comes from the deterministic CLI. Your job is to run it, then add coaching on top. **Never invent or adjust the score yourself.**

## 1. Run the CLI (deterministic)

```bash
momtest-lint TRANSCRIPT -f json -q            # add --interviewer "NAME" if you know who interviewed
momtest-lint TRANSCRIPT --out-dir momtest-report --redact -q   # HTML report + SVG share card + MD + JSON
```

- If the CLI prints `interviewer guessed as ...` on stderr, confirm the speaker with the user, or re-run with `--interviewer`.
- If the transcript contains customer PII, add `--redact` (and `--redact-names "Acme,Jo"` for other names).
- If the transcript was pasted into chat, save it to a temporary `.txt` file with `Name: text` lines first.
- Not installed? Try `pipx run momtest-lint`, `pip install momtest-lint`, or from a clone: `PYTHONPATH=src python -m momtest_lint`.

## 2. Report

Lead with the CLI's numbers, copied exactly:

```
## Interviewer Score: <score>/100 (<grade>), talk time <talk_ratio_pct>% · <leading> leading · <future> future-tense traps
```

Then write:
1. **Worst 3 questions, rewritten.** Quote each flagged question exactly (from `findings[].quote`), name the rule and give a better past-specific question. You can improve on the CLI's `suggestion`.
2. **Missed follow-ups.** For each `ML008` finding, quote the participant's signal and write the follow-up you would have asked.
3. **Evidence to trust vs. discount.** Participant statements about specific past events are facts. Compliments, opinions and future promises ("I'd pay for that") are not evidence. Point out which parts of any synthesis rest on weak answers.
4. **Keep doing.** One or two credited good questions (`kind: "good"`).
5. **One habit for the next interview.**

Point the user to the HTML report and `*.svg` share card if you generated them.

## 3. Fallback if the CLI cannot run

Apply the same rules by hand and say clearly that the score is a **manual estimate, not the deterministic momtest-lint score**:
- Classify each interviewer question as leading, future-tense, compliment, closed or good. For each pitching turn, stacked turn and missed follow-up, count it once.
- Start at 100. Subtract 5 per leading question (max 20), 4 per future-tense question (max 16), 6 per pitching turn (max 18), 4 per compliment question (max 12), 2 per closed question (max 8), 3 per stacked turn (max 9) and 3 per missed follow-up (max 15). For talk ratio, subtract 0 at ≤25% interviewer words, rising linearly to 15 at 60%. Add 2 per good question (max +5).

## Rules

- Quote the transcript exactly. Never paraphrase a question you are grading.
- Grade the technique, never the person. Keep a coaching tone.
- If the session was a usability test, demo or sales call, say so: closed questions and some solution talk are expected there.
- Optional LLM notes (`--llm`) are advisory and never change the score. Run `--llm-dry-run` first so the user sees what would be sent.
