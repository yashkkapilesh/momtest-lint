"""Sentence splitting and question extraction helpers."""

from __future__ import annotations

import re

from .models import Question, Turn

_SENT_END = re.compile(r"[^.?!]+(?:[.?!]+|$)")
_INTERROGATIVE = re.compile(
    r"^(?:so,?\s+|and,?\s+|but,?\s+|okay,?\s+|ok,?\s+|um,?\s+|uh,?\s+|right,?\s+|cool,?\s+)*"
    r"(?:who|what|when|where|why|how|which|whose|"
    r"do|does|did|is|are|was|were|have|has|had|can|could|would|will|should|shall|may|might|"
    r"don't|doesn't|didn't|isn't|aren't|wasn't|weren't|won't|wouldn't|haven't|hasn't|can't|couldn't)\b",
    re.I,
)
OPEN_PROMPT = re.compile(
    r"\b(?:tell me (?:about|more)|walk me through|talk me through|take me through|show me|"
    r"describe|say more|help me understand)\b",
    re.I,
)

STOPWORDS = frozenset(
    """a an the and or but if so of to in on at for with from by about as is are was were be been
    being it its this that these those i you he she we they me him her us them my your our their
    do does did have has had not no yes just really very like um uh yeah okay ok right well
    what when where why how who which would could should will can there here then than also
    because thing things kind sort lot get got going know think mean""".split()
)


def sentences(text: str) -> list[tuple[int, int, str]]:
    """Split text into (start, end, sentence) tuples with original offsets."""
    out: list[tuple[int, int, str]] = []
    for m in _SENT_END.finditer(text):
        raw = m.group(0)
        stripped = raw.strip()
        if not stripped:
            continue
        lead = len(raw) - len(raw.lstrip())
        start = m.start() + lead
        out.append((start, start + len(stripped), stripped))
    return out


def is_question(sentence: str) -> bool:
    s = sentence.strip()
    if s.endswith("?"):
        return True
    if OPEN_PROMPT.search(s):
        return True
    # Unpunctuated transcripts: an interrogative opener with no terminal period.
    return not s.endswith((".", "!")) and bool(_INTERROGATIVE.match(s))


def extract_questions(turn: Turn) -> list[Question]:
    return [Question(turn_index=turn.index, text=s, start=a, end=b) for a, b, s in sentences(turn.text) if is_question(s)]


def content_words(text: str, min_len: int = 5) -> set[str]:
    return {w for w in re.findall(r"[a-z][a-z'\-]+", text.lower()) if len(w) >= min_len and w not in STOPWORDS}
