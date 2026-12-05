"""Parse speaker-labelled transcripts (.txt, .vtt, .srt) into turns.

Supported shapes:

* ``Name: text`` lines (optionally prefixed by ``[00:01:02]`` / ``00:01`` timestamps)
* Otter/Zoom style headers: ``Name  0:03`` on one line, text on the following lines
* WebVTT cues with ``<v Name>`` voice tags or ``Name:`` prefixes
* SRT cues with ``Name:`` or ``[Name]`` prefixes

Consecutive turns by the same speaker are merged. Everything is treated as untrusted
plain text: no markup is interpreted beyond stripping VTT tags.
"""

from __future__ import annotations

import re
from pathlib import Path

from .models import Transcript, Turn

MAX_BYTES = 5 * 1024 * 1024  # 5 MB hard cap on input size


class TranscriptError(ValueError):
    """Raised when a transcript cannot be read or contains no speaker turns."""


_TS = r"\(?\[?\d{1,2}:\d{2}(?::\d{2})?(?:[.,]\d{1,3})?\]?\)?"
_NAME = r"[A-Za-z0-9][\w .'\-()#&]{0,38}?"
_TXT_LINE = re.compile(rf"^\s*(?:{_TS}\s*[-–]?\s*)?(?P<name>{_NAME})\s*(?:{_TS})?\s*:\s+(?P<text>.+?)\s*$")
_TXT_LINE_EMPTY = re.compile(rf"^\s*(?:{_TS}\s*)?(?P<name>{_NAME})\s*(?:{_TS})?\s*:\s*$")
_HEADER = re.compile(rf"^\s*(?P<name>{_NAME})\s+(?P<ts>{_TS})\s*$")
_CUE_TIME = re.compile(r"^\s*(?P<a>(?:\d{1,2}:)?\d{1,2}:\d{2}[.,]\d{1,3})\s*-->\s*(?P<b>(?:\d{1,2}:)?\d{1,2}:\d{2}[.,]\d{1,3})")
_VOICE = re.compile(r"<v(?:\.[\w.-]+)?\s+([^>]{1,60})>", re.I)
_TAG = re.compile(r"</?[^>]{1,80}>")
_BRACKET_NAME = re.compile(r"^\s*\[(?P<name>[^\]]{1,40})\]\s*(?P<text>.*)$")
_INLINE_NAME = re.compile(rf"^\s*(?:-\s*)?(?P<name>{_NAME}):\s+(?P<text>.*)$")
_TS_PREFIX = re.compile(rf"^\s*{_TS}\s*")

# Words that commonly appear before a colon but are not speaker names.
_NOT_NAMES = {
    "note",
    "notes",
    "http",
    "https",
    "example",
    "e.g",
    "i.e",
    "ps",
    "update",
    "warning",
    "todo",
    "re",
    "subject",
    "date",
    "time",
    "location",
    "agenda",
    "summary",
    "kind",
}


def _plausible_name(name: str) -> bool:
    name = name.strip()
    words = name.split()
    if not words or len(words) > 4:
        return False
    if name.lower() in _NOT_NAMES or name.lower().startswith(("http", "www")):
        return False
    if len(words) > 1:
        # Multi-word labels look like "Speaker 1" or "Maria Lopez (PM)", not "Here is the thing".
        return all(w[0].isupper() or w[0].isdigit() or w[0] in "(#&-" for w in words)
    return True


def _seconds(ts: str) -> float:
    ts = ts.replace(",", ".")
    parts = [float(p) for p in ts.split(":")]
    total = 0.0
    for p in parts:
        total = total * 60 + p
    return total


def read_text(path: str | Path, max_bytes: int = MAX_BYTES) -> str:
    p = Path(path)
    size = p.stat().st_size
    if size > max_bytes:
        raise TranscriptError(f"{p.name}: file is {size} bytes; limit is {max_bytes} (use --max-bytes)")
    data = p.read_bytes()
    text = data.decode("utf-8-sig", errors="replace")
    return text.replace("\r\n", "\n").replace("\r", "\n")


def detect_format(text: str, filename: str = "") -> str:
    low = filename.lower()
    if low.endswith(".vtt") or text.lstrip().startswith("WEBVTT"):
        return "vtt"
    if low.endswith(".srt"):
        return "srt"
    head = "\n".join(text.splitlines()[:6])
    if re.search(r"^\d+\s*\n\s*\d{1,2}:\d{2}:\d{2}[,.]\d{3}\s*-->", head, re.M):
        return "srt"
    return "txt"


def _merge(raw: list[tuple[str, str, int, float | None]]) -> list[Turn]:
    turns: list[Turn] = []
    for speaker, text, line, start in raw:
        text = re.sub(r"\s+", " ", text).strip()
        if not text:
            continue
        if turns and turns[-1].speaker == speaker:
            turns[-1].text = f"{turns[-1].text} {text}"
            continue
        turns.append(Turn(index=len(turns), speaker=speaker, text=text, line=line, start=start))
    return turns


def parse_txt(text: str) -> list[Turn]:
    raw: list[tuple[str, str, int, float | None]] = []
    current: str | None = None
    for lineno, line in enumerate(text.split("\n"), start=1):
        if not line.strip():
            continue
        ts_match = re.match(rf"^\s*({_TS})", line)
        start = _seconds(ts_match.group(1).strip("[]()")) if ts_match else None
        m = _TXT_LINE.match(line)
        if m and _plausible_name(m.group("name")):
            current = m.group("name").strip()
            raw.append((current, m.group("text"), lineno, start))
            continue
        m = _TXT_LINE_EMPTY.match(line) or _HEADER.match(line)
        if m and _plausible_name(m.group("name")):
            current = m.group("name").strip()
            hdr_ts = m.groupdict().get("ts")
            raw.append((current, "", lineno, _seconds(hdr_ts.strip("[]()")) if hdr_ts else start))
            continue
        if current is not None:
            raw.append((current, _TS_PREFIX.sub("", line), lineno, None))
    # Header-only rows carry the line/timestamp; keep them so the merged turn inherits them.
    return _merge_keep_headers(raw)


def _merge_keep_headers(raw: list[tuple[str, str, int, float | None]]) -> list[Turn]:
    turns: list[Turn] = []
    pending: tuple[str, int, float | None] | None = None
    for speaker, text, line, start in raw:
        text = re.sub(r"\s+", " ", text).strip()
        if not text:
            pending = (speaker, line, start)
            continue
        if pending and pending[0] == speaker:
            line, start = pending[1], pending[2] if start is None else start
        pending = None
        if turns and turns[-1].speaker == speaker:
            turns[-1].text = f"{turns[-1].text} {text}"
            continue
        turns.append(Turn(index=len(turns), speaker=speaker, text=text, line=line, start=start))
    return turns


def _cues(text: str) -> list[tuple[int, float, list[str]]]:
    """Return (line_number, start_seconds, payload_lines) for each cue."""
    cues: list[tuple[int, float, list[str]]] = []
    lines = text.split("\n")
    i = 0
    while i < len(lines):
        m = _CUE_TIME.match(lines[i])
        if not m:
            i += 1
            continue
        start = _seconds(m.group("a"))
        lineno = i + 1
        payload: list[str] = []
        i += 1
        while i < len(lines) and lines[i].strip():
            payload.append(lines[i])
            i += 1
        cues.append((lineno, start, payload))
    return cues


def parse_vtt(text: str) -> list[Turn]:
    raw: list[tuple[str, str, int, float | None]] = []
    current = "Unknown"
    for lineno, start, payload in _cues(text):
        for line in payload:
            v = _VOICE.search(line)
            if v:
                current = v.group(1).strip()
                body = _TAG.sub("", line)
            else:
                body = _TAG.sub("", line)
                m = _INLINE_NAME.match(body)
                if m and _plausible_name(m.group("name")):
                    current = m.group("name").strip()
                    body = m.group("text")
            raw.append((current, body, lineno, start))
    return _merge(raw)


def parse_srt(text: str) -> list[Turn]:
    raw: list[tuple[str, str, int, float | None]] = []
    current = "Unknown"
    for lineno, start, payload in _cues(text):
        for line in payload:
            body = _TAG.sub("", line)
            m = _BRACKET_NAME.match(body) or _INLINE_NAME.match(body)
            if m and _plausible_name(m.group("name")):
                current = m.group("name").strip()
                body = m.group("text")
            raw.append((current, body, lineno, start))
    return _merge(raw)


def parse_text(text: str, filename: str = "<stdin>", fmt: str | None = None) -> Transcript:
    fmt = fmt or detect_format(text, filename)
    parser = {"vtt": parse_vtt, "srt": parse_srt, "txt": parse_txt}.get(fmt)
    if parser is None:
        raise TranscriptError(f"unknown format: {fmt}")
    turns = parser(text)
    if not turns:
        raise TranscriptError(
            f"{filename}: no speaker turns found. Expected lines like 'Interviewer: ...', "
            "'Speaker 1: ...' or VTT '<v Name>' tags."
        )
    for i, t in enumerate(turns):
        t.index = i
    return Transcript(turns=turns, source=filename, fmt=fmt)


def parse_file(path: str | Path, fmt: str | None = None, max_bytes: int = MAX_BYTES) -> Transcript:
    try:
        text = read_text(path, max_bytes=max_bytes)
    except OSError as exc:
        raise TranscriptError(f"cannot read {path}: {exc.strerror or exc}") from exc
    return parse_text(text, filename=Path(path).name, fmt=fmt)
