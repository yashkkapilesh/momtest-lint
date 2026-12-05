"""Output renderers: text, JSON, Markdown, HTML, SVG card, SARIF and badge."""

from __future__ import annotations

from html import escape as _escape


def esc(value: object) -> str:
    """Escape any user-derived value for HTML/SVG text and attribute contexts."""
    return _escape(str(value), quote=True)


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
