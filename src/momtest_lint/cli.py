"""Command-line interface for momtest-lint."""

from __future__ import annotations

import argparse
import json
import os
import sys
from importlib import resources
from pathlib import Path
from typing import Any

from . import __version__
from .engine import DEFAULT_CONFIG, InterviewerError, analyze, identify_interviewer
from .parser import MAX_BYTES, TranscriptError, parse_file, parse_text
from .redact import redact_transcript
from .render.badge import render_badge
from .render.html import render_html
from .render.jsonout import render_json
from .render.markdown import render_markdown
from .render.sarif import render_sarif
from .render.svg import render_svg
from .render.text import render_text
from .rules import all_rules

RENDERERS = {
    "text": render_text,
    "json": render_json,
    "md": render_markdown,
    "html": render_html,
    "svg": render_svg,
    "sarif": render_sarif,
    "badge": render_badge,
}
EXTENSIONS = {"html": ".html", "svg": ".svg", "json": ".json", "md": ".md", "sarif": ".sarif", "badge": ".badge.md"}
DEMO_FILES = ["bad_pitchy_interview.txt", "mediocre_interview.vtt", "great_momtest_interview.srt"]


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="momtest-lint",
        description="Grades the interviewer, not the interview. Scores customer-interview transcripts "
        "(.txt/.vtt/.srt) against Mom Test / JTBD interviewing rules. Deterministic, local, no API key needed.",
        epilog="Examples:\n  momtest-lint --demo\n  momtest-lint call.vtt --interviewer Sam --format html -o report.html\n"
        "  momtest-lint interviews/*.txt --fail-under 70\n  momtest-lint call.txt --out-dir reports/ --redact",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("files", nargs="*", help="transcript files (.txt, .vtt, .srt) or '-' for stdin")
    p.add_argument(
        "-i",
        "--interviewer",
        action="append",
        metavar="NAME",
        help="interviewer speaker label (repeatable or comma-separated). Default: a speaker labelled "
        "Interviewer/Moderator/Researcher/Host, else the speaker who asks the most questions",
    )
    p.add_argument("-f", "--format", choices=sorted(RENDERERS), default="text", help="output format (default: text)")
    p.add_argument(
        "-o", "--output", metavar="PATH", help="write output to PATH instead of stdout (several inputs: JSON/SARIF become arrays)"
    )
    p.add_argument("--out-dir", metavar="DIR", help="write every artifact (html, svg, json, md, sarif, badge) to DIR")
    p.add_argument("--fail-under", type=float, metavar="N", help="exit 1 if any transcript scores below N")
    p.add_argument(
        "--redact", action="store_true", help="replace speaker names with roles and scrub emails, phone numbers and speaker names"
    )
    p.add_argument("--redact-names", metavar="A,B", help="extra comma-separated names/terms to scrub (implies --redact)")
    p.add_argument("--config", metavar="FILE", help="JSON config overriding weights/thresholds (see README)")
    p.add_argument("--input-format", choices=["auto", "txt", "vtt", "srt"], default="auto", help="force input format")
    p.add_argument("--max-bytes", type=int, default=MAX_BYTES, help=f"input size cap in bytes (default {MAX_BYTES})")
    p.add_argument("--max-fixes", type=int, default=8, help="number of fixes shown in text output (default 8)")
    p.add_argument("--demo", action="store_true", help="run on the three bundled example transcripts (no key needed)")
    p.add_argument("--list-rules", action="store_true", help="print the rules and their weights, then exit")
    g = p.add_argument_group("optional LLM coaching (opt-in, bring your own key; never changes the score)")
    g.add_argument("--llm", action="store_true", help="send borderline questions to an LLM for labels + coaching notes")
    g.add_argument("--llm-provider", choices=["auto", "anthropic", "openai", "ollama"], default="auto")
    g.add_argument("--llm-model", metavar="MODEL", help="override the provider's default model")
    g.add_argument("--llm-dry-run", action="store_true", help="print exactly what would be sent to the LLM, send nothing")
    p.add_argument("-q", "--quiet", action="store_true", help="suppress informational messages on stderr")
    p.add_argument("-V", "--version", action="version", version=f"momtest-lint {__version__}")
    return p


def _info(args: argparse.Namespace, msg: str) -> None:
    if not args.quiet:
        print(msg, file=sys.stderr)


def _names(values: list[str] | None) -> list[str] | None:
    if not values:
        return None
    return [n.strip() for v in values for n in v.split(",") if n.strip()]


def _load_config(path: str | None) -> dict[str, Any] | None:
    if not path:
        return None
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise TranscriptError(f"cannot read config {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise TranscriptError("config must be a JSON object")
    return data


def list_rules() -> str:
    lines = ["ID     Rule                     Weight                       Description"]
    for r in all_rules():
        if r.kind == "good":
            w = f"+{r.per_hit:g}/question (bonus cap {DEFAULT_CONFIG['good_cap']})"
        elif r.id == "ML006":
            w = f"scaled 25%->60%, cap {r.cap:g}"
        else:
            w = f"-{r.per_hit:g}/hit, cap {r.cap:g}"
        lines.append(f"{r.id:<6} {r.name:<24} {w:<28} {r.description}")
    return "\n".join(lines) + "\n"


def _demo_paths() -> list[tuple[str, str]]:
    base = resources.files("momtest_lint") / "data" / "examples"
    return [(name, (base / name).read_text(encoding="utf-8")) for name in DEMO_FILES]


def run_one(
    name: str, text: str | None, path: str | None, args: argparse.Namespace, cfg: dict[str, Any] | None
) -> dict[str, Any]:
    fmt = None if args.input_format == "auto" else args.input_format
    if text is not None:
        transcript = parse_text(text, filename=name, fmt=fmt)
    else:
        transcript = parse_file(path or name, fmt=fmt, max_bytes=args.max_bytes)
        transcript.source = name
    names = _names(args.interviewer)
    iv, method = identify_interviewer(transcript, names)
    if args.redact or args.redact_names:
        redact_transcript(transcript, iv, _names([args.redact_names]) if args.redact_names else None)
        iv = sorted({t.speaker for t in transcript.turns if t.speaker.startswith("Interviewer")})
    result = analyze(transcript, interviewer=iv, config=cfg)
    result["interviewer_detection"] = method
    if method == "most-questions":
        _info(
            args,
            f"[momtest-lint] {name}: interviewer guessed as {', '.join(result['interviewer'])!r} "
            "(asked the most questions). Use --interviewer NAME to override.",
        )
    if args.llm or args.llm_dry_run:
        _llm(result, args)
    return result


def _llm(result: dict[str, Any], args: argparse.Namespace) -> None:
    from . import llm

    items = llm.borderline_items(result)
    prompt = llm.build_prompt(result, items)
    if args.llm_dry_run:
        print("----- LLM payload (dry run, nothing sent) -----", file=sys.stderr)
        print(prompt, file=sys.stderr)
        print("-----------------------------------------------", file=sys.stderr)
        return
    provider = llm.detect_provider(args.llm_provider)
    if not provider:
        _info(args, "[momtest-lint] --llm: no ANTHROPIC_API_KEY / OPENAI_API_KEY / OLLAMA_HOST set; skipping LLM notes.")
        return
    _info(
        args,
        f"[momtest-lint] sending {len(items)} borderline interviewer questions (+ preceding participant "
        f"turn each) and the score summary to {provider}. The score is not affected.",
    )
    try:
        result["llm"] = llm.coach(result, provider, args.llm_model)
    except llm.LLMError as exc:
        _info(args, f"[momtest-lint] LLM notes skipped: {exc}")


def _use_color() -> bool:
    """Colour only for an interactive terminal, and never when NO_COLOR is set (https://no-color.org)."""
    return sys.stdout.isatty() and not os.environ.get("NO_COLOR") and os.environ.get("TERM") != "dumb"


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.list_rules:
        sys.stdout.write(list_rules())
        return 0
    if not args.files and not args.demo:
        parser.print_usage(sys.stderr)
        print("momtest-lint: error: give a transcript file, or try: momtest-lint --demo", file=sys.stderr)
        return 2

    inputs: list[tuple[str, str | None, str | None]] = []
    if args.demo:
        inputs += [(n, t, None) for n, t in _demo_paths()]
        if args.max_fixes == 8:
            args.max_fixes = 3
    for f in args.files:
        if f == "-":
            data = sys.stdin.buffer.read(args.max_bytes + 1)
            if len(data) > args.max_bytes:
                print("momtest-lint: error: stdin exceeds --max-bytes", file=sys.stderr)
                return 2
            inputs.append(("<stdin>", data.decode("utf-8-sig", errors="replace").replace("\r\n", "\n"), None))
        else:
            inputs.append((f, None, f))

    try:
        cfg = _load_config(args.config)
        results = [run_one(name, text, path, args, cfg) for name, text, path in inputs]
    except (TranscriptError, InterviewerError) as exc:
        print(f"momtest-lint: error: {exc}", file=sys.stderr)
        return 2

    if args.out_dir:
        out = Path(args.out_dir)
        for r in results:
            stem = Path(r["source"]).name.split(".")[0] if r["source"] != "<stdin>" else "stdin"
            for fmt, ext in EXTENSIONS.items():
                _write(out / f"{stem}{ext}", RENDERERS[fmt](r))
            _info(args, f"[momtest-lint] wrote {out / stem}.{{html,svg,json,md,sarif,badge.md}}")

    if not args.out_dir or args.output or args.format != "text":
        if args.format == "text":
            color = not args.output and _use_color()
            body = "\n".join(render_text(r, args.max_fixes, color=color) for r in results)
        elif args.format in ("json", "sarif") and len(results) > 1:
            body = json.dumps([json.loads(RENDERERS[args.format](r)) for r in results], indent=2) + "\n"
        else:
            body = "".join(RENDERERS[args.format](r) for r in results)
        if args.output:
            _write(Path(args.output), body)
            _info(args, f"[momtest-lint] wrote {args.output}")
        else:
            sys.stdout.write(body)
    elif args.out_dir:
        sys.stdout.write("\n".join(render_text(r, args.max_fixes, color=_use_color()) for r in results))

    if args.fail_under is not None:
        failing = [r for r in results if r["score"] < args.fail_under]
        for r in failing:
            print(f"momtest-lint: {r['source']} scored {r['score']} < --fail-under {args.fail_under:g}", file=sys.stderr)
        if failing:
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
