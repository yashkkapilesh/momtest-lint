# Security Policy

## Supported versions

| Version | Supported |
|---|---|
| 0.1.x | Yes |
| < 0.1 | No |

## Reporting a vulnerability

Please **do not open a public issue**. Report privately through GitHub: **Security > Report a vulnerability** on this repository (private vulnerability reporting).

- Acknowledgement within **3 business days**
- Initial assessment within **7 days**
- Fix or mitigation for confirmed high-severity issues targeted within **30 days**, with credit in the release notes if you'd like it

## Scope

In scope: the `momtest-lint` CLI and library, the generated HTML/SVG/JSON/Markdown/SARIF reports, the composite GitHub Action (`action.yml`), and the Agent Skill instructions.

Examples: script injection or XSS in generated reports, transcript content escaping the HTML/SVG context, parser crashes or resource exhaustion on crafted input, API key leakage, unintended network calls, command injection in the Action.

Out of scope: vulnerabilities in third-party LLM providers, and issues that require an attacker who already controls your machine or environment variables.

## Threat model (local-first)

- Transcripts are **untrusted input**. They are parsed as plain text with no `eval`/`exec`, no shell, no pickle or YAML. Input size is capped (5 MB by default).
- All transcript-derived text is HTML-escaped in reports. HTML reports carry a strict CSP (`default-src 'none'; style-src 'unsafe-inline'; img-src data:`) and contain no JavaScript.
- No network access by default. The optional LLM layer runs only with `--llm`, reads keys only from environment variables, requires HTTPS for remote endpoints, uses timeouts, and never writes keys to disk or logs.
- The GitHub Action passes inputs through environment variables (never interpolated into shell code) and needs only `contents: read`.
