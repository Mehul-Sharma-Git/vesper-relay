"""The maintenance regression gate runs the baseline suite in shards (P5-T24, findings 40, 82, 112).

Each test writes a stand-in baseline suite and a candidate, then runs the reviewed gate text
(MAINTENANCE_GATE) the way the runner does: ``python -I -B vesper_regression.py CANDIDATE``.
"""
import os
import runpy
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

import stand_in  # noqa: F401  (test-only environment: confirmer and state folder)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from builder.maintenance import MAINTENANCE_GATE, SHARDS

# Eight classes of two tests: more units than shards, so every shard gets work. Each test
# sleeps a little and records which copy of the workspace ran it.
PASSING = textwrap.dedent('''\
    import os
    import time
    import unittest
    from pathlib import Path

    import helper


    def record(test):
        time.sleep(0.2)
        with open(os.environ["GATE_RECORD"], "a") as handle:
            handle.write(f"{test.id()} {Path(helper.__file__).resolve().parent.parent}\\n")

''')


def classes(prefix, count=4, failing=None):
    text = ""
    for index in range(count):
        name = f"{prefix}{index}"
        text += f"\n\nclass {name}(unittest.TestCase):\n"
        for method in ("test_one", "test_two"):
            body = "self.fail('seeded failure')" if failing == f"{name}.{method}" else "record(self)"
            text += f"    def {method}(self):\n        {body}\n\n"
    return text


class RegressionGateTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.checks = self.root / "checks"
        self.baseline = self.checks / "baseline_tests"
        self.baseline.mkdir(parents=True)
        (self.checks / "vesper_regression.py").write_text(MAINTENANCE_GATE)
        self.candidate = self.root / "candidate"
        self.candidate.mkdir()
        (self.candidate / "vesper.py").write_text("VALUE = 1\n")
        self.record = self.root / "record.txt"
        self.record.write_text("")
        (self.baseline / "helper.py").write_text("")
        (self.baseline / "test_alpha.py").write_text(PASSING + classes("Alpha"))
        (self.baseline / "test_beta.py").write_text(PASSING + classes("Beta"))

    def gate(self):
        env = dict(os.environ, GATE_RECORD=str(self.record), GATE_COUNTER=str(self.root / "imports"))
        return subprocess.run([sys.executable, "-I", "-B", str(self.checks / "vesper_regression.py"),
                               str(self.candidate)], cwd=self.root, env=env, capture_output=True,
                              text=True, timeout=120, check=False)

    def ran(self):
        return [line.split() for line in self.record.read_text().splitlines()]

    def test_passes_when_every_test_passes_and_the_shards_ran_the_whole_suite(self):
        result = self.gate()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        ran = self.ran()
        self.assertEqual(len(ran), 16)
        self.assertEqual(len({name for name, _ in ran}), 16, "no test ran twice")
        self.assertIn("ran 16 of the suite's 16 tests", result.stdout)
        # Several shards, each in its own process on its own copy of the workspace.
        copies = {copy for _, copy in ran}
        self.assertGreater(len(copies), 1)
        self.assertFalse(any(copy.startswith(str(self.candidate)) for copy in copies))

    def test_fails_when_one_test_in_any_shard_fails(self):
        for module, prefix in (("test_alpha.py", "Alpha"), ("test_beta.py", "Beta")):
            with self.subTest(module=module):
                (self.baseline / "test_alpha.py").write_text(PASSING + classes("Alpha"))
                (self.baseline / "test_beta.py").write_text(PASSING + classes("Beta"))
                (self.baseline / module).write_text(PASSING + classes(prefix, failing=f"{prefix}3.test_two"))
                result = self.gate()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("seeded failure", result.stdout + result.stderr)

    def test_fails_when_the_shards_ran_fewer_tests_than_the_suite_has(self):
        # The first import (the gate's count of the suite) sees one more test than the shards do.
        (self.baseline / "test_gamma.py").write_text(PASSING + textwrap.dedent('''\
            counter = Path(os.environ["GATE_COUNTER"])
            first = not counter.exists()
            counter.write_text("imported")


            class Gamma(unittest.TestCase):
                def test_always(self):
                    record(self)

                if first:
                    def test_only_when_counted(self):
                        record(self)
            '''))
        result = self.gate()
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("ran 17 of the suite's 18 tests", result.stdout + result.stderr)
        self.assertIn("never ran: test_gamma.Gamma.test_only_when_counted", result.stdout + result.stderr)

    def test_fails_when_a_test_module_cannot_be_imported(self):
        (self.baseline / "test_broken.py").write_text("import a_module_that_does_not_exist\n")
        result = self.gate()
        self.assertNotEqual(result.returncode, 0)

    def test_class_and_module_fixtures_run_once_around_each_class_in_a_shard(self):
        # Twelve classes in one module across four shards: some shard runs several of them.
        # Each class tears down once and finds its module set up, as in one unittest process
        # (review round 1: separate top-level runs tore the previous class down twice).
        text = textwrap.dedent('''\
            import unittest

            READY = False


            def setUpModule():
                global READY
                READY = True


            def tearDownModule():
                global READY
                READY = False


            class Fixture(unittest.TestCase):
                torn = False

                @classmethod
                def tearDownClass(cls):
                    if cls.torn:
                        raise RuntimeError(f"{cls.__name__} torn down twice")
                    cls.torn = True

                def test_module_is_set_up(self):
                    self.assertTrue(READY, "setUpModule has not run for this class")

                def test_class_not_yet_torn_down(self):
                    self.assertFalse(type(self).torn)
            ''')
        for index in range(12):
            text += f"\n\nclass Fixture{index}(Fixture):\n    pass\n"
        text += "\n\ndel Fixture\n"
        (self.baseline / "test_fixtures.py").write_text(text)
        result = self.gate()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("ran 40 of the suite's 40 tests", result.stdout)

    def test_runs_the_frozen_baseline_not_the_candidates_own_tests(self):
        tests = self.candidate / "tests"
        tests.mkdir()
        (tests / "test_candidate.py").write_text(
            "import unittest\n\nclass Candidate(unittest.TestCase):\n"
            "    def test_fails(self):\n        self.fail('candidate test')\n")
        result = self.gate()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(len(self.ran()), 16)
        self.assertEqual(sorted(path.name for path in tests.iterdir()), ["test_candidate.py"],
                         "the candidate is not changed")


class CompletenessTests(unittest.TestCase):
    """The comparison the gate makes after its shards finish: every test once, none extra."""

    def setUp(self):
        self.missing = runpy.run_path(str(self.write()), run_name="vesper_regression")["missing"]

    def write(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        path = Path(temporary.name) / "vesper_regression.py"
        path.write_text(MAINTENANCE_GATE)
        return path

    def test_every_test_once_is_complete(self):
        self.assertEqual(self.missing(["a", "b", "c"], ["c", "a", "b"]), [])

    def test_a_test_no_shard_ran_is_reported(self):
        self.assertEqual(self.missing(["a", "b", "c"], ["a", "c"]), ["never ran: b"])

    def test_a_test_run_twice_is_reported(self):
        self.assertEqual(self.missing(["a", "b"], ["a", "b", "b"]), ["ran 2 times: b"])

    def test_a_test_the_suite_lists_twice_may_run_twice(self):
        # A module that imports another's TestCase by name makes unittest run it twice.
        self.assertEqual(self.missing(["a", "a", "b"], ["a", "b", "a"]), [])
        self.assertEqual(self.missing(["a", "a"], ["a", "a", "a"]), ["ran 3 times: a"])
        self.assertEqual(self.missing(["a", "a"], ["a"]), ["ran 1 of 2 times: a"])

    def test_a_test_the_suite_does_not_have_is_reported(self):
        self.assertEqual(self.missing(["a"], ["a", "z"]), ["not in the suite: z"])

    def test_shard_count_is_several_and_fixed(self):
        self.assertGreaterEqual(SHARDS, 2)
        self.assertIn(f"SHARDS = {SHARDS}\n", MAINTENANCE_GATE)


if __name__ == "__main__":
    unittest.main()
