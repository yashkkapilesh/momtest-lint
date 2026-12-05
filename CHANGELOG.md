# Changelog

## Unreleased

- Add a script-free report section index, keyboard skip link, mobile navigation, print styles, and explicit table header scope.

All notable changes to this project will be documented in this file.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed
- Redesigned every visual surface around a graded interview paper: the HTML report (finding as the title, red-pen-marked transcript strip, scoring table, fixes grouped by rule, dark mode), the 1200×630 share card, and the terminal output (finding first, aligned columns, colour only on a TTY, `NO_COLOR` respected). Scores and findings are unchanged.
- Bundled Schibsted Grotesk and JetBrains Mono (SIL OFL 1.1), embedded as data URIs.

## [0.1.0] - 2026-12-05

### Added
- Parsers for speaker-labelled `.txt` (including timestamps and Otter-style headers), WebVTT (`<v Name>`) and SRT.
- Interviewer detection: `--interviewer`, role labels, or the speaker who asks the most questions.
- Eight deterministic anti-pattern rules (ML001–ML008): leading questions, future-tense traps, pitching, compliment fishing, closed questions, interviewer talk ratio, stacked questions, missed follow-ups.
- Four credited good behaviours (GB001–GB004): past-specific, walk-through, dig-deeper and workaround/cost probes.
- Interviewer Score 0–100 with transparent per-rule weights and caps, configurable via `--config`.
- Output as text, JSON, Markdown, self-contained HTML (highlighted transcript with suggested rewrites), SVG share card, SARIF 2.1.0 and a shields.io badge snippet. `--out-dir` writes all of them.
- `--redact` / `--redact-names` for names, emails and phone numbers. `--fail-under` for CI gating.
- Optional bring-your-own-key LLM coaching notes (Anthropic, OpenAI-compatible, Ollama), with `--llm-dry-run`. These notes never change the score.
- Composite GitHub Action, Agent Skill, three example transcripts with committed outputs.

[Unreleased]: https://github.com/yashkkapilesh/momtest-lint/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/yashkkapilesh/momtest-lint/releases/tag/v0.1.0
