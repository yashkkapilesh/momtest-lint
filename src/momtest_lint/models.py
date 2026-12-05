"""Core data structures shared by the parser, rules, engine and renderers."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

INTERVIEWER = "I"
PARTICIPANT = "P"


@dataclass
class Turn:
    """One speaker turn (consecutive lines by the same speaker are merged)."""

    index: int
    speaker: str
    text: str
    line: int = 1
    start: float | None = None
    role: str = PARTICIPANT

    @property
    def words(self) -> int:
        return len(self.text.split())

    @property
    def is_interviewer(self) -> bool:
        return self.role == INTERVIEWER


@dataclass
class Question:
    """A question (or open prompt such as "walk me through...") inside an interviewer turn."""

    turn_index: int
    text: str
    start: int  # char offset inside Turn.text
    end: int


@dataclass
class Finding:
    """A flagged behaviour (anti-pattern) or a credited good behaviour."""

    rule_id: str
    rule_name: str
    turn_index: int
    message: str
    suggestion: str = ""
    quote: str = ""
    spans: list[tuple[int, int]] = field(default_factory=list)
    kind: str = "anti"  # "anti" | "good"
    scored: bool = True  # False => shown for context but excluded from per-hit penalty

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["spans"] = [list(s) for s in self.spans]
        return d


@dataclass
class Transcript:
    turns: list[Turn]
    source: str = "<stdin>"
    fmt: str = "txt"

    @property
    def speakers(self) -> list[str]:
        seen: list[str] = []
        for t in self.turns:
            if t.speaker not in seen:
                seen.append(t.speaker)
        return seen
