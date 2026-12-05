"""Output renderers: text, JSON, Markdown, HTML, SVG card, SARIF and badge."""

from __future__ import annotations

from html import escape as _escape

RULE_COLORS = {
    "ML001": "#e5484d",
    "ML002": "#f76b15",
    "ML003": "#8e4ec6",
    "ML004": "#d6409f",
    "ML005": "#c28a00",
    "ML006": "#0090ff",
    "ML007": "#12a594",
    "ML008": "#6e56cf",
}
GOOD_COLOR = "#30a46c"


def esc(value: object) -> str:
    """Escape any user-derived value for HTML/SVG text and attribute contexts."""
    return _escape(str(value), quote=True)


def score_color(score: int) -> str:
    if score >= 90:
        return "#30a46c"
    if score >= 75:
        return "#3e9b4f"
    if score >= 60:
        return "#c28a00"
    if score >= 40:
        return "#f76b15"
    return "#e5484d"


def shield_color(score: int) -> str:
    if score >= 90:
        return "brightgreen"
    if score >= 75:
        return "green"
    if score >= 60:
        return "yellow"
    if score >= 40:
        return "orange"
    return "red"


def color_for(rule_id: str) -> str:
    return RULE_COLORS.get(rule_id, GOOD_COLOR)
