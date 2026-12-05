"""shields.io static badge snippet (no network call is made by this tool)."""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from . import shield_color


def badge_url(result: dict[str, Any]) -> str:
    label = quote("Interviewer Score".replace("-", "--"), safe="")
    msg = quote(f"{result['score']}/100 ({result['grade']})".replace("-", "--"), safe="")
    return f"https://img.shields.io/badge/{label}-{msg}-{shield_color(result['score'])}"


def render_badge(result: dict[str, Any]) -> str:
    url = badge_url(result)
    return f"[![Interviewer Score]({url})](https://github.com/yashkkapilesh/momtest-lint)\n"
