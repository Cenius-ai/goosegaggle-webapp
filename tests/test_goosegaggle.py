"""Regression suite for GooseGaggle.

Every test drives the real CLI in a subprocess against a temporary state file,
so nothing here touches the keeper's own ~/.goosegaggle/state.json.

Run with:  python3 -m unittest discover -s tests     (or: pytest)
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
CLI = REPO_ROOT / "goosegaggle.py"


def iso(days_ago: int = 0) -> str:
    return (date.today() - timedelta(days=days_ago)).isoformat()


class CliTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.state_dir = self.tmp / "state"
        self.state_dir.mkdir()
        self.state = self.state_dir / "state.json"
        self.home = self.tmp / "home"
        self.home.mkdir()

    # -- helpers ---------------------------------------------------------
    def run_cli(self, *args: str, expect: int | None = 0, use_state_file: bool = True):
        env = dict(os.environ)
        env["HOME"] = str(self.home)
        env["NO_COLOR"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        if use_state_file:
            env["GOOSEGAGGLE_STATE"] = str(self.state)
        else:
            env.pop("GOOSEGAGGLE_STATE", None)
        proc = subprocess.run(
            [sys.executable, str(CLI), *args],
            cwd=str(REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
        )
        self.assertNotIn("Traceback", proc.stderr, proc.stderr)
        if expect is not None:
            self.assertEqual(
                proc.returncode,
                expect,
                "command {} exited {} (want {})\nstdout: {}\nstderr: {}".format(
                    " ".join(args), proc.returncode, expect, proc.stdout, proc.stderr
                ),
            )
        return proc

    def row_for(self, output: str, name: str) -> str:
        for line in output.splitlines():
            if re.match(r"^{}\s".format(re.escape(name)), line.strip()):
                return line.strip()
        self.fail("no row for {!r} in:\n{}".format(name, output))

    def eggs_for(self, output: str, name: str) -> int:
        row = self.row_for(output, name)
        match = re.match(r"^{}\s+(\d+)\b".format(re.escape(name)), row)
        assert match is not None, row
        return int(match.group(1))

    def conversions_for(self, output: str, name: str) -> float:
        row = self.row_for(output, name)
        numbers = re.findall(r"\d+\.\d+", row)
        self.assertEqual(len(numbers), 1, row)
        return float(numbers[0])

    def read_state(self) -> dict:
        return json.loads(self.state.read_text(encoding="utf-8"))


class RosterTests(CliTestCase):
    def test_empty_roster_message(self) -> None:
        proc = self.run_cli("hens", "list")
        self.assertEqual(proc.stdout.strip(), "No hens yet. Add one with: hens add <name>")

    def test_add_persists_between_runs(self) -> None:
        added = self.run_cli("hens", "add", "Henrietta")
        self.assertEqual(added.stdout.strip(), "Added Henrietta")
        listed = self.run_cli("hens", "list")
        self.assertEqual(self.eggs_for(listed.stdout, "Henrietta"), 0)
        self.assertIn("ok", self.row_for(listed.stdout, "Henrietta"))
        self.assertTrue(self.state.exists())

    def test_duplicate_name_rejected_case_insensitively(self) -> None:
        self.run_cli("hens", "add", "Henrietta")
        proc = self.run_cli("hens", "add", "HENRIETTA", expect=2)
        self.assertIn("already in the flock", proc.stderr)
        listed = self.run_cli("hens", "list")
        self.assertEqual(listed.stdout.count("Henrietta"), 1)

    def test_blank_name_rejected(self) -> None:
        proc = self.run_cli("hens", "add", "   ", expect=2)
        self.assertIn("hen name cannot be blank", proc.stderr)
        self.assertFalse(self.state.exists())

    def test_over_long_name_rejected(self) -> None:
        proc = self.run_cli("hens", "add", "x" * 41, expect=2)
        self.assertIn("40 characters", proc.stderr)
        self.run_cli("hens", "add", "y" * 40)

    def test_unknown_hens_subcommand_is_a_usage_error(self) -> None:
        proc = self.run_cli("hens", "bogus", expect=2)
        self.assertIn("invalid choice", proc.stderr)


class TallyTests(CliTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.run_cli("hens", "add", "Henrietta")

    def test_tally_defaults_to_one_egg_today(self) -> None:
        proc = self.run_cli("tally", "Henrietta")
        self.assertEqual(proc.stdout.strip(), "Henrietta: 1 egg on {}".format(iso()))
        listed = self.run_cli("hens", "list")
        self.assertEqual(self.eggs_for(listed.stdout, "Henrietta"), 1)

    def test_explicit_eggs_and_date_echo_and_fall_outside_window(self) -> None:
        proc = self.run_cli("tally", "Henrietta", "--eggs", "3", "--date", "2024-01-03")
        self.assertEqual(proc.stdout.strip(), "Henrietta: 3 eggs on 2024-01-03")
        listed = self.run_cli("hens", "list")
        self.assertEqual(self.eggs_for(listed.stdout, "Henrietta"), 0)

    def test_seven_day_window_excludes_older_eggs(self) -> None:
        self.run_cli("tally", "Henrietta", "--eggs", "2")
        self.run_cli("tally", "Henrietta", "--eggs", "1", "--date", iso(3))
        self.run_cli("tally", "Henrietta", "--eggs", "5", "--date", iso(10))
        listed = self.run_cli("hens", "list")
        self.assertEqual(self.eggs_for(listed.stdout, "Henrietta"), 3)

    def test_multiple_tallies_on_one_day_sum(self) -> None:
        self.run_cli("tally", "Henrietta", "--eggs", "2")
        self.run_cli("tally", "henrietta", "--eggs", "1")
        listed = self.run_cli("hens", "list")
        self.assertEqual(self.eggs_for(listed.stdout, "Henrietta"), 3)
        self.assertEqual(len(self.read_state()["tallies"]), 2)

    def test_unknown_hen_names_the_add_command(self) -> None:
        proc = self.run_cli("tally", "Gertrude", "--eggs", "2", expect=2)
        self.assertIn("hens add Gertrude", proc.stderr)
        self.assertEqual(self.read_state()["tallies"], [])

    def test_non_positive_eggs_rejected(self) -> None:
        for bad in ("0", "-2"):
            proc = self.run_cli("tally", "Henrietta", "--eggs", bad, expect=2)
            self.assertIn("whole number of at least 1", proc.stderr)
        self.assertEqual(self.read_state()["tallies"], [])

    def test_non_integer_eggs_rejected(self) -> None:
        proc = self.run_cli("tally", "Henrietta", "--eggs", "two", expect=2)
        self.assertIn("whole number of at least 1", proc.stderr)

    def test_unparseable_date_rejected(self) -> None:
        proc = self.run_cli("tally", "Henrietta", "--date", "2024-13-40", expect=2)
        self.assertIn("YYYY-MM-DD", proc.stderr)
        self.assertEqual(self.read_state()["tallies"], [])


class FlagTests(CliTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.run_cli("hens", "add", "Henrietta")
        self.run_cli("hens", "add", "Gertrude")

    def test_brood_on_with_start_date(self) -> None:
        proc = self.run_cli("flag", "Henrietta", "--brood", "on", "--start", "2024-01-05")
        self.assertEqual(proc.stdout.strip(), "Henrietta: brood from 2024-01-05, paused")
        hen = self.read_state()["hens"][0]
        self.assertTrue(hen["brood"])
        self.assertEqual(hen["brood_start"], "2024-01-05")
        listed = self.run_cli("hens", "list")
        row = self.row_for(listed.stdout, "Henrietta")
        self.assertIn("brood from 2024-01-05", row)
        self.assertEqual(self.eggs_for(listed.stdout, "Henrietta"), 0)

    def test_brood_on_without_start_leaves_start_null(self) -> None:
        proc = self.run_cli("flag", "Gertrude", "--brood", "on")
        self.assertEqual(proc.stdout.strip(), "Gertrude: brood on, paused")
        hen = self.read_state()["hens"][1]
        self.assertTrue(hen["brood"])
        self.assertIsNone(hen["brood_start"])

    def test_molt_flag_never_disturbs_recorded_eggs(self) -> None:
        self.run_cli("tally", "Henrietta", "--eggs", "2")
        self.run_cli("flag", "Henrietta", "--molt", "on")
        listed = self.run_cli("hens", "list")
        self.assertEqual(self.eggs_for(listed.stdout, "Henrietta"), 2)
        self.assertIn("molt on", self.row_for(listed.stdout, "Henrietta"))
        self.assertEqual(len(self.read_state()["tallies"]), 1)

    def test_turning_brood_off_clears_start_and_unpauses(self) -> None:
        self.run_cli("flag", "Henrietta", "--brood", "on", "--start", "2024-01-05")
        proc = self.run_cli("flag", "Henrietta", "--brood", "off")
        self.assertEqual(proc.stdout.strip(), "Henrietta: brood off, ok")
        hen = self.read_state()["hens"][0]
        self.assertFalse(hen["brood"])
        self.assertIsNone(hen["brood_start"])
        listed = self.run_cli("hens", "list")
        self.assertTrue(self.row_for(listed.stdout, "Henrietta").endswith(" ok"))

    def test_both_flags_in_one_call(self) -> None:
        proc = self.run_cli("flag", "Henrietta", "--brood", "on", "--molt", "on")
        self.assertEqual(proc.stdout.strip(), "Henrietta: brood on, molt on, paused")

    def test_bad_start_date_leaves_flags_unchanged(self) -> None:
        proc = self.run_cli("flag", "Henrietta", "--brood", "on", "--start", "2024-13-40", expect=2)
        self.assertIn("YYYY-MM-DD", proc.stderr)
        hen = self.read_state()["hens"][0]
        self.assertFalse(hen["brood"])
        self.assertIsNone(hen["brood_start"])

    def test_no_flag_switch_is_a_usage_error(self) -> None:
        proc = self.run_cli("flag", "Henrietta", expect=2)
        self.assertIn("--molt on|off --brood on|off [--start YYYY-MM-DD]", proc.stderr)
        self.assertFalse(self.read_state()["hens"][0]["brood"])

    def test_start_without_flag_turned_on_rejected(self) -> None:
        proc = self.run_cli("flag", "Henrietta", "--start", "2024-01-05", expect=2)
        self.assertIn("--start", proc.stderr)

    def test_unknown_hen_error_names_add_command(self) -> None:
        proc = self.run_cli("flag", "Pip", "--brood", "on", expect=2)
        self.assertIn("hens add Pip", proc.stderr)


class WeekTests(CliTestCase):
    WEEK = "2024-01-01"

    def setUp(self) -> None:
        super().setUp()
        self.run_cli("hens", "add", "Henrietta")
        self.run_cli("hens", "add", "Gertrude")
        self.run_cli("tally", "Henrietta", "--eggs", "5", "--date", "2024-01-02")
        self.run_cli("tally", "Gertrude", "--eggs", "3", "--date", "2024-01-04")

    def test_positional_flag_and_midweek_forms_are_identical(self) -> None:
        first = self.run_cli("week", self.WEEK)
        second = self.run_cli("week", "--week", self.WEEK)
        third = self.run_cli("week", "2024-01-03")
        self.assertEqual(first.stdout, second.stdout)
        self.assertEqual(first.stdout, third.stdout)
        self.assertIn("2024-01-01", first.stdout)
        self.assertIn("2024-01-07", first.stdout)

    def test_conversions_and_flock_total(self) -> None:
        proc = self.run_cli("week", self.WEEK, "--feed-grams", "500")
        self.assertEqual(self.eggs_for(proc.stdout, "Henrietta"), 5)
        self.assertEqual(self.eggs_for(proc.stdout, "Gertrude"), 3)
        self.assertEqual(self.eggs_for(proc.stdout, "FLOCK"), 8)
        self.assertAlmostEqual(self.conversions_for(proc.stdout, "Henrietta"), 2.0)
        self.assertAlmostEqual(self.conversions_for(proc.stdout, "Gertrude"), 1.2)
        self.assertAlmostEqual(self.conversions_for(proc.stdout, "FLOCK"), 1.6)
        self.assertNotIn("no feed logged", proc.stdout)

    def test_no_feed_logged_line_without_feed(self) -> None:
        proc = self.run_cli("week", self.WEEK)
        self.assertIn("no feed logged - conversion unavailable", proc.stdout)
        self.assertEqual(self.eggs_for(proc.stdout, "FLOCK"), 8)

    def test_zero_feed_grams_is_treated_as_no_feed(self) -> None:
        proc = self.run_cli("week", self.WEEK, "--feed-grams", "0")
        self.assertIn("no feed logged - conversion unavailable", proc.stdout)
        self.assertEqual(self.eggs_for(proc.stdout, "FLOCK"), 8)

    def test_paused_hen_keeps_her_eggs_in_every_total(self) -> None:
        self.run_cli("flag", "Henrietta", "--molt", "on")
        proc = self.run_cli("week", self.WEEK, "--feed-grams", "500")
        henrietta = self.row_for(proc.stdout, "Henrietta")
        self.assertEqual(self.eggs_for(proc.stdout, "Henrietta"), 5)
        self.assertIn("paused", henrietta)
        self.assertEqual(self.eggs_for(proc.stdout, "FLOCK"), 8)

    def test_empty_week_reports_zero_and_the_no_feed_line(self) -> None:
        self.run_cli("week", "2024-06-03")  # a week with no tallies and no feed
        proc = self.run_cli("week", "2024-06-03")
        self.assertIn("no eggs recorded for the week", proc.stdout)
        self.assertIn("no feed logged - conversion unavailable", proc.stdout)
        self.assertEqual(self.eggs_for(proc.stdout, "FLOCK"), 0)

    def test_positional_and_flag_disagreeing_is_an_error(self) -> None:
        proc = self.run_cli("week", "2024-01-01", "--week", "2024-02-01", expect=2)
        self.assertIn("different weeks", proc.stderr)

    def test_unparseable_week_date_is_an_error(self) -> None:
        proc = self.run_cli("week", "not-a-date", expect=2)
        self.assertIn("YYYY-MM-DD", proc.stderr)

    def test_negative_feed_grams_rejected(self) -> None:
        proc = self.run_cli("week", self.WEEK, "--feed-grams", "-5", expect=2)
        self.assertIn("at least 0", proc.stderr)


class StateFileTests(CliTestCase):
    def test_corrupt_state_exits_two_and_is_left_untouched(self) -> None:
        self.state.write_text("{not json at all", encoding="utf-8")
        before = self.state.read_bytes()
        proc = self.run_cli("hens", "list", expect=2)
        self.assertIn(str(self.state), proc.stderr)
        self.assertIn("not valid JSON", proc.stderr)
        self.assertEqual(self.state.read_bytes(), before)

    def test_structural_damage_is_reported_as_malformed(self) -> None:
        self.state.write_text(json.dumps({"hens": "nope"}), encoding="utf-8")
        proc = self.run_cli("hens", "list", expect=2)
        self.assertIn("malformed", proc.stderr)

    def test_atomic_write_leaves_no_temp_files(self) -> None:
        self.run_cli("hens", "add", "Henrietta")
        self.run_cli("tally", "Henrietta")
        leftovers = sorted(path.name for path in self.state_dir.iterdir() if path.name != "state.json")
        self.assertEqual(leftovers, [])
        self.assertTrue(self.state.exists())

    def test_default_state_path_uses_home(self) -> None:
        self.run_cli("hens", "add", "Henrietta", use_state_file=False)
        self.assertTrue((self.home / ".goosegaggle" / "state.json").exists())


class HelpTests(CliTestCase):
    def test_root_help_lists_every_command_with_a_description(self) -> None:
        proc = self.run_cli("--help")
        for command in ("hens", "tally", "flag", "week"):
            self.assertIn(command, proc.stdout)
        self.assertIn("register a hen", proc.stdout)
        self.assertIn("weekly per-hen and flock feed-conversion report", proc.stdout)

    def test_week_help_shows_both_forms_the_flag_and_an_example(self) -> None:
        proc = self.run_cli("week", "--help")
        self.assertIn("WEEK_START", proc.stdout)
        self.assertIn("--week", proc.stdout)
        self.assertIn("--feed-grams", proc.stdout)
        self.assertIn("goosegaggle week 2024-03-04", proc.stdout)

    def test_version_flag(self) -> None:
        proc = self.run_cli("--version")
        self.assertIn("GooseGaggle 1.0.0", proc.stdout)

    def test_unknown_command_exits_two_and_names_the_commands(self) -> None:
        proc = self.run_cli("bogus", expect=2)
        for command in ("hens", "tally", "flag", "week"):
            self.assertIn(command, proc.stderr)


if __name__ == "__main__":
    unittest.main()
