"""P4-T0: estimates the reserve guard can trust (P3-G finding 74).

Weighted tokens (cache reads at 0.1), the model that ran, rates per model with a fallback to
the whole account below CONFIDENT samples, the 80th percentile for the guard only, and a check
before every attempt."""
import json
import os
import statistics
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest import mock

import stand_in  # noqa: F401
import test_usage

from builder import usage
from builder.brains import ADAPTERS, Brain

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "usage-before-g4.jsonl"
CLAUDE = ADAPTERS["claude-code"]


def call(tokens=None, detail=None, model=None, minutes=1, role="backend", run="run-x"):
    return {"kind": "call", "run": run, "job": "J1", "role": role, "brain": "strong", "adapter": "claude-code",
            "account": "claude", "model": model, "effort": None, "start": test_usage.at(minutes),
            "end": test_usage.at(minutes + 1), "tokens": tokens, "token_detail": detail}


def history(rates, model, *, offset=0, size=10000):
    """One marked pair per rate (session % per 1k weighted tokens), each around a worker call and
    a reviewer call of `size` tokens, starting `offset` minutes after test_usage.START."""
    rows, session = [], 5.0
    for number, rate in enumerate(rates):
        clock, run = offset + 40 * number, f"{model}-{offset}-{number}"
        rows.append({"kind": "reading", "account": "claude", "session": session, "week": 20.0,
                     "at": test_usage.at(clock), "mark": "before", "run": run})
        rows.append(call(size, model=model, minutes=clock + 1, run=run))
        rows.append(call(size, model=model, minutes=clock + 3, role="reviewer", run=run))
        rise = rate * 2 * size / 1000
        rows.append({"kind": "reading", "account": "claude", "session": session + rise, "week": 20.0 + rise / 10,
                     "at": test_usage.at(clock + 10), "mark": "after", "run": run})
        session += rise
    return rows


def claude_reply(model_usage):
    return json.dumps({"type": "result", "result": "done",
                       "usage": {"input_tokens": 10, "cache_creation_input_tokens": 100,
                                 "cache_read_input_tokens": 1000, "output_tokens": 50},
                       "modelUsage": model_usage})


CONTRACT = {"title": "Pocket Todo", "delivery": "app", "requirements": [], "checks": [{"id": "G1", "script": "g.py"}],
            "jobs": [{"id": "J_API", "role": "backend", "paths": ["server.py"], "depends_on": [], "checks": ["G1"],
                      "max_attempts": 2},
                     {"id": "J_UI", "role": "frontend", "paths": ["app.js"], "depends_on": ["J_API"],
                      "checks": ["G1"], "max_attempts": 2}]}
FULL = {"team": {}, "planning": {"depth": "full"}}


class WeightedTokenTests(unittest.TestCase):
    def test_a_call_mostly_cache_reads_weighs_less_than_fresh_output_of_the_same_total(self):
        cached = call(10000, {"input_tokens": 500, "cache_read_input_tokens": 9000, "output_tokens": 500})
        fresh = call(10000, {"input_tokens": 500, "output_tokens": 9500})
        self.assertEqual(usage.weighted_tokens(cached), 500 + 900 + 500)
        self.assertEqual(usage.weighted_tokens(fresh), 10000)
        self.assertLess(usage.weighted_tokens(cached), usage.weighted_tokens(fresh))

    def test_cache_writes_count_in_full_and_a_call_without_detail_counts_its_tokens(self):
        self.assertEqual(usage.weighted_tokens(call(3000, {"cache_creation_input_tokens": 2000,
                                                          "output_tokens": 1000})), 3000)
        self.assertEqual(usage.weighted_tokens(call(4200)), 4200)
        self.assertIsNone(usage.weighted_tokens(call(None)))

    def test_calibration_uses_weighted_tokens_and_the_ledger_keeps_the_raw_counts(self):
        detail = {"input_tokens": 1000, "cache_read_input_tokens": 9000}
        rows = [{"kind": "reading", "account": "claude", "session": 10, "week": 1, "at": test_usage.at(0),
                 "mark": "before", "run": "r"},
                call(10000, detail, minutes=1, run="r"),
                {"kind": "reading", "account": "claude", "session": 11.9, "week": 1, "at": test_usage.at(5),
                 "mark": "after", "run": "r"}]
        sample, = usage.calibrate(rows)[("claude", None)]
        self.assertEqual(sample["tokens"], 1900)
        self.assertAlmostEqual(sample["session"], 1.0)
        self.assertEqual((rows[1]["tokens"], rows[1]["token_detail"]), (10000, detail))


    def test_a_window_that_weighs_nothing_is_no_sample(self):
        rows = [{"kind": "reading", "account": "claude", "session": 10, "week": 1, "at": test_usage.at(0),
                 "mark": "before", "run": "r"},
                call(3, {"cache_read_input_tokens": 3}, minutes=1, run="r"),
                {"kind": "reading", "account": "claude", "session": 11, "week": 1, "at": test_usage.at(5),
                 "mark": "after", "run": "r"}]
        self.assertEqual(usage.calibrate(rows), {})


class ReportedModelTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        patch = mock.patch.dict(os.environ, {"VESPER_STATE_DIR": temp.name})
        patch.start()
        self.addCleanup(patch.stop)
        self.folder = Path(temp.name)

    def note(self, brain, reply):
        from builder.brains import note_call
        log = self.folder / "worker.log"
        log.write_text(reply + "\n")
        note_call(brain, {"run": "r", "job": "J1", "role": "backend"}, usage.now(), None, log)
        return usage.entries()[-1]

    def test_a_claude_call_with_no_brain_model_is_logged_with_the_reported_model_and_calibrates_it(self):
        run = self.folder / "run"
        (run / "plan").mkdir(parents=True)
        usage.record_reading("claude", 10, 20, before=run)
        from builder.brains import note_call
        log = self.folder / "worker.log"
        log.write_text(claude_reply({"claude-sonnet-5-5": {"inputTokens": 10, "outputTokens": 50,
                                                           "cacheReadInputTokens": 1000,
                                                           "cacheCreationInputTokens": 100}}))
        note_call(Brain("strong", CLAUDE), {"run": str(run), "job": "J1", "role": "backend"}, usage.now(), None, log)
        usage.record_reading("claude", 11, 20, after=run)
        logged = next(row for row in usage.entries() if row["kind"] == "call")
        self.assertEqual(logged["model"], "claude-sonnet-5-5")
        self.assertEqual(logged["tokens"], 1160)  # the raw counts stay in the ledger
        calibration = usage.calibrate(usage.entries())
        sample, = calibration[("claude", "claude-sonnet-5-5")]
        self.assertEqual(sample["tokens"], 260)  # 10 + 100 + 50 + 1000 × 0.1

    def test_the_brains_own_model_wins_over_the_reported_one(self):
        logged = self.note(Brain("strong", CLAUDE, "opus"),
                           claude_reply({"claude-sonnet-5-5": {"inputTokens": 10, "outputTokens": 50}}))
        self.assertEqual(logged["model"], "opus")

    def test_two_models_in_model_usage_log_the_one_with_more_weighted_tokens(self):
        # The main model's raw count is larger, but most of it is cache reads.
        reply = claude_reply({"claude-opus-5-5": {"inputTokens": 1000, "outputTokens": 4000,
                                                  "cacheReadInputTokens": 600000, "cacheCreationInputTokens": 0},
                              "claude-haiku-5-5": {"inputTokens": 80000, "outputTokens": 2000,
                                                   "cacheReadInputTokens": 0, "cacheCreationInputTokens": 0}})
        self.assertEqual(CLAUDE.model(reply), "claude-haiku-5-5")
        self.assertEqual(self.note(Brain("strong", CLAUDE), reply)["model"], "claude-haiku-5-5")
        reply = claude_reply({"claude-opus-5-5": {"inputTokens": 1000, "outputTokens": 90000},
                              "claude-haiku-5-5": {"inputTokens": 80000, "outputTokens": 2000}})
        self.assertEqual(CLAUDE.model(reply), "claude-opus-5-5")

    def test_no_model_usage_logs_no_model(self):
        reply = json.dumps({"type": "result", "result": "done", "usage": {"input_tokens": 5, "output_tokens": 5}})
        self.assertIsNone(self.note(Brain("strong", CLAUDE), reply)["model"])
        self.assertIsNone(ADAPTERS["codex"].model(reply))


class PerModelRateTests(unittest.TestCase):
    SONNET = (0.40, 0.42, 0.44, 0.46, 0.48, 0.50)
    OPUS = (0.9, 1.0, 1.1, 1.2)

    def rows(self):
        return history(self.SONNET, "sonnet") + history(self.OPUS, "opus", offset=1000)

    def test_a_model_with_four_samples_of_its_own_gets_a_band_from_all_the_accounts_samples(self):
        calibration = usage.calibrate(self.rows())
        self.assertEqual(len(calibration[("claude", "opus")]), 4)
        everything = self.SONNET + self.OPUS
        low, high = usage.percent_band(calibration, "claude", "opus", 1000, "session")
        self.assertAlmostEqual(low, min(everything))
        self.assertAlmostEqual(high, max(everything))
        # Sonnet has 5 or more of its own: its band is its own.
        low, high = usage.percent_band(calibration, "claude", "sonnet", 1000, "session")
        self.assertAlmostEqual((low, high)[1], max(self.SONNET))

    def test_the_guard_projects_an_uncalibrated_model_at_the_accounts_maximum_with_the_note(self):
        calibration = usage.calibrate(self.rows())
        rate, note = usage.guard_rate(calibration, "claude", "opus", "session")
        self.assertAlmostEqual(rate, max(self.SONNET + self.OPUS))
        self.assertIn("marked readings", note)
        self.assertIn("opus", note)
        rate, note = usage.guard_rate(calibration, "claude", "sonnet", "session")
        self.assertAlmostEqual(rate, statistics.quantiles(self.SONNET, n=10, method="inclusive")[7])
        self.assertIsNone(note)

    def test_the_plan_sheet_flags_an_uncalibrated_model(self):
        brain = Brain("strong", CLAUDE, "opus")
        result = usage.estimate(CONTRACT, {"team": {}, "planning": {"depth": "skip"}}, self.rows(),
                                brains=lambda role: brain)
        entry = result["accounts"]["claude"]
        self.assertTrue(entry["calibrated"])
        self.assertEqual(entry["confidence"], "low")
        self.assertIn("marked readings", usage.render(result))

    def test_the_guard_uses_the_maximum_for_an_uncalibrated_model_and_says_so(self):
        rows = self.rows()
        rows.append({"kind": "reading", "account": "claude", "session": 10, "week": 30,
                     "at": test_usage.at(2000)})
        brain = Brain("strong", CLAUDE, "opus")
        projection, notes = usage.project_attempt(FULL, CONTRACT["jobs"][0], rows, brains=lambda role: brain)
        # One attempt: one worker call and four lens reviews, each 10k weighted tokens, at 1.2 % per 1k.
        self.assertAlmostEqual(projection["claude"]["session"], 5 * 10 * 1.2)
        self.assertTrue(any("marked readings" in note for note in notes))


class PercentileTests(unittest.TestCase):
    def test_exact_80th_percentile_on_five_and_eight_values_and_the_maximum_below_five(self):
        self.assertAlmostEqual(usage.typical_bad([5, 1, 4, 2, 3]), 4.2)
        self.assertAlmostEqual(usage.typical_bad([1, 2, 3, 4, 5, 6, 7, 8]), 6.6)
        self.assertEqual(usage.typical_bad([1, 2, 3, 4]), 4)

    def calibration(self, rates):
        return {("claude", "sonnet"): [{"session": rate, "week": rate / 10, "tokens": 1000} for rate in rates],
                ("claude", None): [{"session": rate, "week": rate / 10, "tokens": 1000} for rate in rates]}

    def test_the_guard_rate_is_the_80th_percentile_from_five_samples_and_the_maximum_with_four(self):
        five = [0.1, 0.2, 0.3, 0.4, 0.5]
        eight = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8]
        self.assertAlmostEqual(usage.guard_rate(self.calibration(five), "claude", "sonnet", "session")[0], 0.42)
        self.assertAlmostEqual(usage.guard_rate(self.calibration(eight), "claude", "sonnet", "session")[0], 0.66)
        self.assertAlmostEqual(usage.guard_rate(self.calibration(eight), "claude", "sonnet", "week")[0], 0.066)
        self.assertAlmostEqual(usage.guard_rate(self.calibration(five[:4]), "claude", "sonnet", "session")[0], 0.4)

    def test_call_sizes_use_the_80th_percentile_of_their_kind(self):
        rates = (0.5,) * 5
        rows = history(rates, "sonnet")
        # Worker calls of 10k from history, plus four more: 2k, 4k, 6k, 50k.
        rows += [call(size, model="sonnet", minutes=500 + number) for number, size in
                 enumerate((2000, 4000, 6000, 50000))]
        rows.append({"kind": "reading", "account": "claude", "session": 10, "week": 30, "at": test_usage.at(900)})
        sizes = sorted([10000] * 5 + [2000, 4000, 6000, 50000])
        worker = statistics.quantiles(sizes, n=10, method="inclusive")[7]
        brain = Brain("strong", CLAUDE, "sonnet")
        projection, _ = usage.project_attempt({"team": {}, "planning": {"depth": "skip"}}, CONTRACT["jobs"][0],
                                              rows, brains=lambda role: brain)
        self.assertAlmostEqual(projection["claude"]["session"], (worker + 10000) * 0.5 / 1000)

    def test_the_band_stays_min_to_max_for_the_same_ledger(self):
        rates = (0.40, 0.42, 0.44, 0.46, 0.48, 0.50, 0.52, 0.60)
        rows = history(rates, "sonnet")
        brain = Brain("strong", CLAUDE, "sonnet")
        result = usage.estimate(CONTRACT, {"team": {}, "planning": {"depth": "skip"}}, rows,
                                brains=lambda role: brain)
        entry = result["accounts"]["claude"]
        # 2 jobs × (1–2 worker calls + 1–2 reviews), every call 10k weighted tokens.
        self.assertEqual(entry["tokens"], [40000, 80000])
        self.assertEqual(entry["session"], [round(0.40 * 40, 1), round(0.60 * 80, 1)])
        # `usage check` compares against the band approve kept, the same min–max band.
        state = {"approved_at": test_usage.at(-1), "estimate": result}
        report = usage.check_run("run-y", state, [])
        self.assertEqual(report["accounts"]["claude"]["session"]["band"], entry["session"])


class G4ReplayTests(unittest.TestCase):
    """The ledger as it stood before run G4, with G4's readings and a 25 % reserve (finding 74)."""

    def rows(self, session, at):
        rows = [json.loads(line) for line in FIXTURE.read_text().splitlines()]
        rows.append({"kind": "reading", "account": "claude", "session": session, "week": 16, "at": at})
        return rows

    def test_neither_job_pauses_and_each_attempt_is_below_15_session_points(self):
        brain = Brain("strong", CLAUDE)  # G4's brains named no model
        for job, session, at in ((CONTRACT["jobs"][0], 45, "2026-12-04T16:29:39+00:00"),
                                 (CONTRACT["jobs"][1], 48, "2026-12-04T16:37:02+00:00")):
            rows = self.rows(session, at)
            now = datetime.fromisoformat(at) + timedelta(seconds=30)
            pause, _ = usage.limit_check(CONTRACT, FULL, job, rows, brains=lambda role: brain, reserve=25,
                                         now=now)
            self.assertIsNone(pause, job["id"])
            projection, _ = usage.project_attempt(FULL, job, rows, brains=lambda role: brain)
            self.assertLess(projection["claude"]["session"], 15, job["id"])
            self.assertGreater(projection["claude"]["session"], 0, job["id"])

    def test_ignore_limits_notes_every_limit_and_account_it_would_cross_and_never_pauses(self):
        # The owner's override (P4-G, 15 Dec 2026): both limits are over the reserve here, and the
        # reviewer's account has no reading; each gets its own note, and nothing pauses.
        brain, other = Brain("strong", CLAUDE), Brain("gemini", ADAPTERS["gemini-cli"])
        job, at = CONTRACT["jobs"][0], "2026-12-04T16:29:39+00:00"
        rows = [json.loads(line) for line in FIXTURE.read_text().splitlines()]
        rows.append({"kind": "reading", "account": "claude", "session": 99, "week": 99, "at": at})
        now = datetime.fromisoformat(at) + timedelta(seconds=30)
        brains = lambda role: other if role == "reviewer" else brain
        pause, _ = usage.limit_check(CONTRACT, FULL, job, rows, brains=brains, reserve=25, now=now)
        self.assertIsNotNone(pause)
        pause, notes = usage.limit_check(CONTRACT, FULL, job, rows, brains=brains, reserve=25, now=now,
                                         ignore_limits=True)
        self.assertIsNone(pause)
        crossed = [note for note in notes if "--ignore-limits" in note]
        self.assertEqual(len(crossed), 2, notes)
        self.assertTrue(any("session limit" in note for note in crossed))
        self.assertTrue(any("week limit" in note for note in crossed))
        self.assertTrue(any(note.startswith("gemini:") for note in notes), notes)

    def test_the_fixture_is_the_ledger_before_g4_with_anonymised_paths(self):
        rows = [json.loads(line) for line in FIXTURE.read_text().splitlines()]
        self.assertEqual(len(rows), 126)
        last = max(row.get("at") or row["start"] for row in rows)
        self.assertLess(datetime.fromisoformat(last), datetime(2026, 12, 4, 16, 25, tzinfo=UTC))
        self.assertFalse(any("/Users/" in (row.get("run") or "") for row in rows))


if __name__ == "__main__":
    unittest.main()
