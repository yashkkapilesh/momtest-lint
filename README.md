# momtest-lint

momtest-lint grades the interviewer in customer-interview transcripts, for PMs, UX researchers and founders: it flags leading questions, future-tense traps and pitching, and suggests a better question for each one.

![Share card: "Jordan pitched more than they listened", Interviewer Score 3, grade F, with the transcript drawn as a red-pen-marked strip of turns](examples/output/bad_pitchy_interview.svg)

[![HTML report for the same interview: the finding as the title, key figures, and the graded transcript paper](docs/report.png)](examples/output/bad_pitchy_interview.html)

[![CI](https://github.com/yashkkapilesh/momtest-lint/actions/workflows/ci.yml/badge.svg)](https://github.com/yashkkapilesh/momtest-lint/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)
![Dependencies: 0](https://img.shields.io/badge/dependencies-0-brightgreen)

## What's New

- **v0.1.0** (2026-12-05): first release. 8 deterministic anti-pattern rules, 4 credited good behaviours, Interviewer Score 0–100 with weights you can see, HTML/SVG/JSON/Markdown/SARIF/badge output, `--redact`, `--fail-under`, a GitHub Action, an Agent Skill, and optional bring-your-own-key LLM coaching notes.

## Why

Synthesis tools take every transcript at face value. But if half the "insights" are answers to *"Wouldn't you love an app that does this?"*, the synthesis is just your own pitch played back to you. *The Mom Test* and Jobs-to-be-Done interviewing have clear rules for this: talk about their life, not your idea; ask about specifics in the past, not opinions about the future; talk less and listen more. **momtest-lint checks the interviewer against those rules, line by line, and suggests a better question for every turn it flags.**

## Quickstart

```bash
# from PyPI (once published)
pipx install momtest-lint            # or: pip install momtest-lint

# from source (no dependencies to install)
git clone https://github.com/yashkkapilesh/momtest-lint && cd momtest-lint
pip install -e .                     # or run without installing: PYTHONPATH=src python -m momtest_lint --demo
```

**Keyless demo** (runs on the three bundled example transcripts, no network, no key):

```bash
momtest-lint --demo
```

Then try it on your own interview:

```bash
momtest-lint call.vtt                                   # the finding, score and top fixes in the terminal
momtest-lint call.vtt --interviewer "Sam" -f html -o report.html
momtest-lint call.txt --out-dir reports/ --redact       # html + svg card + json + md + sarif + badge
momtest-lint research/*.srt --fail-under 70             # exit 1 if any interview scores below 70
```

## Sample output

Real output from `momtest-lint examples/bad_pitchy_interview.txt --max-fixes 3` (a founder pitching a scheduling app to a restaurant manager):

```text
momtest-lint 0.1.0   examples/bad_pitchy_interview.txt
Interviewer  Jordan (guessed: asks the most questions)
Participant  Maria

Jordan pitched more than they listened
Interviewer Score  3/100  grade F, Pitch, not interview

  Interviewer talk time       59.5%  target 25% or less
  Leading questions               3
  Future-tense traps              5
  Questions asked                15  0 credited as good

Where the marks went                               Count   Points    Cap
  ML001  Leading question                              3      -15     20
  ML002  Future-tense trap                             5      -16     16
  ML003  Pitching                                      4      -18     18
  ML004  Compliment fishing                            4      -12     12
  ML005  Closed question                               3       -6      8
  ML006  Interviewer talk ratio                    59.5%    -14.8     15
  ML007  Stacked question                              2       -6      9
  ML008  Missed follow-up                              3       -9     15
         Good-behaviour bonus                          0       +0      5
         Interviewer Score, 100 - 96.8 + 0                      3

Top fixes, 3 of 25
  #1  line 4      Pitching
      "So before we start, let me tell you a little bit about what we're
      building. It's called ShiftPal."
      Try: Park the pitch until the end. Ask instead: "How are you handling this
      today?"
  #1  line 4      Monologue
      "Thanks so much for doing this, Maria! So before we start, let me tell you
      a little bit about what we're building. It's called ShiftPal. Our…"
      Try: Cut this to one short question and let them talk. Silence is fine.
  #3  line 6      Leading
      "Scheduling is a huge pain for restaurant managers, right?"
      Try: Ask neutrally: "What was the hardest part the last time you did
      that?"
```

The three bundled examples score **3 (F)**, **62 (C)** and **100 (A)**. Every generated report is committed in [`examples/output/`](examples/output/): the [HTML report](examples/output/bad_pitchy_interview.html), the [SVG share card](examples/output/bad_pitchy_interview.svg), [JSON](examples/output/mediocre_interview.json), [Markdown](examples/output/mediocre_interview.md), [SARIF](examples/output/great_momtest_interview.sarif), and a [redacted run](examples/output/redacted/).

Every report reads like a graded paper: the finding is the title, the transcript is drawn as a strip of turns with red-pen circles, underlines and ticks taken from the real findings, and each flagged question comes with a better one to ask. One file, no JavaScript, strict CSP, light and dark themes.

Badge snippet (`--format badge`):

```markdown
[![Interviewer Score](https://img.shields.io/badge/Interviewer%20Score-62%2F100%20%28C%29-yellow)](https://github.com/yashkkapilesh/momtest-lint)
```

## Why not ChatPRD / Dovetail / an LLM prompt?

Dovetail, Condens, Notably and ChatPRD-style tools help you **synthesize** interviews. They take the transcript as given and never ask whether the questions were any good. A plain "grade my interview" prompt gives a different answer every time and quietly changes its standards from one run to the next. momtest-lint does a different job: it **audits how the interview was run**, with transparent regex and turn-taking rules, so the same transcript always gets the same score. That's what you need to track a team's interviewing skill over time or gate a research repo in CI. It runs locally, has zero dependencies, and doesn't send anything anywhere unless you opt in.

## How scoring works

`score = clamp(100 − Σ min(cap, per_hit × count) + min(5, 2 × good_questions), 0, 100)`

| ID | Anti-pattern | What it catches | Weight |
|---|---|---|---|
| ML001 | Leading question | Embeds the answer: "Don't you…", "…, right?", "How frustrating is…", "surely", "obviously" | −5 / hit, cap 20 |
| ML002 | Future-tense trap | Hypotheticals and predictions: "would you…", "will you…", "if we built…", "imagine…", "how likely…", "do you think it would…" | −4 / hit, cap 16 |
| ML003 | Pitching | Interviewer describes the solution: "we're building…", "our app lets you…", "it automatically…", "free trial", "per month" (counted once per turn) | −6 / turn, cap 18 |
| ML004 | Compliment fishing | Approval-seeking: "do you like…", "isn't that great?", "would that be useful?", "pretty cool, right?" | −4 / hit, cap 12 |
| ML005 | Closed question | Yes/no openers (do/did/is/are/have/can…) when an open question would get a story. Polite prompts ("Can you walk me through…") are exempt | −2 / hit, cap 8 |
| ML006 | Interviewer talk ratio | Interviewer share of all words. 0 penalty at ≤ 25%, rising linearly to the cap at 60%. Monologues (≥ 70 words) are highlighted for context | scaled, cap 15 |
| ML007 | Stacked question | Two or more questions in one turn, or "…and how…/…or do you…" chains | −3 / turn, cap 9 |
| ML008 | Missed follow-up | Participant gives a strong signal (emotion, workaround, money/time cost, or a specific past story) and the next interviewer turn has no why / tell me more / walk me through / last time, and doesn't reuse their words | −3 / hit, cap 15 |

| ID | Good behaviour (credited) | Examples | Bonus |
|---|---|---|---|
| GB001 | Past-specific question | "When was the last time…", "What happened…" | +2 |
| GB002 | Walk-through prompt | "Walk me through…", "Show me how…" | +2 |
| GB003 | Dig-deeper follow-up | "Why…?", "Tell me more", "What do you mean?" | +2 |
| GB004 | Workaround / cost probe | "What have you tried?", "What does that cost?", "Who else…" | +2 |

Each question gets at most one classification. Priority order is compliment > leading > future-tense > closed. A closed question that is also a good probe ("Have you looked for other tools?") gets the credit instead of the penalty. The total bonus is capped at +5. Grades: **A** ≥ 90 · **B** ≥ 75 · **C** ≥ 60 · **D** ≥ 40 · **F** < 40. Run `momtest-lint --list-rules` to print the live table.

**Interviewer detection:** `--interviewer NAME` (repeatable or comma-separated, case-insensitive), else a speaker labelled Interviewer / Moderator / Researcher / Host / Facilitator, else the speaker who asks the most questions. The CLI tells you when it guessed.

**Input formats:** `.txt` (`Name: text`, optional `[00:01:02]` timestamps, Otter-style `Name  0:03` headers), `.vtt` (`<v Name>` voice tags or `Name:` prefixes) and `.srt` (`Name:` or `[Name]` prefixes). Inputs are capped at 5 MB (`--max-bytes`).

## Output formats

| Flag | Output |
|---|---|
| `-f text` (default) | The finding, the score, the marks per rule and the top fixes, in 80 columns (colour only on a TTY; respects `NO_COLOR`) |
| `-f html` | Self-contained report: the graded transcript, where the marks went, fixes grouped by rule, and the marked transcript |
| `-f svg` | 1200×630 share card (bundled font embedded, no external assets) |
| `-f json` | Full machine-readable result (score, breakdown, findings, turns) |
| `-f md` | Markdown summary (PR comments, step summaries, research repos) |
| `-f sarif` | SARIF 2.1.0 for GitHub code scanning |
| `-f badge` | shields.io badge snippet |
| `--out-dir DIR` | All of the above, one set per transcript |

Exit codes: `0` ok · `1` a transcript scored below `--fail-under` · `2` usage or input error.

## Install as an agent skill

The skill tells the agent to run the deterministic CLI first and only then write coaching commentary. It includes fallback instructions for when the CLI isn't installed.

- **Claude Code:** `cp -r skill/momtest-lint ~/.claude/skills/` and then ask *"audit this interview transcript"*.
- **Codex / Cursor / Gemini CLI:** point the agent at [`skill/momtest-lint/SKILL.md`](skill/momtest-lint/SKILL.md) (for example, reference it from `AGENTS.md`, `.cursor/rules`, or `GEMINI.md`).

## GitHub Action

Gate a research repo on a minimum Interviewer Score (see [`examples/github-workflow.yml`](examples/github-workflow.yml)):

```yaml
- uses: yashkkapilesh/momtest-lint@v0.1.0   # pin to a full commit SHA in production
  with:
    path: "research/**/*.vtt research/**/*.txt"
    min-score: "60"        # optional; omit to report without failing
    redact: "true"
```

The action writes the Markdown reports to the job summary and exposes `lowest-score` as an output.

## Privacy

- **Default: nothing leaves your machine.** No telemetry, no network calls, no login.
- `--redact` replaces speaker labels with *Interviewer / Participant N* and scrubs emails, phone numbers and speaker names (plus anything in `--redact-names "Acme,Jo"`) from every output **before** analysis.
- **Optional LLM (`--llm`, opt-in):** sends only (a) up to 12 *borderline* interviewer questions (those flagged only as closed, or not flagged at all), each with the participant turn before it (last 400 characters), and (b) the score summary. Use `--llm-dry-run` to print the exact payload without sending it. Combine with `--redact` to scrub first.
- API keys are read only from environment variables. They are never written to disk or logs, remote endpoints must use HTTPS, and every request has a 60-second timeout.

## Configuration

Optional LLM coaching (never changes the score; its notes appear in a separate section):

| Provider | Environment |
|---|---|
| Anthropic (default) | `ANTHROPIC_API_KEY`, optional `ANTHROPIC_MODEL` (default `claude-sonnet-5-5`) |
| OpenAI-compatible | `OPENAI_API_KEY`, optional `OPENAI_BASE_URL`, `OPENAI_MODEL` |
| Ollama (local) | `OLLAMA_HOST` (e.g. `http://localhost:11434`), optional `OLLAMA_MODEL` |

```bash
ANTHROPIC_API_KEY=... momtest-lint call.vtt --llm -f html -o report.html
```

Weights and thresholds can be tuned with `--config momtest-lint.json` (see [`examples/momtest-lint.json`](examples/momtest-lint.json)). Supported keys: `talk_target`, `talk_max`, `monologue_words`, `signal_min_words`, `good_cap`, `weights` (`{"ML005": {"per_hit": 1, "cap": 5}}`) and `disable` (`["ML005"]`). Overrides show up in every report, so the scoring stays transparent.

## Roadmap

- Time-based talk ratio from VTT/SRT timestamps (alongside word share)
- Multi-interview trend report ("your leading questions dropped 40% this quarter")
- Usability-test and sales-call profiles with adapted rubrics
- Locale packs (rules in other languages)
- PNG share card export when a converter is available

## Contributing

Rules are small, pluggable classes. Adding one is about 20 lines plus a test. To record a terminal demo GIF, run `vhs docs/demo.tape` ([vhs](https://github.com/charmbracelet/vhs)). See [CONTRIBUTING.md](CONTRIBUTING.md) and open a [new rule proposal](.github/ISSUE_TEMPLATE/new_rule.yml). Please read the [Code of Conduct](CODE_OF_CONDUCT.md). Security issues: see [SECURITY.md](SECURITY.md).

## Part of the PM tools family

Local-first, deterministic tools for product people:

- [momtest-lint](https://github.com/yashkkapilesh/momtest-lint): **this repo**
- [contradiction-miner](https://github.com/yashkkapilesh/contradiction-miner): research synthesis that surfaces disagreement (tensions backed by verified quotes) instead of averaging it away
- [pulse](https://github.com/yashkkapilesh/pulse): what the internet said about your product in the last 30 days, as a weekly digest
- [churn-autopsy](https://github.com/yashkkapilesh/churn-autopsy): a cause-of-death certificate and coroner's report for every customer you lost
- [interview-copilot](https://github.com/yashkkapilesh/interview-copilot): a quiet Chrome side-panel co-pilot for live interviews, with a coverage heatmap
- [prdroast](https://github.com/yashkkapilesh/prdroast): roast my PRD: a deterministic 12-dimension critic with a shareable score card
- [reqlint](https://github.com/yashkkapilesh/reqlint): ESLint for requirements: 25 EARS/INCOSE rules, SARIF, GitHub Action and VS Code extension
- [spec-bridge](https://github.com/yashkkapilesh/spec-bridge): compiles a PRD into GitHub Spec Kit / OpenSpec specs with EARS criteria and a gap report
- [receipts](https://github.com/yashkkapilesh/receipts): an evidence-graded PRD: every claim tagged Evidence / Assumption / Opinion and linked to its source
- [edge-oracle](https://github.com/yashkkapilesh/edge-oracle): the unhappy-path generator: turns a user story into a ranked edge-case matrix and Gherkin
- [rice-calibrate](https://github.com/yashkkapilesh/rice-calibrate): a forecasting score for PMs
- [hippo-detector](https://github.com/yashkkapilesh/hippo-detector): roadmap provenance for PMs and product ops: tags every roadmap item by where it came from (customer evidence, product data, exec request, competitor parity, tech debt, unknown) with a confidence and the reason, then prints your Roadmap DNA: '38% HiPPO'
- [roadmap-timemachine](https://github.com/yashkkapilesh/roadmap-timemachine): churn analytics for roadmaps
- [statusd](https://github.com/yashkkapilesh/statusd): cross-tool status diffs for PMs and TPMs
- [trace-graph](https://github.com/yashkkapilesh/trace-graph): why does this feature exist?
- [premortem](https://github.com/yashkkapilesh/premortem): A red-team panel for product bets
- [spec-drift](https://github.com/yashkkapilesh/spec-drift): did we build what we specified?
- [decision-ledger](https://github.com/yashkkapilesh/decision-ledger): product decisions vanish into Slack
- [meeting-receipt](https://github.com/yashkkapilesh/meeting-receipt): the cost and outcome of every meeting
- [launch-gate](https://github.com/yashkkapilesh/launch-gate): launch readiness in CI
- [alignment-radar](https://github.com/yashkkapilesh/alignment-radar): do we actually agree?
- [exec-lens](https://github.com/yashkkapilesh/exec-lens): read any PRD or spec through three lenses: a 3-line exec brief, a sales FAQ and a legal/risk view, each line linked to its source paragraph
- [ab-sanity](https://github.com/yashkkapilesh/ab-sanity): would your A/B test survive a stats reviewer?
- [metric-tree](https://github.com/yashkkapilesh/metric-tree): north-star decomposition for PMs
- [post-launch-review](https://github.com/yashkkapilesh/post-launch-review): the post-launch review nobody runs, in one command
- [track-audit](https://github.com/yashkkapilesh/track-audit): tracking plan vs code
- [uat-runner](https://github.com/yashkkapilesh/uat-runner): from acceptance criteria to a recorded UAT run
- [screen2process](https://github.com/yashkkapilesh/screen2process): as-is processes from screen recordings and click logs
- [rules-archaeologist](https://github.com/yashkkapilesh/rules-archaeologist): business rules dug out of legacy code
- [change-impact](https://github.com/yashkkapilesh/change-impact): diff two versions of a BRD or PRD and see which Jira/Linear stories, tests and API endpoints the change reaches
- [pm-wrapped](https://github.com/yashkkapilesh/pm-wrapped): your year in product as eight bold story cards
- [pm-bench](https://github.com/yashkkapilesh/pm-bench): an open benchmark of LLMs on real PM work: 100 tasks across PRD critique, prioritisation, synthesis faithfulness, metric reasoning and requirement quality
- [product-sense-daily](https://github.com/yashkkapilesh/product-sense-daily): A daily product-sense puzzle for PMs
- [pm-interview-gym](https://github.com/yashkkapilesh/pm-interview-gym): mock PM interviews scored like a boxing judge
- [product-md](https://github.com/yashkkapilesh/product-md): product.md: an open standard for a /product/ folder (product, personas, metrics, strategy, decisions) that every agent and PM tool can read

If momtest-lint saved you from building on a leading question, a star helps other researchers find it. Thank you!

## License

[MIT](LICENSE) © 2026 yashkkapilesh. momtest-lint grades interviewing technique, never people.

Reports and share cards embed two bundled fonts, both under the SIL Open Font License 1.1: [Schibsted Grotesk](src/momtest_lint/assets/fonts/OFL-SchibstedGrotesk.txt) and [JetBrains Mono](src/momtest_lint/assets/fonts/OFL-JetBrainsMono.txt).
