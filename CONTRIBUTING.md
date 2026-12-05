# Contributing to momtest-lint

Thanks for helping make customer interviews more honest! Bug reports, new rules, better suggestions, parsers and locale packs are all welcome.

## Dev setup

```bash
git clone https://github.com/yashkkapilesh/momtest-lint && cd momtest-lint
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
```

Runtime code must stay **standard library only** (Python >= 3.10).

## Run checks

```bash
python -m pytest -q          # or: python -m unittest discover -s tests
ruff check . && ruff format --check .
momtest-lint --demo          # smoke test
```

If you change rules or weights, regenerate the committed example outputs:

```bash
cd examples && momtest-lint bad_pitchy_interview.txt mediocre_interview.vtt great_momtest_interview.srt --out-dir output -q
momtest-lint bad_pitchy_interview.txt --redact --out-dir output/redacted -q
```

The example transcripts live in `src/momtest_lint/data/examples/` (used by `--demo`) and are mirrored in `examples/`. A test checks that the two copies match.

## How to add a rule

Rules are pluggable classes registered with `@register` in `src/momtest_lint/rules/` (built-ins are in `builtin.py`). Pick a scope:

| scope | hook | use for |
|---|---|---|
| `question` | `match_question(question, ctx) -> list[(start, end)] or None` | wording of a single interviewer question |
| `turn` | `check_turn(turn, ctx) -> list[Finding]` | a whole interviewer turn (pitching, stacking) |
| `transcript` | `check(ctx) -> list[Finding]` | turn-taking metrics (talk ratio, missed follow-ups) |

```python
import re
from momtest_lint.rules import Rule, register


@register
class SolutionFirst(Rule):
    id = "ML009"
    name = "Solution-first question"
    description = "Asks about a feature before establishing the problem."
    per_hit = 3  # penalty per hit
    cap = 9  # max penalty for this rule
    exclusive = True  # competes with other question rules; highest priority wins
    priority = 25
    message = "Solution-first: establish the problem before the feature."
    PATTERN = re.compile(r"\bhow would you use (?:a|the) feature\b", re.I)

    def match_question(self, question, ctx):
        return [m.span() for m in self.PATTERN.finditer(question.text)] or None

    def suggest(self, quote, ctx):
        return 'Ask about the problem: "When did this last come up? What did you do?"'
```

Checklist for a new rule:
1. It must be **deterministic** (regex or arithmetic, no network, no randomness).
2. Add positive **and** negative tests in `tests/`.
3. Give it a constructive `suggest()` that offers a better question. Critique the technique, never the person.
4. Document it in the README scoring table and the CHANGELOG.
5. Regenerate `examples/output/` and explain any score changes in the PR.

To credit a good behaviour, subclass `GoodRule` (`kind = "good"`) and set a `pattern`.

## Adding an input format

Add a `parse_<fmt>(text) -> list[Turn]` function in `parser.py`, hook it into `detect_format` / `parse_text`, and add a test with a small fixture.

## Pull requests

Keep PRs focused, include tests, and fill in the PR template. By contributing you agree your work is released under the MIT license.
