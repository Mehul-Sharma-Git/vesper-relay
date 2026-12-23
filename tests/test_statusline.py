"""P5-T11: plan readings without pasting. The status-line hook turns Claude Code's own rate limits into
usage-ledger readings, keeps an existing status line working, and the reserve guard reads the newest."""
import json
import os
import shlex
import stat
import subprocess
import sys
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import stand_in  # noqa: F401  (test-only confirmer for protected actions, P2-T2)
import test_planning_writers
import test_setup_doctor

from builder import statusline, usage
from builder.brains import ADAPTERS, Brain
from builder.contracts import BuilderError
from builder.pause import wait_for

NOW = datetime(2026, 12, 23, 8, 0, tzinfo=UTC)
SESSION_RESET = NOW + timedelta(hours=3)
WEEK_RESET = NOW + timedelta(days=2)
SCRIPT = ROOT / "builder" / "statusline.py"


def status(session=23.5, week=41.2, session_reset=SESSION_RESET, week_reset=WEEK_RESET, **extra):
    """Claude Code's status-line input (code.claude.com/docs/en/statusline, read 23 Dec 2026)."""
    limits = {}
    if session is not None:
        limits["five_hour"] = {"used_percentage": session, "resets_at": int(session_reset.timestamp())}
    if week is not None:
        limits["seven_day"] = {"used_percentage": week, "resets_at": int(week_reset.timestamp())}
    return {"session_id": "secret-session", "cwd": "/private/project", "model": {"display_name": "Opus"},
            "cost": {"total_cost_usd": 1.5}, "rate_limits": limits, **extra}


class HookBase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.ledger = self.root / "state" / "usage.jsonl"

    def record(self, data, now=NOW):
        text = data if isinstance(data, (str, bytes)) else json.dumps(data)
        return statusline.record(text, self.ledger, now=now)

    def rows(self):
        return usage.entries(self.ledger)


class RecordTests(HookBase):
    def test_one_status_line_input_becomes_one_reading_of_the_rate_limits_only(self):
        self.assertTrue(self.record(status(spend={"x": 1})))
        [row] = self.rows()
        self.assertEqual(row, {"kind": "reading", "account": "claude", "source": "statusline", "session": 23.5,
                               "week": 41.2, "at": NOW.isoformat(timespec="seconds"),
                               "resets": {"session": SESSION_RESET.isoformat(timespec="seconds"),
                                          "week": WEEK_RESET.isoformat(timespec="seconds")}})
        kept = self.ledger.read_text() + "".join(path.read_text() for path in self.ledger.parent.iterdir())
        for private in ("secret-session", "/private/project", "Opus"):
            self.assertNotIn(private, kept)
        self.assertEqual(stat.S_IMODE(self.ledger.stat().st_mode), 0o600)

    def test_input_without_rate_limits_records_nothing(self):
        without = status()
        del without["rate_limits"]
        for data in (without, {**status(), "rate_limits": None}, {**status(), "rate_limits": {}}, [], "", "{torn",
                     {**status(), "rate_limits": {"five_hour": {"used_percentage": "40"}}},
                     {**status(), "rate_limits": {"five_hour": {"used_percentage": True}}},
                     {**status(), "rate_limits": {"seven_day": {"used_percentage": 140}}},
                     {**status(), "rate_limits": {"spend_limit": {"used_percentage": 40}}}):
            with self.subTest(data=data):
                self.assertFalse(self.record(data))
        self.assertEqual(self.rows(), [])

    def test_at_most_one_reading_a_minute(self):
        self.assertTrue(self.record(status()))
        self.assertFalse(self.record(status(session=24), now=NOW + timedelta(seconds=59)))
        self.assertTrue(self.record(status(session=24), now=NOW + timedelta(seconds=60)))
        self.assertEqual([row["session"] for row in self.rows()], [23.5, 24])
        self.assertFalse(self.record(status(session=25), now=NOW + timedelta(seconds=90)))

    def test_figures_already_seen_are_never_a_newer_reading(self):
        # An idle session redraws the figures of its last answer: as of now they would hide every call since.
        self.record(status())
        for minutes in (2, 10, 59, 170):
            self.assertFalse(self.record(status(), now=NOW + timedelta(minutes=minutes)))
        self.assertEqual(len(self.rows()), 1)
        # Figures first seen inside the minute are recorded later as of when they were first seen.
        seen = NOW + timedelta(seconds=20)
        self.assertFalse(self.record(status(session=30), now=seen))
        # Any session's redraw gives the chance, and an older session's figures are still not the reading.
        self.assertTrue(self.record(status(session=25), now=NOW + timedelta(minutes=2)))
        self.assertEqual((self.rows()[-1]["session"], self.rows()[-1]["at"]), (30, seen.isoformat(timespec="seconds")))
        self.assertFalse(self.record(status(session=30), now=NOW + timedelta(minutes=45)))

    def test_a_figure_waiting_out_the_minute_survives_a_redraw_without_its_window(self):
        # Review round 3 of PR #142: a redraw with only the week dropped the waiting session figure.
        self.record(status(session=40, week=20))
        seen = NOW + timedelta(seconds=10)
        self.assertFalse(self.record(status(session=50, week=20), now=seen))
        self.assertTrue(self.record(status(session=None, week=20), now=NOW + timedelta(seconds=75)))
        last = usage.last_reading(self.rows(), "claude", "session")
        self.assertEqual((last["session"], last["at"]), (50, seen.isoformat(timespec="seconds")))
        self.assertFalse(self.record(status(session=50, week=20), now=NOW + timedelta(seconds=140)))

    def test_a_lower_week_never_blocks_the_sessions_readings(self):
        # Review round 3 of PR #142: a week lowered before its reset time (by the vendor, say) is not believed,
        # but the session's own figures still are.
        self.record(status(session=40, week=20))
        self.assertTrue(self.record(status(session=45, week=3), now=NOW + timedelta(minutes=5)))
        self.assertEqual(set(self.rows()[-1]["resets"]), {"session"})
        later = SESSION_RESET + timedelta(minutes=5)
        self.assertTrue(self.record(status(session=2, week=4, session_reset=later + timedelta(hours=5)), now=later))
        self.assertEqual(usage.last_reading(self.rows(), "claude", "session")["session"], 2)
        self.assertEqual(usage.last_reading(self.rows(), "claude", "week")["week"], 20)
        # The week is a reading again in its next window.
        after = WEEK_RESET + timedelta(minutes=5)
        self.assertTrue(self.record(status(session=None, week=1, week_reset=after + timedelta(days=7)), now=after))
        self.assertEqual(usage.last_reading(self.rows(), "claude", "week")["week"], 1)

    def test_figures_older_than_the_ledgers_newest_reading_of_the_window_are_not_recorded(self):
        at = lambda minutes: (NOW + timedelta(minutes=minutes)).isoformat(timespec="seconds")
        for name, row in (
                ("a limit hit", {"session": 100, "week": 41, "source": "limit", "limit": "session",
                                 "resets_at": SESSION_RESET.isoformat()}),
                ("a hit with no reset", {"session": 100, "week": 41, "source": "limit", "limit": "session",
                                         "resets_at": None}),
                ("the owner's reading", {"session": 60, "week": 41})):
            with self.subTest(name=name):
                self.ledger = self.root / name / "usage.jsonl"
                usage.append({"kind": "reading", "account": "claude", "at": at(0), **row}, self.ledger)
                self.assertFalse(self.record(status(session=55, week=None), now=NOW + timedelta(minutes=5)))
                self.assertEqual(len(self.rows()), 1)
                self.record(status(session=56, week=42), now=NOW + timedelta(minutes=6))  # its week is news
                self.assertEqual(usage.last_reading(self.rows(), "claude", "week")["week"], 42)
                self.assertEqual(usage.last_reading(self.rows(), "claude", "session")["session"], row["session"])
                # The next window's figures are a reading.
                later = SESSION_RESET + timedelta(minutes=10)
                self.assertTrue(self.record(status(session=3, week=42, session_reset=later + timedelta(hours=5)),
                                            now=later))

    def test_an_idle_sessions_older_figures_are_not_a_reading(self):
        # Each Claude Code session shows the figures of its own last answer; an idle one can redraw later.
        self.record(status(session=60, week=50))
        self.assertFalse(self.record(status(session=30, week=48), now=NOW + timedelta(minutes=5)))
        older_window = status(session=95, week=50, session_reset=NOW + timedelta(minutes=30))
        self.assertFalse(self.record(older_window, now=NOW + timedelta(minutes=5)))
        # A new window starts from a lower figure: that is a reading.
        later = SESSION_RESET + timedelta(minutes=5)
        self.assertTrue(self.record(status(session=2, week=51, session_reset=later + timedelta(hours=5)), now=later))

    def test_a_window_already_reset_or_absent_is_not_read(self):
        self.record(status(session=70, week=40))
        later = SESSION_RESET + timedelta(minutes=1)
        self.assertTrue(self.record(status(session=70, week=42), now=later))  # the session window has passed
        row = self.rows()[-1]
        self.assertEqual(set(row["resets"]), {"week"})
        self.assertEqual(usage.last_reading(self.rows(), "claude", "session")["at"], NOW.isoformat(timespec="seconds"))
        self.assertEqual(usage.last_reading(self.rows(), "claude", "week")["week"], 42)


class ScriptTests(HookBase):
    """The hook as Claude Code runs it: a command in a shell with the JSON on stdin."""

    def hook(self, data, previous=None):
        command = statusline.command(self.ledger, previous)
        return subprocess.run(["/bin/sh", "-c", command], input=json.dumps(data).encode(), capture_output=True,
                              check=False, cwd=self.root)

    def live(self):
        now = datetime.now(UTC)
        return status(session_reset=now + timedelta(hours=1), week_reset=now + timedelta(days=1))

    def test_the_script_records_and_prints_nothing_of_its_own(self):
        result = self.hook(self.live())
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b"", b""))
        self.assertEqual(len(self.rows()), 1)

    def test_an_existing_status_line_gets_the_same_input_and_its_output_passes_through(self):
        previous = "cat > seen.json; printf 'it'\"'\"'s mine\\nsecond row'; echo oops >&2; exit 3"
        data = self.live()
        result = self.hook(data, previous)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (3, b"it's mine\nsecond row", b"oops\n"))
        self.assertEqual(json.loads((self.root / "seen.json").read_text()), data)
        self.assertEqual(len(self.rows()), 1)

    def test_a_broken_ledger_never_breaks_the_status_line(self):
        self.ledger.parent.write_text("a file where the state folder should be")
        result = self.hook(self.live(), "echo mine")
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b"mine\n", b""))
        self.assertEqual(self.hook("no json here", "echo mine").stdout, b"mine\n")


class InstallTests(HookBase):
    def setUp(self):
        super().setUp()
        self.settings = self.root / "claude" / "settings.json"
        self.settings.parent.mkdir()

    def write(self, data):
        self.settings.write_text(data if isinstance(data, str) else json.dumps(data))

    def test_a_first_status_line_is_added_beside_the_other_settings(self):
        self.write({"model": "opus", "hooks": {"Stop": []}})
        plan = statusline.plan_install(self.settings, self.ledger)
        self.assertIsNone(plan["previous"])
        self.assertFalse(plan["installed"])
        self.assertEqual(json.loads(self.settings.read_text()), {"model": "opus", "hooks": {"Stop": []}})  # not yet
        statusline.install(plan)
        data = json.loads(self.settings.read_text())
        self.assertEqual(list(data), ["model", "hooks", "statusLine"])
        self.assertEqual(data["statusLine"]["type"], "command")
        self.assertIn(str(SCRIPT), shlex.split(data["statusLine"]["command"]))
        self.assertTrue(statusline.plan_install(self.settings, self.ledger)["installed"])

    def test_an_existing_status_line_is_wrapped_with_its_other_fields_kept(self):
        mine = {"type": "command", "command": "~/.claude/it's mine.sh --x", "padding": 2}
        self.write({"statusLine": mine})
        plan = statusline.plan_install(self.settings, self.ledger)
        self.assertEqual(plan["previous"], mine["command"])
        statusline.install(plan)
        data = json.loads(self.settings.read_text())
        self.assertEqual(data["statusLine"]["padding"], 2)
        self.assertEqual(shlex.split(data["statusLine"]["command"])[-1], mine["command"])
        self.assertEqual(json.loads(Path(plan["backup"]).read_text()), {"statusLine": mine})
        # Installing again never wraps the hook in itself, and a moved checkout keeps the command.
        self.assertTrue(statusline.plan_install(self.settings, self.ledger)["installed"])
        moved = statusline.plan_install(self.settings, self.root / "elsewhere" / "usage.jsonl")
        self.assertFalse(moved["installed"])
        self.assertEqual(moved["previous"], mine["command"])

    def test_a_linked_settings_file_stays_a_link(self):
        real = self.root / "dotfiles.json"
        real.write_text("{}")
        self.settings.symlink_to(real)
        statusline.install(statusline.plan_install(self.settings, self.ledger))
        self.assertTrue(self.settings.is_symlink())
        self.assertIn("statusLine", json.loads(real.read_text()))

    def test_settings_vesper_cannot_read_are_never_touched(self):
        for text in ("{not json", "[]", '{"statusLine": "text"}', '{"statusLine": {"type": "static", "text": "x"}}'):
            with self.subTest(text=text):
                self.write(text)
                with self.assertRaises(BuilderError):
                    statusline.plan_install(self.settings, self.ledger)
                self.assertEqual(self.settings.read_text(), text)

    def test_settings_changed_after_the_question_are_not_overwritten(self):
        self.write({"model": "opus"})
        plan = statusline.plan_install(self.settings, self.ledger)
        self.write({"model": "sonnet"})
        with self.assertRaisesRegex(BuilderError, "changed"):
            statusline.install(plan)
        self.assertEqual(json.loads(self.settings.read_text()), {"model": "sonnet"})


class WizardHookTests(test_setup_doctor.Machine):
    """`vesper setup` offers the hook, shows an existing status line, and installs only on a yes."""

    def setUp(self):
        super().setUp()
        self.docker()
        self.cli("claude-code")
        self.secret_file(CLAUDE_CODE_OAUTH_TOKEN="sk-old")
        self.settings = self.home / ".claude" / "settings.json"
        self.settings.parent.mkdir()

    def wizard(self, *answers):
        test_setup_doctor.WizardTests.wizard(self, "", "", "", "", *answers)
        return "\n".join(self.said)

    def test_it_is_offered_and_not_installed_without_a_yes(self):
        self.settings.write_text("{}")
        self.wizard("")
        self.assertIn("status line", self.prompts[-1])
        self.assertIn(str(self.settings), "\n".join(self.said + self.prompts))
        self.assertEqual(self.settings.read_text(), "{}")

    def test_a_yes_installs_it_for_vespers_own_ledger_and_shows_the_kept_command(self):
        self.settings.write_text(json.dumps({"statusLine": {"type": "command", "command": "my-line --fancy"}}))
        said = self.wizard("y")
        self.assertIn("my-line --fancy", said)
        command = shlex.split(json.loads(self.settings.read_text())["statusLine"]["command"])
        self.assertIn(str((self.root / "state").resolve() / "usage.jsonl"), command)
        self.assertEqual(command[-1], "my-line --fancy")
        # Setup again: already installed, so nothing is asked.
        test_setup_doctor.WizardTests.wizard(self, "", "", "", "", "")
        self.assertIn("already", "\n".join(self.said))

    def test_the_config_folder_claude_code_uses_is_the_one_offered(self):
        other = self.home / "other-claude"
        other.mkdir()
        self.env["CLAUDE_CONFIG_DIR"] = str(other)
        self.wizard("y")
        self.assertTrue((other / "settings.json").is_file())
        self.assertFalse(self.settings.exists())

    def test_unreadable_settings_are_reported_and_setup_goes_on(self):
        self.settings.write_text("{not json")
        self.assertIn(str(self.settings), self.wizard())
        self.assertTrue(self.config.is_file())


class GuardTests(unittest.TestCase):
    """The guard uses the newest reading, whichever way it came."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        test_planning_writers.own_state(self)
        test_planning_writers.crowded_ledger(session=72.0)  # one more call would cross a 25 % reserve
        self.brain = Brain("strong", ADAPTERS["claude-code"])
        self.now = datetime.now(UTC)

    def reading(self, session, week=30.0, ago=0, reset=timedelta(hours=2)):
        at = self.now - timedelta(minutes=ago)
        return usage.append({"kind": "reading", "account": "claude", "source": "statusline", "session": session,
                             "week": week, "at": at.isoformat(timespec="seconds"),
                             "resets": {"session": (self.now + reset).isoformat(timespec="seconds"),
                                        "week": (self.now + timedelta(days=3)).isoformat(timespec="seconds")}})

    def check(self, now=None):
        return usage.check_calls("draft-design", "draft-design", [("worker", self.brain, 1)], usage.entries(),
                                 reserve=25, now=now or self.now)[0]

    def test_a_newer_hook_reading_replaces_a_pasted_one_and_the_other_way_round(self):
        self.assertIsNotNone(self.check())
        self.reading(10.0)
        self.assertIsNone(self.check())
        with mock.patch.object(usage, "now", return_value=(self.now + timedelta(seconds=5)).isoformat()):
            usage.record_reading("claude", 74, 30)
        self.assertIsNotNone(self.check(self.now + timedelta(seconds=10)))

    def test_the_pause_names_the_reset_time_claude_code_gave(self):
        reset = timedelta(hours=2)
        self.reading(74.0, reset=reset)
        self.assertEqual(datetime.fromisoformat(self.check()["resets_at"]),
                         (self.now + reset).replace(second=0, microsecond=0))

    def test_a_hook_reading_counts_from_zero_once_its_window_has_reset(self):
        self.reading(74.0, reset=timedelta(minutes=30))
        self.assertIsNotNone(self.check())
        self.assertIsNone(self.check(self.now + timedelta(minutes=31)))

    def test_a_rounded_owner_reading_after_the_hooks_is_no_reset(self):
        # Review round 1 of PR #142: 60.5 then a typed 60 read as a new window, which hid the calls of the real one.
        def when(minutes):
            return (self.now + timedelta(minutes=minutes)).isoformat(timespec="seconds")
        rows = [row for row in usage.entries() if row.get("mark") or row["kind"] == "call"]
        rows.append({"kind": "reading", "account": "claude", "source": "statusline", "session": 60.5, "week": 30,
                     "at": when(1), "resets": {"session": when(120), "week": when(4000)}})
        rows.append({"kind": "reading", "account": "claude", "session": 60, "week": 30, "at": when(2)})
        self.assertEqual(usage.next_reset(rows, "claude", "session", self.now + timedelta(minutes=3)),
                         datetime.fromisoformat(when(120)))
        rows += [{"kind": "call", "run": "r", "job": "J", "role": "backend", "account": "claude", "model": None,
                  "start": when(125 + 14 * number), "end": when(130 + 14 * number), "tokens": 13000}
                 for number in range(11)]
        pause = usage.check_calls("J", "J", [("worker", self.brain, 1)], rows, reserve=25,
                                  now=self.now + timedelta(minutes=304))[0]
        self.assertIsNotNone(pause)
        self.assertEqual(pause["last_reading"], 0)

    def test_a_hits_guessed_reset_is_never_lent_to_the_owners_reading(self):
        # Review round 2 of PR #142: a hit with no time keeps the guard's guess (16:00); the window really reset
        # at 14:10. The owner's 5 % at 14:30 is of the new window, and the call after it counts past 16:00.
        def when(hour, minute=0):
            return datetime(2026, 12, 22, hour, minute, tzinfo=UTC)

        def reading(at, session, **more):
            return {"kind": "reading", "account": "claude", "session": session, "week": 30, "at": at.isoformat(), **more}
        rows = [{**row, "at": (datetime.fromisoformat(row["at"]) - timedelta(days=3)).isoformat()} if "at" in row else
                {**row, **{key: (datetime.fromisoformat(row[key]) - timedelta(days=3)).isoformat()
                           for key in ("start", "end")}} for row in usage.entries() if row.get("mark") or "start" in row]
        rows += [reading(when(2), 50), reading(when(6), 5),
                 reading(when(11, 2), 100, source="limit", limit="session", resets_at=when(16).isoformat()),
                 reading(when(14, 30), 5),
                 {"kind": "call", "run": "r", "job": "J", "role": "backend", "account": "claude", "model": None,
                  "start": when(14, 40).isoformat(), "end": when(15, 50).isoformat(), "tokens": 150000}]
        for now in (when(15, 55), when(16, 5)):
            with self.subTest(now=now):
                pause = usage.check_calls("J", "J", [("worker", self.brain, 1)], rows, reserve=25, now=now)[0]
                self.assertIsNotNone(pause)
                self.assertEqual(pause["last_reading"], 5)

    def test_a_full_figure_after_a_hit_gives_the_real_reset(self):
        hit = {"kind": "reading", "account": "claude", "source": "limit", "limit": "session", "session": 100,
               "week": 30, "at": self.now.isoformat(timespec="seconds")}
        for resets_at in (None, (self.now + timedelta(hours=4)).isoformat()):
            with self.subTest(resets_at=resets_at):
                ledger = Path(tempfile.mkdtemp(dir=self.temp.name)) / "usage.jsonl"
                usage.append({**hit, "resets_at": resets_at}, ledger)
                real = (self.now + timedelta(hours=1)).replace(microsecond=0)
                week = self.now + timedelta(days=2)
                later = self.now + timedelta(minutes=3)
                self.assertTrue(statusline.record(json.dumps(status(100, 30, real, week)), ledger, now=later))
                self.assertEqual(usage.next_reset(usage.entries(ledger), "claude", "session", later), real)

    def test_a_call_still_running_at_the_reading_is_counted(self):
        # The hook reads while Vesper works; a call that ends after the reading used more since.
        self.reading(68.0, ago=1)  # 68 + 5 for the next call is under 75
        self.assertIsNone(self.check())
        usage.append({"kind": "call", "run": "r", "job": "J", "role": "backend", "brain": "strong",
                      "adapter": "claude-code", "account": "claude", "model": None, "effort": None,
                      "start": (self.now - timedelta(minutes=5)).isoformat(timespec="seconds"),
                      "end": self.now.isoformat(timespec="seconds"), "tokens": 10000})
        self.assertIsNotNone(self.check())

    def test_hook_readings_never_split_or_make_a_marked_pair(self):
        before = usage.calibrate(usage.entries())
        rows = usage.entries()
        first = next(row for row in rows if row.get("mark") == "before")
        middle = (datetime.fromisoformat(first["at"]) + timedelta(minutes=3)).isoformat(timespec="seconds")
        rows.append({**self.reading(9.0), "at": middle})
        self.assertEqual(usage.calibrate(rows), before)

    def test_waiting_for_an_unknown_reset_uses_the_time_a_full_hook_reading_gives(self):
        pause = {"account": "claude", "limit": "session", "at": self.now.isoformat(), "resets_at": None}
        clock = [self.now]

        def sleep(seconds):
            if len(slept) == 0:
                self.reading(100.0, ago=-1, reset=timedelta(hours=1))
            slept.append(seconds)
            clock[0] += timedelta(seconds=seconds)
        slept = []
        until = wait_for(pause, clock=lambda: clock[0], sleep=sleep)
        self.assertGreaterEqual(until, self.now + timedelta(hours=1))


class WindowsTests(unittest.TestCase):
    """The plan sheet's estimate as five-hour windows and days at the owner's reserve."""

    def schedule(self, session, week, seconds=None, reserve=25):
        accounts = {"claude": {"calibrated": True, "session": session, "week": week}}
        return usage.schedule(accounts, reserve, seconds)

    def test_windows_and_days_at_the_reserve(self):
        # 450 % of a session at 75 % usable a window is six windows: at 4 a day around the clock, at 2 by day.
        self.assertEqual(self.schedule([400, 450], [20, 30]), {"windows": [6, 6], "days": [2, 3], "uncalibrated": []})
        self.assertEqual(self.schedule([10, 60], [1, 5])["windows"], [1, 1])
        self.assertEqual(self.schedule([10, 60], [1, 5])["days"], [1, 1])

    def test_a_plan_past_one_weeks_allowance_spans_the_weekly_reset(self):
        self.assertEqual(self.schedule([100, 200], [40, 160])["days"], [1, 15])

    def test_long_wall_time_needs_its_windows_too(self):
        self.assertEqual(self.schedule([1, 2], [1, 1], seconds=[3600, 11 * 3600])["windows"], [1, 3])

    def test_nothing_calibrated_gives_no_schedule(self):
        self.assertIsNone(usage.schedule({"claude": {"calibrated": False}}, 25, None))
        found = usage.schedule({"claude": {"calibrated": True, "session": [1, 2], "week": [1, 1]},
                                "chatgpt": {"calibrated": False}}, 25, None)
        self.assertEqual(found["uncalibrated"], ["chatgpt"])

    def test_the_estimate_says_it_in_words(self):
        text = usage.schedule_text({"windows": [6, 6], "days": [2, 3], "uncalibrated": []}, 25)
        self.assertIn("about 6 five-hour windows over 2 to 3 days", text)
        self.assertIn("25%", text)
        text = usage.schedule_text({"windows": [1, 1], "days": [1, 1], "uncalibrated": ["chatgpt"]}, 25)
        self.assertIn("about 1 five-hour window within a day", text)
        self.assertIn("chatgpt", text)


if __name__ == "__main__":
    os.environ.setdefault("VESPER_NOTIFY", "off")
    unittest.main()
