"""Bundled fonts (Schibsted Grotesk, JetBrains Mono; SIL OFL) and text measurement.

The fonts are embedded as base64 ``@font-face`` data URIs so reports and share cards
stay self-contained. ``text_width`` uses real advance widths of Schibsted Grotesk
(weight 800, measured once from the font) so card headlines can be wrapped and
truncated without a layout engine.
"""

from __future__ import annotations

import base64
from functools import lru_cache
from importlib import resources

SANS = '"Schibsted Grotesk", ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif'
MONO = '"JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace'
ELLIPSIS = "…"

# Advance widths (em) at weight 800 for " " .. "~", then ’ … − ·
_CHARS = "".join(chr(c) for c in range(32, 127)) + "’…−·"
_W800 = (
    0.192, 0.297, 0.418, 0.746, 0.614, 0.936, 0.699, 0.23, 0.364, 0.364, 0.392, 0.635, 0.304, 0.454, 0.314, 0.494,
    0.64, 0.429, 0.606, 0.614, 0.645, 0.631, 0.624, 0.583, 0.626, 0.626, 0.314, 0.307, 0.635, 0.635, 0.635, 0.578,
    0.937, 0.754, 0.693, 0.723, 0.752, 0.614, 0.594, 0.735, 0.767, 0.456, 0.61, 0.753, 0.593, 0.962, 0.783, 0.767,
    0.695, 0.767, 0.712, 0.663, 0.707, 0.736, 0.729, 1.038, 0.769, 0.673, 0.65, 0.383, 0.494, 0.383, 0.635, 0.5,
    0.5, 0.614, 0.644, 0.595, 0.643, 0.606, 0.381, 0.588, 0.618, 0.301, 0.315, 0.63, 0.312, 0.929, 0.632, 0.617,
    0.644, 0.644, 0.481, 0.557, 0.396, 0.632, 0.625, 0.908, 0.626, 0.634, 0.558, 0.373, 0.287, 0.373, 0.635, 0.304,
    0.864, 0.635, 0.314,
)  # fmt: skip
WIDTHS = dict(zip(_CHARS, _W800, strict=True))
_DEFAULT = 0.66  # unknown glyphs (accents, CJK fallbacks): err on the wide side
# Relative to weight 800 (measured averages).
_WEIGHT_FACTOR = {400: 0.93, 500: 0.95, 600: 0.97, 700: 0.975, 800: 1.0, 900: 1.025}


@lru_cache(maxsize=4)
def _font_b64(name: str) -> str:
    data = (resources.files("momtest_lint") / "assets" / "fonts" / name).read_bytes()
    return base64.b64encode(data).decode("ascii")


def font_face_css(mono: bool = False) -> str:
    """``@font-face`` rules with the bundled WOFF2 files as data URIs."""
    css = (
        "@font-face{font-family:'Schibsted Grotesk';font-style:normal;font-weight:400 900;font-display:swap;"
        f"src:url(data:font/woff2;base64,{_font_b64('schibsted-grotesk.woff2')}) format('woff2')}}"
    )
    if mono:
        css += (
            "@font-face{font-family:'JetBrains Mono';font-style:normal;font-weight:400 700;font-display:swap;"
            f"src:url(data:font/woff2;base64,{_font_b64('jetbrains-mono.woff2')}) format('woff2')}}"
        )
    return css


def text_width(text: str, size: float, weight: int = 800) -> float:
    """Approximate rendered width in px of ``text`` set in Schibsted Grotesk."""
    factor = _WEIGHT_FACTOR.get(weight, 1.0)
    return sum(WIDTHS.get(ch, _DEFAULT) for ch in text) * size * factor


def fit_text(text: str, max_width: float, size: float, weight: int = 800) -> str:
    """Return ``text`` unchanged if it fits, else the longest prefix that fits plus an ellipsis."""
    text = " ".join(str(text).split())
    if text_width(text, size, weight) <= max_width:
        return text
    budget = max_width - text_width(ELLIPSIS, size, weight)
    out = ""
    for ch in text:
        if text_width(out + ch, size, weight) > budget:
            break
        out += ch
    return out.rstrip(" ,.;:-") + ELLIPSIS


def wrap_text(text: str, max_width: float, size: float, weight: int = 800, max_lines: int = 2) -> list[str]:
    """Greedy word wrap into at most ``max_lines`` lines; the last line is truncated with an ellipsis."""
    words = " ".join(str(text).split()).split(" ")
    lines: list[str] = []
    current = ""
    for i, word in enumerate(words):
        trial = f"{current} {word}".strip()
        if text_width(trial, size, weight) <= max_width or not current:
            current = trial
            continue
        lines.append(current)
        current = word
        if len(lines) == max_lines - 1:
            current = " ".join(words[i:])
            break
    lines.append(current)
    return [fit_text(ln, max_width, size, weight) for ln in lines if ln][:max_lines]


def fit_headline(
    text: str, max_width: float, sizes: tuple[float, ...] = (60, 56, 52, 48), weight: int = 800, max_lines: int = 2
) -> tuple[float, list[str]]:
    """Pick the largest size at which ``text`` wraps into ``max_lines`` without truncation (else the smallest, truncated)."""
    for size in sizes:
        lines = wrap_text(text, max_width, size, weight, max_lines)
        if not lines[-1].endswith(ELLIPSIS) and " ".join(lines) == " ".join(str(text).split()):
            return size, lines
    return sizes[-1], wrap_text(text, max_width, sizes[-1], weight, max_lines)
