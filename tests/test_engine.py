"""Tests for the deterministic engine, rules, parsers, renderers and CLI."""

from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from momtest_lint import llm  # noqa: E402
from momtest_lint.cli import main  # noqa: E402
from momtest_lint.engine import InterviewerError, analyze, identify_interviewer  # noqa: E402
from momtest_lint.parser import TranscriptError, detect_format, parse_text  # noqa: E402
from momtest_lint.redact import redact_text, redact_transcript  # noqa: E402
from momtest_lint.render.badge import badge_url  # noqa: E402
from momtest_lint.render.html import render_html  # noqa: E402
from momtest_lint.render.markdown import render_markdown  # noqa: E402
from momtest_lint.render.sarif import render_sarif  # noqa: E402
from momtest_lint.render.svg import render_svg  # noqa: E402

DATA = ROOT / "src" / "momtest_lint" / "data" / "examples"


def run(text: str, interviewer: list[str] | None = None, **cfg) -> dict:
    return analyze(parse_text(text), interviewer=interviewer, config=cfg or None)


def count(result: dict, rule_id: str) -> int:
    return sum(1 for f in result["findings"] if f["rule_id"] == rule_id)


def cli(*argv: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


class ParserTests(unittest.TestCase):
    def test_txt_name_colon_and_merge(self):
        t = parse_text("Interviewer: Hi.\nInterviewer: How are you?\nAna: Fine.\ncontinued line\n")
        self.assertEqual([x.speaker for x in t.turns], ["Interviewer", "Ana"])
        self.assertEqual(t.turns[0].text, "Hi. How are you?")
        self.assertEqual(t.turns[1].text, "Fine. continued line")

    def test_txt_timestamps_and_speaker_numbers(self):
        t = parse_text("[00:01:02] Speaker 1: What happened?\n00:05 Speaker 2: It broke.\n")
        self.assertEqual([x.speaker for x in t.turns], ["Speaker 1", "Speaker 2"])
        self.assertEqual(t.turns[0].start, 62.0)

    def test_txt_otter_header_style(self):
        t = parse_text("Speaker 1  0:03\nWhat did you do last time?\n\nSpeaker 2  0:09\nI used a spreadsheet.\n")
        self.assertEqual([x.speaker for x in t.turns], ["Speaker 1", "Speaker 2"])
        self.assertIn("spreadsheet", t.turns[1].text)

    def test_prose_with_colon_is_not_a_speaker(self):
        t = parse_text("Ana: Here is the thing.\nHere is the thing: it broke.\n")
        self.assertEqual(len(t.turns), 1)

    def test_vtt_voice_tags(self):
        vtt = "WEBVTT\n\n00:00:01.000 --> 00:00:03.000\n<v Sam>Why?</v>\n\n00:00:03.500 --> 00:00:05.000\n<v Lee>Because.\n"
        t = parse_text(vtt, "a.vtt")
        self.assertEqual(t.fmt, "vtt")
        self.assertEqual([(x.speaker, x.text) for x in t.turns], [("Sam", "Why?"), ("Lee", "Because.")])

    def test_srt_inline_names(self):
        srt = "1\n00:00:01,000 --> 00:00:02,000\nInterviewer: Why?\n\n2\n00:00:02,500 --> 00:00:04,000\n[Dana] Because.\n"
        t = parse_text(srt, "a.srt")
        self.assertEqual(detect_format(srt, "a.srt"), "srt")
        self.assertEqual([x.speaker for x in t.turns], ["Interviewer", "Dana"])

    def test_no_turns_raises(self):
        with self.assertRaises(TranscriptError):
            parse_text("just some prose with no labels")


class InterviewerTests(unittest.TestCase):
    def test_flag_wins(self):
        t = parse_text("A: What? Why?\nB: Hmm, how?\n")
        self.assertEqual(identify_interviewer(t, ["b"])[0], ["B"])

    def test_role_label(self):
        t = parse_text("Ana: What? Why? How?\nModerator: Okay.\n")
        self.assertEqual(identify_interviewer(t), (["Moderator"], "label"))

    def test_most_questions_heuristic(self):
        t = parse_text("Ana: Fine thanks.\nBo: What happened? Why?\nAna: It broke.\n")
        self.assertEqual(identify_interviewer(t), (["Bo"], "most-questions"))

    def test_unknown_interviewer_errors(self):
        with self.assertRaises(InterviewerError):
            identify_interviewer(parse_text("A: hi\nB: yo\n"), ["Zed"])


class RuleTests(unittest.TestCase):
    def test_leading(self):
        r = run("Interviewer: Don't you find invoicing frustrating?\nP: Sure, I guess so I think.\n")
        self.assertEqual(count(r, "ML001"), 1)

    def test_tag_question_is_leading(self):
        r = run("Interviewer: Scheduling is painful, right?\nP: Yes.\n")
        self.assertEqual(count(r, "ML001"), 1)

    def test_future_tense(self):
        r = run("Interviewer: Would you pay for this? If we built it, will you use it?\nP: Maybe.\n")
        self.assertGreaterEqual(count(r, "ML002"), 2)

    def test_polite_would_you_is_not_future(self):
        r = run("Interviewer: Would you walk me through it?\nP: Sure.\n")
        self.assertEqual(count(r, "ML002"), 0)
        self.assertEqual(count(r, "GB002"), 1)

    def test_pitching_once_per_turn(self):
        r = run("Interviewer: We're building an app. Our app lets you sync. It automatically schedules.\nP: Ok.\n")
        self.assertEqual(count(r, "ML003"), 1)

    def test_compliment_beats_closed(self):
        r = run("Interviewer: Do you like the idea?\nP: Sure.\n")
        self.assertEqual(count(r, "ML004"), 1)
        self.assertEqual(count(r, "ML005"), 0)

    def test_closed_question(self):
        r = run("Interviewer: Do you use spreadsheets for this?\nP: Yes.\n")
        self.assertEqual(count(r, "ML005"), 1)
        f = next(f for f in r["findings"] if f["rule_id"] == "ML005")
        self.assertIn("How do you use spreadsheets", f["suggestion"])

    def test_closed_yields_to_good_probe(self):
        r = run("Interviewer: Have you looked for other tools?\nP: Yes, two.\n")
        self.assertEqual(count(r, "ML005"), 0)
        self.assertEqual(count(r, "GB004"), 1)

    def test_stacked(self):
        r = run("Interviewer: What tools do you use? How often? Who pays?\nP: Excel.\n")
        self.assertEqual(count(r, "ML007"), 1)

    def test_missed_follow_up(self):
        r = run(
            "Interviewer: What happened?\nP: It was a nightmare, I spent four hours redoing the report.\n"
            "Interviewer: Okay. What industry are you in?\nP: Retail.\n"
        )
        self.assertEqual(count(r, "ML008"), 1)

    def test_follow_up_credited_not_missed(self):
        r = run(
            "Interviewer: What happened?\nP: It was a nightmare, I spent four hours redoing the report.\n"
            "Interviewer: Why was it a nightmare?\nP: The data was wrong.\n"
        )
        self.assertEqual(count(r, "ML008"), 0)
        self.assertEqual(count(r, "GB003"), 1)

    def test_talk_ratio_penalty_scales(self):
        quiet = run("Interviewer: Why?\nP: " + "word " * 80 + "\n")
        loud = run("Interviewer: " + "blah " * 80 + "why?\nP: ok fine.\n")
        pen = lambda r: next(x["penalty"] for x in r["rules"] if x["id"] == "ML006")  # noqa: E731
        self.assertEqual(pen(quiet), 0)
        self.assertEqual(pen(loud), 15)
        self.assertEqual(count(loud, "ML006"), 1)  # monologue highlighted


class ScoringTests(unittest.TestCase):
    def test_examples_rank_correctly_and_deterministically(self):
        scores = {}
        for name in ["bad_pitchy_interview.txt", "mediocre_interview.vtt", "great_momtest_interview.srt"]:
            text = (DATA / name).read_text(encoding="utf-8")
            a = analyze(parse_text(text, name))
            b = analyze(parse_text(text, name))
            self.assertEqual(a, b)
            scores[name] = a["score"]
        bad, mid, great = scores.values()
        self.assertLess(bad, 30)
        self.assertTrue(45 <= mid <= 80, mid)
        self.assertGreaterEqual(great, 90)

    def test_caps_and_bounds(self):
        text = "Interviewer: " + " ".join(["Don't you love it?"] * 20) + "\nP: yes.\n"
        r = run(text)
        lead = next(x for x in r["rules"] if x["id"] == "ML001")
        self.assertLessEqual(lead["penalty"], lead["cap"])
        self.assertTrue(0 <= r["score"] <= 100)

    def test_config_overrides_weights_and_disable(self):
        text = "Interviewer: Do you use Excel?\nP: Yes I do use it daily.\n"
        base = run(text)
        tuned = run(text, weights={"ML005": {"per_hit": 0}})
        off = run(text, disable=["ML005"])
        self.assertGreater(tuned["score"], base["score"])
        self.assertNotIn("ML005", [x["id"] for x in off["rules"]])

    def test_hook_fields(self):
        r = run("Interviewer: Would you use it? Isn't it obvious, right?\nP: Sure thing friend.\n")
        self.assertEqual(set(r["hook"]), {"leading_questions", "talk_ratio_pct", "future_tense_traps"})


class RedactTests(unittest.TestCase):
    def test_redact_text(self):
        out = redact_text("Mail ana@example.com or call (415) 555-0142 / +1 415 555 0142, ask Ana.", ["Ana"])
        self.assertNotIn("example.com", out)
        self.assertNotIn("555", out)
        self.assertNotIn("Ana", out)

    def test_redact_transcript_relabels(self):
        t = parse_text("Jordan Lee: Hi Maria, what happened?\nMaria Lopez: Jordan, it broke.\n")
        redact_transcript(t, ["Jordan Lee"])
        self.assertEqual([x.speaker for x in t.turns], ["Interviewer", "Participant 1"])
        self.assertNotIn("Maria", t.turns[0].text)
        self.assertNotIn("Jordan", t.turns[1].text)


class RenderTests(unittest.TestCase):
    EVIL = 'Interviewer: <script>alert(1)</script> "x" & do you like it?\nP: <img src=x onerror=alert(1)> fine thanks.\n'

    def test_html_is_escaped_and_has_csp(self):
        page = render_html(run(self.EVIL))
        self.assertIn("Content-Security-Policy", page)
        self.assertIn("default-src 'none'", page)
        self.assertNotIn("<script>", page)
        self.assertNotIn("<img src=x", page)
        self.assertIn("&lt;script&gt;", page)

    def test_svg_is_escaped(self):
        r = run(self.EVIL)
        r["source"] = "<b>evil</b>.txt"
        svg = render_svg(r)
        self.assertTrue(svg.startswith("<svg"))
        self.assertNotIn("<b>", svg)
        self.assertNotIn("<script", svg)

    def test_markdown_sarif_badge(self):
        r = run("Interviewer: Do you like it?\nP: Yes it is nice.\n")
        self.assertIn("Interviewer Score", render_markdown(r))
        sarif = json.loads(render_sarif(r))
        self.assertEqual(sarif["version"], "2.1.0")
        self.assertTrue(sarif["runs"][0]["results"])
        self.assertTrue(badge_url(r).startswith("https://img.shields.io/badge/Interviewer%20Score-"))


class LLMTests(unittest.TestCase):
    def test_llm_notes_never_change_score(self):
        r = run("Interviewer: Do you track overtime?\nP: Sometimes I do track it.\n")
        before = (r["score"], json.dumps(r["findings"]))
        reply = '{"labels":[{"turn":1,"question":"Do you track overtime?","label":"closed","why":"yes/no"}],"coaching":"Ask how.","habit":"Open"}'
        with mock.patch.object(llm, "call_model", return_value=reply):
            notes = llm.coach(r, "anthropic")
        self.assertFalse(notes["affects_score"])
        self.assertEqual(notes["labels"][0]["label"], "closed")
        self.assertEqual(before, (r["score"], json.dumps(r["findings"])))

    def test_parse_reply_rejects_unknown_labels(self):
        self.assertEqual(llm.parse_reply('{"labels":[{"turn":"x","label":"evil"}]}')["labels"][0]["label"], "neutral")

    def test_provider_detection_and_https_only(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(llm.detect_provider())
        with mock.patch.dict(os.environ, {"OPENAI_API_KEY": "x"}, clear=True):
            self.assertEqual(llm.detect_provider(), "openai")
        with self.assertRaises(llm.LLMError):
            llm._post("http://example.com/v1", {}, {})


class CLITests(unittest.TestCase):
    def test_demo_runs_without_key(self):
        code, out, _ = cli("--demo", "-q")
        self.assertEqual(code, 0)
        self.assertEqual(sum(1 for ln in out.splitlines() if ln.startswith("Interviewer Score  ")), 3)
        self.assertNotIn("\x1b[", out)  # no colour when not a TTY

    def test_fail_under_exit_code(self):
        bad = str(DATA / "bad_pitchy_interview.txt")
        self.assertEqual(cli(bad, "--fail-under", "50", "-q")[0], 1)
        self.assertEqual(cli(str(DATA / "great_momtest_interview.srt"), "--fail-under", "50", "-q")[0], 0)

    def test_json_and_out_dir(self):
        code, out, _ = cli(str(DATA / "mediocre_interview.vtt"), "-f", "json", "-q", "--interviewer", "Priya")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["interviewer"], ["Priya"])
        with tempfile.TemporaryDirectory() as d:
            cli(str(DATA / "mediocre_interview.vtt"), "--out-dir", d, "-q")
            names = sorted(p.name for p in Path(d).iterdir())
            self.assertIn("mediocre_interview.html", names)
            self.assertIn("mediocre_interview.svg", names)

    def test_missing_file_and_no_args(self):
        self.assertEqual(cli("does-not-exist.txt", "-q")[0], 2)
        self.assertEqual(cli()[0], 2)

    def test_llm_dry_run_sends_nothing(self):
        with mock.patch.object(llm, "call_model", side_effect=AssertionError("network!")):
            code, _, err = cli(str(DATA / "mediocre_interview.vtt"), "--llm-dry-run", "-f", "json")
        self.assertEqual(code, 0)
        self.assertIn("dry run, nothing sent", err)

    def test_examples_dir_matches_package_data(self):
        for p in DATA.iterdir():
            self.assertEqual(p.read_text(encoding="utf-8"), (ROOT / "examples" / p.name).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
