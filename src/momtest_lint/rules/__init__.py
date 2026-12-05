"""Pluggable rule registry.

A rule is a small class with an ``id``, a human ``name``, scoring weights and one of
three hooks depending on its ``scope``:

* ``"question"``  -> ``match_question(question, ctx)`` returns a list of (start, end) spans
  (relative to the question text) or ``None``. Question rules marked ``exclusive`` compete:
  each question is assigned to the single exclusive rule with the highest ``priority``.
* ``"turn"``      -> ``check_turn(turn, ctx)`` returns a list of Findings.
* ``"transcript"``-> ``check(ctx)`` returns a list of Findings.

Register a new rule with the ``@register`` decorator (see CONTRIBUTING.md).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, ClassVar

if TYPE_CHECKING:
    from ..models import Finding, Question, Transcript, Turn

Span = tuple[int, int]


@dataclass
class Context:
    transcript: Transcript
    questions: dict[int, list[Question]] = field(default_factory=dict)
    config: dict = field(default_factory=dict)

    @property
    def turns(self) -> list[Turn]:
        return self.transcript.turns

    def next_interviewer_turn(self, index: int) -> Turn | None:
        for t in self.turns[index + 1 :]:
            if t.is_interviewer:
                return t
        return None


class Rule:
    id: ClassVar[str] = ""
    name: ClassVar[str] = ""
    description: ClassVar[str] = ""
    scope: ClassVar[str] = "question"
    kind: ClassVar[str] = "anti"  # "anti" (penalised) or "good" (credited)
    per_hit: ClassVar[float] = 0.0
    cap: ClassVar[float] = 0.0
    exclusive: ClassVar[bool] = False
    priority: ClassVar[int] = 0
    message: ClassVar[str] = ""

    def match_question(self, question: Question, ctx: Context) -> list[Span] | None:
        return None

    def check_turn(self, turn: Turn, ctx: Context) -> list[Finding]:
        return []

    def check(self, ctx: Context) -> list[Finding]:
        return []

    def suggest(self, quote: str, ctx: Context) -> str:
        return ""

    def penalty(self, findings: list[Finding], ctx: Context) -> float:
        """Default scoring: ``per_hit`` points per scored finding, capped at ``cap``."""
        hits = sum(1 for f in findings if f.scored)
        return min(self.cap, self.per_hit * hits)


_REGISTRY: dict[str, type[Rule]] = {}


def register(cls: type[Rule]) -> type[Rule]:
    if not cls.id:
        raise ValueError(f"{cls.__name__} has no id")
    _REGISTRY[cls.id] = cls
    return cls


def all_rules() -> list[Rule]:
    from . import builtin  # noqa: F401  (ensures built-ins are registered)

    return [cls() for _, cls in sorted(_REGISTRY.items())]


def get_rule(rule_id: str) -> Rule:
    from . import builtin  # noqa: F401

    return _REGISTRY[rule_id]()
