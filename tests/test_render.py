"""Tests for the visual surfaces: text fitting, the graded-paper strip, card, HTML and terminal output."""

from __future__ import annotations

import json
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from momtest_lint.engine import analyze  # noqa: E402
from momtest_lint.parser import parse_text  # noqa: E402
from momtest_lint.render import fonts, paper, story  # noqa: E402
from momtest_lint.render.html import render_html  # noqa: E402
from momtest_lint.render.svg import render_svg  # noqa: E402
from momtest_lint.render.text import render_text  # noqa: E402

DATA = ROOT / "src" / "momtest_lint" / "data" / "examples"


def example(name: str) -> dict:
    return analyze(parse_text((DATA / name).read_text(encoding="utf-8"), filename=name))


BAD = example("bad_pitchy_interview.txt")
GREAT = example("great_momtest_interview.srt")


class FittingTests(unittest.TestCase):
    def test_text_width_scales_with_size_and_weight(self):
        self.assertAlmostEqual(fonts.text_width("abc", 20), 2 * fonts.text_width("abc", 10))
        self.assertLess(fonts.text_width("abc", 20, 400), fonts.text_width("abc", 20, 900))
        self.assertGreater(fonts.text_width("WWW", 20), fonts.text_width("iii", 20))

    def test_fit_text_truncates_with_ellipsis(self):
        self.assertEqual(fonts.fit_text("short", 500, 20), "short")
        out = fonts.fit_text("a very long file name that will not fit.txt", 150, 20)
        self.assertTrue(out.endswith("…"))
        self.assertLessEqual(fonts.text_width(out, 20), 150)

    def test_wrap_text_respects_lines_and_width(self):
        lines = fonts.wrap_text("one two three four five six seven eight nine ten eleven twelve", 200, 30, max_lines=2)
        self.assertEqual(len(lines), 2)
        self.assertTrue(lines[-1].endswith("…"))
        for ln in lines:
            self.assertLessEqual(fonts.text_width(ln, 30), 200)
        self.assertLessEqual(fonts.text_width(fonts.wrap_text("x" * 200, 100, 20)[0], 20), 100)

    def test_fit_headline_shrinks_before_truncating(self):
        size, lines = fonts.fit_headline("Jordan pitched more than they listened", 700, sizes=(60, 48))
        self.assertIn(size, (60, 48))
        self.assertLessEqual(len(lines), 2)
        self.assertFalse(lines[-1].endswith("…"))


class StoryTests(unittest.TestCase):
    def test_headline_names_the_biggest_problem(self):
        self.assertEqual(story.headline(BAD), "Jordan pitched more than they listened")
        self.assertEqual(story.headline(GREAT), "The interviewer let Dana do the talking")

    def test_context_and_note_use_real_numbers(self):
        self.assertIn("pitching (−18)", story.context(BAD))
        self.assertTrue(story.teacher_note(GREAT).startswith("Clean paper"))

    def test_margin_label_counts_and_limits(self):
        self.assertEqual(story.margin_label(["ML002", "ML002", "ML003", "ML007"]), "Future-tense ×2, pitching +1")
        self.assertEqual(story.margin_label(["ML001"]), "Leading")


class StripTests(unittest.TestCase):
    def test_layout_fills_rows_and_keeps_order(self):
        rows, segs = paper.layout_strip([10, 50, 5, 200, 20], 300, 2)
        self.assertEqual(rows, 2)
        self.assertEqual([s.turn for s in segs if s.first], [0, 1, 2, 3, 4])
        for s in segs:
            self.assertGreaterEqual(s.x0, -0.01)
            self.assertLessEqual(s.x1, 300.5)
        self.assertGreater(max(s.x1 for s in segs if s.row == 1), 290)

    def test_layout_adds_rows_when_turns_do_not_fit(self):
        rows, _ = paper.layout_strip([1] * 200, 300, 1)
        self.assertGreater(rows, 1)

    def test_worst_turns_ranked_by_cost(self):
        worst = paper.worst_turns(BAD, 2)
        self.assertEqual(worst[0], 6)  # future-tense x2 + pitching + stacked
        self.assertEqual(len(worst), 2)

    def test_strip_draws_marks_from_findings(self):
        body, height = paper.strip(BAD, 1040, 2)
        self.assertGreater(height, 0)
        self.assertGreaterEqual(body.count('class="pi"'), BAD["metrics"]["interviewer_turns"])
        self.assertIn('class="pen"', body)
        self.assertEqual(body.count("<text") - 2, len(paper.worst_turns(BAD, 4)))  # 2 time labels + one note per circle
        self.assertTrue(story.credited_turns(GREAT))


class CardTests(unittest.TestCase):
    def test_card_is_full_size_valid_svg(self):
        svg = render_svg(BAD)
        self.assertTrue(
            svg.startswith('<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630"')
        )
        ET.fromstring(svg)  # well-formed
        self.assertIn("@font-face", svg)
        self.assertIn("Part of the PM tools family", svg)

    def test_card_escapes_and_truncates_hostile_names(self):
        r = json.loads(json.dumps(BAD))
        r["source"] = "<script>x</script>" + "a" * 300 + ".txt"
        r["participants"] = ['"><img src=x onerror=alert(1)>']
        svg = render_svg(r)
        ET.fromstring(svg)
        self.assertNotIn("<script>", svg)
        self.assertNotIn("<img", svg)
        self.assertIn("…", svg)


class HtmlTests(unittest.TestCase):
    def test_report_skeleton(self):
        page = render_html(BAD)
        self.assertIn("font-src data:", page)
        self.assertIn("<h1>Jordan pitched more than they listened</h1>", page)
        self.assertIn("Part of the PM tools family", page)
        self.assertIn("prefers-color-scheme:dark", page)
        self.assertEqual(page.count('class="strip '), 4)
        self.assertNotIn("<script", page)

    def test_every_turn_is_anchored(self):
        page = render_html(BAD)
        for i in range(len(BAD["turns"])):
            self.assertIn(f'id="t{i + 1}"', page)


class TerminalTests(unittest.TestCase):
    def test_fits_80_columns_and_leads_with_finding(self):
        for r in (BAD, GREAT):
            out = render_text(r, max_fixes=8)
            self.assertTrue(all(len(ln) <= 80 for ln in out.splitlines()), out)
            self.assertEqual(out.splitlines()[4], story.headline(r))

    def test_colour_only_when_asked(self):
        self.assertNotIn("\x1b[", render_text(BAD))
        coloured = render_text(BAD, color=True)
        self.assertIn("\x1b[1;38;2;215;38;30m3/100", coloured)
        self.assertEqual(re.sub(r"\x1b\[[0-9;]*m", "", coloured), render_text(BAD))


if __name__ == "__main__":
    unittest.main()
