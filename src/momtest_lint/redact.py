"""Redaction of emails, phone numbers, speaker names and user-supplied names."""

from __future__ import annotations

import re

from .models import Transcript

EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")
PHONE = re.compile(r"(?<![\w])(?:\+?\d{1,3}[\s.-]?)?(?:\(\d{2,4}\)|\d{2,4})[\s.-]?\d{3}[\s.-]?\d{3,4}(?![\w])")
URL_CRED = re.compile(r"\b(https?://)[^\s/@]+:[^\s/@]+@", re.I)


def redact_text(text: str, names: list[str] | None = None) -> str:
    text = URL_CRED.sub(r"\1[REDACTED]@", text)
    text = EMAIL.sub("[EMAIL]", text)
    text = PHONE.sub("[PHONE]", text)
    for name in sorted({n.strip() for n in names or [] if len(n.strip()) >= 2}, key=len, reverse=True):
        text = re.sub(rf"\b{re.escape(name)}\b", "[NAME]", text, flags=re.I)
    return text


def redact_transcript(transcript: Transcript, interviewer: list[str], names: list[str] | None = None) -> Transcript:
    """Replace speaker labels with roles and scrub PII from every turn (in place)."""
    extra = list(names or [])
    # Speaker names (and their first names) are scrubbed from the text too.
    for s in transcript.speakers:
        if re.match(r"^(?:speaker|participant|interviewer|moderator|host|unknown)\b", s, re.I):
            continue
        extra.append(s)
        first = s.split()[0]
        if len(first) >= 3 and first[0].isupper():
            extra.append(first)
    mapping: dict[str, str] = {}
    p = 0
    for s in transcript.speakers:
        if s in interviewer:
            mapping[s] = "Interviewer" if len(interviewer) == 1 else f"Interviewer {interviewer.index(s) + 1}"
        else:
            p += 1
            mapping[s] = f"Participant {p}"
    for t in transcript.turns:
        t.speaker = mapping[t.speaker]
        t.text = redact_text(t.text, extra)
    return transcript
