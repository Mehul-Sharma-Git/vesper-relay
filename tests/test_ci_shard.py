"""CI shards for Vesper's own tests (P4-T10): every test file in exactly one shard, every test still runs."""

import importlib.util
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTS = ROOT / "tests"
SPEC = importlib.util.spec_from_file_location("ci_shard", ROOT / "scripts" / "ci_shard.py")
ci_shard = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ci_shard)


class ShardGuardTests(unittest.TestCase):
    FILES = ("test_a.py", "test_b.py", "test_c.py")

    def test_the_guard_fails_on_a_test_file_in_no_shard(self):
        with self.assertRaisesRegex(ci_shard.ShardError, "in no shard: test_c.py"):
            ci_shard.check(self.FILES, [["test_a.py"], ["test_b.py"]])

    def test_the_guard_fails_on_a_test_file_in_two_shards(self):
        with self.assertRaisesRegex(ci_shard.ShardError, "in more than one shard: test_b.py"):
            ci_shard.check(self.FILES, [["test_a.py", "test_b.py"], ["test_b.py", "test_c.py"]])

    def test_the_guard_fails_on_a_shard_entry_that_is_no_test_file(self):
        with self.assertRaisesRegex(ci_shard.ShardError, "not a test file: test_gone.py"):
            ci_shard.check(self.FILES, [["test_a.py", "test_b.py"], ["test_c.py", "test_gone.py"]])

    def test_the_guard_passes_a_split_with_each_file_once(self):
        ci_shard.check(self.FILES, [["test_a.py", "test_c.py"], [], ["test_b.py"]])

    def test_the_split_is_deterministic_and_ignores_input_order(self):
        files = ci_shard.test_files(TESTS)
        first = ci_shard.assign(files, 4)
        self.assertEqual(first, ci_shard.assign(list(reversed(files)), 4))
        self.assertEqual(len(first), 4)
        for shard in first:
            self.assertEqual(shard, sorted(shard))

    def test_a_file_without_a_weight_is_still_assigned(self):
        files = ["test_zz_new_file.py", *self.FILES]
        shards = ci_shard.assign(files, 2)
        ci_shard.check(files, shards)

    def test_more_shards_than_files_leaves_empty_shards_and_drops_nothing(self):
        shards = ci_shard.assign(self.FILES, 5)
        ci_shard.check(self.FILES, shards)
        self.assertEqual(sum(1 for shard in shards if not shard), 2)


class RealSuiteTests(unittest.TestCase):
    def test_every_test_file_is_in_exactly_one_of_four_shards(self):
        files = ci_shard.test_files(TESTS)
        self.assertEqual(files, sorted(path.name for path in TESTS.glob("test_*.py")))
        self.assertIn("test_ci_shard.py", files)
        shards = ci_shard.assign(files, 4)
        ci_shard.check(files, shards)
        self.assertEqual(sorted(name for shard in shards for name in shard), files)

    def test_the_shards_run_every_test_the_whole_suite_runs(self):
        loader = unittest.TestLoader()
        whole = loader.discover(str(TESTS), top_level_dir=str(TESTS)).countTestCases()
        sharded = sum(ci_shard.suite(shard, TESTS).countTestCases()
                      for shard in ci_shard.assign(ci_shard.test_files(TESTS), 4))
        self.assertEqual(sharded, whole)

    def test_the_weighted_split_keeps_every_shard_under_half_the_suite(self):
        files = ci_shard.test_files(TESTS)
        loads = [sum(ci_shard.weight(name) for name in shard) for shard in ci_shard.assign(files, 4)]
        self.assertLess(max(loads), sum(loads) / 2)


class CommandTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.tests = Path(self.temp.name)
        (self.tests / "test_shardprobe_pass.py").write_text(
            "import unittest\nclass T(unittest.TestCase):\n    def test_ok(self):\n        pass\n")
        (self.tests / "test_shardprobe_fail.py").write_text(
            "import unittest\nclass T(unittest.TestCase):\n    def test_bad(self):\n        self.fail('no')\n")
        self.addCleanup(lambda: [sys.modules.pop(name, None)
                                 for name in ("test_shardprobe_pass", "test_shardprobe_fail")])
        self.addCleanup(lambda: str(self.tests) in sys.path and sys.path.remove(str(self.tests)))

    def main(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = ci_shard.main(list(argv), tests=self.tests)
        return code, out.getvalue(), err.getvalue()

    def test_a_shard_exits_nonzero_when_one_of_its_tests_fails(self):
        shards = ci_shard.assign(ci_shard.test_files(self.tests), 2)
        failing = next(i for i, shard in enumerate(shards) if "test_shardprobe_fail.py" in shard)
        code, _, err = self.main("--shards", "2", "--index", str(failing))
        self.assertEqual(code, 1)
        self.assertIn("test_bad", err)
        code, _, err = self.main("--shards", "2", "--index", str(1 - failing))
        self.assertEqual(code, 0)
        self.assertIn("test_ok", err)

    def test_list_prints_every_shard(self):
        code, out, _ = self.main("--shards", "2", "--list")
        self.assertEqual(code, 0)
        self.assertIn("test_shardprobe_pass.py", out)
        self.assertIn("test_shardprobe_fail.py", out)

    def test_an_index_outside_the_shards_is_refused(self):
        for index in ("2", "-1"):
            with self.assertRaises(SystemExit):
                self.main("--shards", "2", "--index", index)


if __name__ == "__main__":
    unittest.main()
