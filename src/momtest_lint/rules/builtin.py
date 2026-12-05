"""The 8 built-in anti-patterns plus 4 credited good behaviours.

Every detector is a deterministic regex or turn-taking metric. Weights are class
attributes so they are visible, documented and overridable via ``--config``.
"""

from __future__ import annotations

import re

from ..models import Finding, Question, Turn
from ..text import OPEN_PROMPT, content_words, sentences
from . import Context, Rule, Span, register

FILLERS = r"^(?:(?:so|and|but|okay|ok|um|uh|right|cool|great|got it|alright|now|and then)[,.]?\s+)*"


def _spans(patterns: list[re.Pattern[str]], text: str) -> list[Span]:
    spans: list[Span] = []
    for p in patterns:
        spans.extend(m.span() for m in p.finditer(text))
    return sorted(set(spans))


def _c(*pats: str) -> list[re.Pattern[str]]:
    return [re.compile(p, re.I) for p in pats]


def _sentence_at(text: str, pos: int, extra: int = 0) -> str:
    """Return the sentence containing ``pos`` (plus ``extra`` following sentences)."""
    sents = sentences(text)
    for i, (a, b, _) in enumerate(sents):
        if a <= pos < b or pos < a:
            return " ".join(x[2] for x in sents[i : i + 1 + extra])
    return text


def _short(text: str, n: int = 140) -> str:
    text = text.strip()
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"


# ---------------------------------------------------------------------------
# ML001 Leading questions
# ---------------------------------------------------------------------------
LEADING = _c(
    r"\b(?:don't|doesn't|didn't|wouldn't|won't|isn't|aren't|wasn't|shouldn't|can't|haven't) "
    r"(?:you|it|that|this|they|there)\b",
    r"(?:,\s*|\s)(?:right|correct|yeah|true|no)\s*\?\s*$",
    r"\bsurely\b",
    r"\bi (?:assume|bet|imagine|guess|suppose|take it) (?:you|that|it|this)\b",
    r"\bhow (?:frustrating|annoying|painful|hard|difficult|stressful|awful|terrible|bad|tedious) "
    r"(?:is|was|does|has)\b",
    r"\bhow much do you (?:hate|love|dread)\b",
    r"\byou (?:must|probably|obviously) (?:\w+)\b",
    r"\bobviously\b",
    r"\b(?:agree|admit) that\b",
    r"\bso you(?:'d| would)? (?:say|agree)\b",
)


@register
class LeadingQuestion(Rule):
    id = "ML001"
    name = "Leading question"
    description = 'The question embeds the answer you hope to hear ("Don\'t you find X frustrating?").'
    per_hit = 5
    cap = 20
    exclusive = True
    priority = 30
    message = "Leading question: the wording suggests the answer."

    def match_question(self, question: Question, ctx: Context) -> list[Span] | None:
        return _spans(LEADING, question.text) or None

    def suggest(self, quote: str, ctx: Context) -> str:
        if re.search(r"frustrat|annoy|pain|hate|hard|difficult|stress|tedious", quote, re.I):
            return 'Ask neutrally: "What was the hardest part the last time you did that?"'
        return 'Remove the embedded answer: "How did that go the last time it came up?"'


# ---------------------------------------------------------------------------
# ML002 Hypotheticals / future-tense traps
# ---------------------------------------------------------------------------
FUTURE = _c(
    r"\bwould you(?! (?:mind|tell|walk|describe|explain|share|show|give|talk|take|say|elaborate|expand)\b)",
    r"\bwill you\b",
    r"\bcould you see yourself\b",
    r"\bif (?:we|you|i|there|someone|it) (?:built|build|made|make|had|have|offered|added|launched|"
    r"created|could|was|were|existed|did)\b",
    r"\bimagine\b",
    r"\bin the future\b",
    r"\bdo you think (?:you(?:'d| would| will| might)|it would|people would|that would)\b",
    r"\bhow likely\b",
    r"\bwould (?:it|that|this|people|anyone|your team|you guys)\b",
    r"\bare you (?:going|planning) to\b",
    r"\bmight you\b",
    r"\bwhat if\b",
    r"\bsuppose\b",
    r"\bhypothetically\b",
    r"\byou(?:'d| would) (?:pay|use|buy|switch|sign up|try|recommend)\b",
    r"\b(?:do you|you) think\b[^.?!]{0,80}\b(?:would|will|could)\b",
)


@register
class FutureTenseTrap(Rule):
    id = "ML002"
    name = "Future-tense trap"
    description = (
        'Hypotheticals and predictions ("Would you use...", "If we built..."). People are optimistic liars about the future.'
    )
    per_hit = 4
    cap = 16
    exclusive = True
    priority = 20
    message = "Future-tense trap: asks for a prediction, not past behaviour."

    def match_question(self, question: Question, ctx: Context) -> list[Span] | None:
        return _spans(FUTURE, question.text) or None

    def suggest(self, quote: str, ctx: Context) -> str:
        if re.search(r"\b(?:pay|price|cost|buy|spend|worth|budget)\b", quote, re.I):
            return 'Ask about real spend: "What are you paying to deal with this today? What did you try before?"'
        if re.search(r"\b(?:use|try|sign up|switch|adopt|recommend)\b", quote, re.I):
            return 'Ask about the past: "When did you last try to solve this? What did you use?"'
        return 'Swap the prediction for a story: "Tell me about the last time this happened. What did you do?"'


# ---------------------------------------------------------------------------
# ML003 Pitching
# ---------------------------------------------------------------------------
PITCH = _c(
    r"\b(?:we(?:'re| are)|i(?:'m| am)) (?:building|making|developing|creating|launching|working on)\b",
    r"\bour (?:app|product|tool|platform|solution|software|startup|prototype|service|feature|features|"
    r"dashboard|idea|beta|mvp|integration)\b",
    r"\b(?:it|the app|the tool|the platform|this) (?:lets|will let|allows|will allow|helps|will help|"
    r"automatically|automates|syncs|integrates|does all)\b",
    r"\bwe (?:built|have built|made|designed|added|offer|provide|integrate|automate)\b",
    r"\b(?:with|using) (?:our|my) (?:app|tool|product|platform|solution|software)\b",
    r"\bthe (?:killer|main|coolest|best) feature\b",
    r"\bai[- ]powered\b",
    r"\bone[- ]click\b",
    r"\bfree trial\b",
    r"\bper (?:month|seat|user)\b",
    r"\bimagine (?:an?|our) (?:app|tool|product|platform|dashboard)\b",
    r"\bwe(?:'ve| have)? been (?:sketching|building|working on|designing|prototyping) (?:a|an|this|some|the)\b",
    r"\b(?:a|our|the) (?:feature|tool|product) (?:where|that will|which will)\b",
    r"\bso you (?:wouldn't|won't|don't) (?:need|have to)\b",
)


@register
class Pitching(Rule):
    id = "ML003"
    name = "Pitching"
    description = "The interviewer describes the solution or its features instead of learning about the problem."
    scope = "turn"
    per_hit = 6
    cap = 18
    message = "Pitching: describing your solution biases every answer that follows."

    def check_turn(self, turn: Turn, ctx: Context) -> list[Finding]:
        if not turn.is_interviewer:
            return []
        spans = _spans(PITCH, turn.text)
        if not spans:
            return []
        a = spans[0][0]
        return [
            Finding(
                rule_id=self.id,
                rule_name=self.name,
                turn_index=turn.index,
                message=self.message,
                suggestion=self.suggest(turn.text, ctx),
                quote=_short(_sentence_at(turn.text, a, extra=1), 200),
                spans=spans,
            )
        ]

    def suggest(self, quote: str, ctx: Context) -> str:
        return 'Park the pitch until the end. Ask instead: "How are you handling this today?"'


# ---------------------------------------------------------------------------
# ML004 Compliment / approval fishing
# ---------------------------------------------------------------------------
COMPLIMENT = _c(
    r"\bdo you (?:like|love)\b",
    r"\bwhat do you think (?:of|about) (?:my|our|the|this) (?:idea|app|product|design|feature|concept|"
    r"prototype|demo|solution|mockup|approach|tool)\b",
    r"\b(?:isn't|is not|wasn't|ain't) (?:that|it|this) (?:great|cool|awesome|amazing|nice|neat|useful|"
    r"helpful|smart|clever)\b",
    r"\bsounds? (?:good|great|useful|helpful|cool|interesting|awesome|amazing)\b",
    r"\b(?:pretty|so|really) (?:cool|awesome|great|neat|amazing)\b[^.?!]*\?",
    r"\bhow (?:much )?(?:do|would) you (?:like|love)\b",
    r"\bwould (?:that|this|it) be (?:helpful|useful|valuable|great|cool|interesting|amazing)\b",
    r"\bis (?:that|this) something you(?:'d| would)\b",
    r"\bdo you agree\b",
    r"\b(?:do you|did you|you) (?:love|like) (?:it|that|this)\b",
    r"^\s*(?:love|like) (?:it|that|this)\s*\?",
    r"\bhow cool is\b",
)


@register
class ComplimentFishing(Rule):
    id = "ML004"
    name = "Compliment fishing"
    description = 'Seeks approval ("Do you like it?", "Isn\'t that great?"). Compliments are not data.'
    per_hit = 4
    cap = 12
    exclusive = True
    priority = 40
    message = "Approval fishing: compliments feel good but carry no evidence."

    def match_question(self, question: Question, ctx: Context) -> list[Span] | None:
        return _spans(COMPLIMENT, question.text) or None

    def suggest(self, quote: str, ctx: Context) -> str:
        return 'Skip the approval check. Ask what they already did: "What have you tried so far to fix this?"'


# ---------------------------------------------------------------------------
# ML005 Closed yes/no questions
# ---------------------------------------------------------------------------
CLOSED = re.compile(
    FILLERS + r"(?P<aux>do|does|did|is|are|was|were|have|has|had|can|could|should|will|would|shall|may|might|"
    r"any|anything|don't|didn't|isn't|aren't)\b",
    re.I,
)
OPEN_POLITE = re.compile(
    FILLERS + r"(?:can|could|would|will) you (?:please )?(?:tell|walk|talk|describe|explain|share|show|give|take|"
    r"say|elaborate|expand|help me)\b|would you mind\b",
    re.I,
)


@register
class ClosedQuestion(Rule):
    id = "ML005"
    name = "Closed question"
    description = 'A yes/no question where an open "how / what / tell me about" question would yield a story.'
    per_hit = 2
    cap = 8
    exclusive = True
    priority = 10
    yields_to_good = True
    message = "Closed question: invites a yes/no instead of a story."

    def match_question(self, question: Question, ctx: Context) -> list[Span] | None:
        q = question.text
        if OPEN_POLITE.match(q) or OPEN_PROMPT.search(q):
            return None
        m = CLOSED.match(q)
        if not m:
            return None
        return [m.span("aux")]

    def suggest(self, quote: str, ctx: Context) -> str:
        q = quote.strip().rstrip("?")
        m = re.match(FILLERS + r"(?:do|does) you (.+)$", q, re.I)
        if m and not re.match(r"think\b", m.group(1), re.I):
            return f'Open it up: "How do you {m.group(1)}?"'
        m = re.match(FILLERS + r"(?:did|have|had) you (.+)$", q, re.I)
        if m:
            return f'Ask for the story: "Tell me about the last time — what happened when you {m.group(1)}?"'
        return 'Open it up: start with "how", "what" or "tell me about".'


# ---------------------------------------------------------------------------
# ML006 Interviewer talk ratio
# ---------------------------------------------------------------------------
@register
class TalkRatio(Rule):
    id = "ML006"
    name = "Interviewer talk ratio"
    description = (
        "Share of all words spoken by the interviewer. Target <= 25%; the penalty grows linearly "
        "to the cap at 60%. Long monologues are highlighted for context."
    )
    scope = "transcript"
    per_hit = 0
    cap = 15
    message = "Monologue: the interviewer held the floor for a long stretch."

    def ratio(self, ctx: Context) -> float:
        iw = sum(t.words for t in ctx.turns if t.is_interviewer)
        total = sum(t.words for t in ctx.turns)
        return iw / total if total else 0.0

    def check(self, ctx: Context) -> list[Finding]:
        limit = int(ctx.config.get("monologue_words", 70))
        out = []
        for t in ctx.turns:
            if t.is_interviewer and t.words >= limit:
                out.append(
                    Finding(
                        rule_id=self.id,
                        rule_name=self.name,
                        turn_index=t.index,
                        message=f"Monologue: {t.words} words in one interviewer turn.",
                        suggestion="Cut this to one short question and let them talk. Silence is fine.",
                        quote=_short(t.text),
                        spans=[],
                        scored=False,
                    )
                )
        return out

    def penalty(self, findings: list[Finding], ctx: Context) -> float:
        target = float(ctx.config.get("talk_target", 0.25))
        worst = float(ctx.config.get("talk_max", 0.60))
        r = self.ratio(ctx)
        if r <= target:
            return 0.0
        return round(min(self.cap, (r - target) / max(1e-9, worst - target) * self.cap), 1)


# ---------------------------------------------------------------------------
# ML007 Stacked / multi-part questions
# ---------------------------------------------------------------------------
STACK_JOIN = re.compile(
    r"(?:,\s*|\s)(?:and|or|also)\s+(?:what|how|why|when|where|who|do you|did you|would you|are you|"
    r"is it|have you|can you|will you)\b",
    re.I,
)


@register
class StackedQuestion(Rule):
    id = "ML007"
    name = "Stacked question"
    description = "Several questions fired in one turn. The participant answers the easiest one; the rest are lost."
    scope = "turn"
    per_hit = 3
    cap = 9
    message = "Stacked questions: ask one thing at a time."

    def check_turn(self, turn: Turn, ctx: Context) -> list[Finding]:
        if not turn.is_interviewer:
            return []
        qs = [q for q in ctx.questions.get(turn.index, []) if q.text.endswith("?")]
        joined = [q for q in qs if STACK_JOIN.search(q.text)]
        if len(qs) < 2 and not joined:
            return []
        first = qs[0] if qs else joined[0]
        spans = [(q.start, q.end) for q in qs]
        first_text = STACK_JOIN.split(first.text)[0].rstrip(" ,?") + "?"
        return [
            Finding(
                rule_id=self.id,
                rule_name=self.name,
                turn_index=turn.index,
                message=f"{max(len(qs), 2)} questions in one turn.",
                suggestion=f'Ask one at a time. Start with: "{_short(first_text, 100)}" and wait.',
                quote=_short(" ".join(q.text for q in qs) or first.text, 200),
                spans=spans,
            )
        ]


# ---------------------------------------------------------------------------
# ML008 Missed follow-ups
# ---------------------------------------------------------------------------
SIGNALS: dict[str, list[re.Pattern[str]]] = {
    "emotion": _c(
        r"\bfrustrat\w*",
        r"\bannoy\w*",
        r"\bhate[sd]?\b",
        r"\bnightmare\b",
        r"\bstress\w*",
        r"\bangry\b",
        r"\bupset\b",
        r"\bworr(?:y|ied|ies)\b",
        r"\bembarrass\w*",
        r"\bscared\b",
        r"\bfurious\b",
        r"\bdrives? me (?:crazy|nuts|insane)\b",
        r"\bpain in the\b",
        r"\bpainful\b",
        r"\bawful\b",
        r"\bhorrible\b",
        r"\bterrible\b",
        r"\bsucks?\b",
        r"\bpanic\w*",
        r"\bdread\w*",
        r"\bexhaust\w*",
        r"\boverwhelm\w*",
        r"\bfed up\b",
        r"\bcried\b",
        r"\bmiserable\b",
    ),
    "workaround": _c(
        r"\bworkarounds?\b",
        r"\bspreadsheets?\b",
        r"\bmanually\b",
        r"\bby hand\b",
        r"\bcopy(?:ing)? and past\w*",
        r"\bhack(?:ed|y)?\b",
        r"\bpost-it\w*",
        r"\bsticky notes?\b",
        r"\bgave up\b",
        r"\bswitched (?:to|from)\b",
        r"\bcancel(?:l?ed)\b",
    ),
    "cost": _c(
        r"\b(?:\d+|a few|several|two|three|four|five|six|ten|twenty) (?:hours?|days?|weeks?)\b",
        r"\$\s?\d[\d,]*(?:\.\d+)?k?",
        r"\b\d[\d,]* (?:dollars|bucks|euros|pounds)\b",
        r"\bcost (?:us|me|them)\b",
        r"\bpaid (?:for|a)\b",
        r"\bwasted?\b",
        r"\blost (?:a|the|us|me|two|three)\b",
        r"\bfined\b",
        r"\blate fees?\b",
        r"\b(?:hundred|thousand|grand) (?:dollars|bucks)\b",
    ),
    "story": _c(
        r"\blast (?:week|month|year|time|quarter|monday|tuesday|wednesday|thursday|friday|saturday|"
        r"sunday|night|spring|summer|fall|winter)\b",
        r"\byesterday\b",
        r"\bthe other day\b",
        r"\b(?:one|this one) time\b",
        r"\bi remember\b",
        r"\b(?:a|two|three|few|couple of|\d+) (?:weeks?|months?|days?|years?) ago\b",
    ),
}
FOLLOW_UP = re.compile(
    r"\bwhy\b|tell me more|say more|walk me through|talk me through|take me through|last time|"
    r"what happened|how did|what did you|what do you mean|how come|how so|example|what was that like|"
    r"how often|how much|how long|what made|go back to|you mentioned|you said|then what|what was hard|"
    r"what did that|what was the|how was that|what's that like|what does that|what have you tried|"
    r"what else have you tried|how do you (?:handle|deal with|manage) (?:that|it)",
    re.I,
)


@register
class MissedFollowUp(Rule):
    id = "ML008"
    name = "Missed follow-up"
    description = (
        "The participant gave a strong signal (emotion, workaround, cost/time, or a specific past story) "
        "and the interviewer moved on without digging in (why / tell me more / walk me through / last time)."
    )
    scope = "transcript"
    per_hit = 3
    cap = 15
    message = "Missed follow-up: a strong signal went unexplored."

    def check(self, ctx: Context) -> list[Finding]:
        min_words = int(ctx.config.get("signal_min_words", 6))
        out: list[Finding] = []
        for turn in ctx.turns:
            if turn.is_interviewer or turn.words < min_words:
                continue
            hits: list[tuple[Span, str]] = []
            for kind, pats in SIGNALS.items():
                hits.extend((s, kind) for s in _spans(pats, turn.text))
            if not hits:
                continue
            nxt = ctx.next_interviewer_turn(turn.index)
            if nxt is None:
                continue
            if FOLLOW_UP.search(nxt.text):
                continue
            signal_words = {turn.text[a:b].lower() for (a, b), _ in hits}
            if content_words(" ".join(signal_words), 4) & content_words(nxt.text, 4):
                continue  # interviewer picked up the thread using the participant's own words
            order = {"emotion": 0, "cost": 1, "workaround": 2, "story": 3}
            hits.sort(key=lambda h: (order.get(h[1], 9), h[0]))
            (a, b), kind = hits[0]
            phrase = turn.text[a:b]
            out.append(
                Finding(
                    rule_id=self.id,
                    rule_name=self.name,
                    turn_index=turn.index,
                    message=f'{self.message} ({kind}: "{phrase}"); next interviewer turn #{nxt.index + 1} moved on.',
                    suggestion=self._suggest(kind, phrase),
                    quote=_short(_sentence_at(turn.text, a), 200),
                    spans=sorted({s for s, _ in hits}),
                )
            )
        return out

    @staticmethod
    def _suggest(kind: str, phrase: str) -> str:
        if kind == "emotion":
            return f"Dig in: \"You said '{phrase}'. Why? Tell me about the last time that happened.\""
        if kind == "workaround":
            return f"Dig in: \"You mentioned '{phrase}'. Walk me through exactly how you do that.\""
        if kind == "cost":
            return f"Dig in: \"'{phrase}' — what did that cost you, and what did you do about it?\""
        return f"Dig in: \"Go back to '{phrase}'. Walk me through what happened.\""


# ---------------------------------------------------------------------------
# Good behaviours (credited, never penalised)
# ---------------------------------------------------------------------------
class GoodRule(Rule):
    kind = "good"
    per_hit = 2  # bonus points per credited question; total bonus capped in engine

    pattern: re.Pattern[str]

    def match_question(self, question: Question, ctx: Context) -> list[Span] | None:
        return [m.span() for m in self.pattern.finditer(question.text)] or None


@register
class PastSpecific(GoodRule):
    id = "GB001"
    name = "Past-specific question"
    description = 'Anchors on a real, recent event ("the last time you...", "what happened").'
    priority = 30
    message = "Good: asks about specific past behaviour."
    pattern = re.compile(
        r"\b(?:last time|the last (?:time|week|month|quarter|project|one|invoice|order|report)|most recent(?:ly)?|"
        r"tell me about (?:a|the) time|when was the last|what happened|yesterday|the other day|"
        r"last (?:week|month|quarter|year))\b",
        re.I,
    )


@register
class WalkThrough(GoodRule):
    id = "GB002"
    name = "Walk-through prompt"
    description = 'Asks them to narrate a real process step by step ("walk me through...").'
    priority = 40
    message = "Good: asks for a step-by-step story."
    pattern = re.compile(r"\b(?:walk|talk|take) me through\b|\bshow me (?:how|what|where)\b|\bstep by step\b", re.I)


@register
class DigDeeper(GoodRule):
    id = "GB003"
    name = "Dig-deeper follow-up"
    description = 'Follows a thread ("why?", "tell me more", "what do you mean?", "for example?").'
    priority = 10
    message = "Good: digs deeper on what they said."
    pattern = re.compile(
        r"^\s*(?:and\s+|so\s+)?why\b|\bwhy (?:was|is|did|do|does|not)\b|\btell me more\b|\bsay more\b|"
        r"\bwhat do you mean\b|\bhow come\b|\bhow so\b|\bwhat made (?:that|it|you)\b|\bgive me an example\b|"
        r"\bfor example\b|\bwhat was that like\b",
        re.I,
    )


@register
class WorkaroundProbe(GoodRule):
    id = "GB004"
    name = "Workaround / cost probe"
    description = 'Probes current solutions, money and time ("what have you tried?", "what does that cost?").'
    priority = 20
    message = "Good: probes current workaround or cost."
    pattern = re.compile(
        r"\bwhat (?:have you|did you|else have you) (?:tried|try)\b|"
        r"\bhow (?:do|are) you (?:currently|handling|dealing|solving|managing|doing that)\b|"
        r"\bhow do you (?:handle|deal with|solve|manage|do|track) (?:that|this|it)(?: today| now| currently)?\b|"
        r"\bwhat does (?:that|it) cost\b|\bhow much (?:time|money|does|did)\b|\bwho else\b|"
        r"\bhave you (?:paid|spent|looked for|searched|tried)\b|\bwhat (?:are you|have you been) using\b|"
        r"\bwhat do you use\b",
        re.I,
    )
