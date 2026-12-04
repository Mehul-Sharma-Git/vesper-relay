"""Split Vesper's unit tests into CI shards (P4-T10). Standard library only.

    python3 -B scripts/ci_shard.py --shards 4 --index 0   run shard 0 of 0..3 (unittest -v)
    python3 -B scripts/ci_shard.py --shards 4 --list      print every shard's test files

Every call first checks the split: each tests/test_*.py file is in exactly one shard, so
sharding never drops a test. The split is deterministic: the longest file goes first onto
the shard with the least work, ties to the lowest shard number.
"""

import argparse
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTS = ROOT / "tests"

# Seconds per file on ubuntu-latest (CI run 47410742555, 4 Dec 2026). Weights only balance
# the shards: a stale or missing weight changes which shard runs a file, never whether it runs.
WEIGHTS = {
    "test_command_gates.py": 19.0, "test_rc1.py": 17.5, "test_builder.py": 13.3,
    "test_exploratory.py": 10.9, "test_vesper.py": 9.8, "test_decisions.py": 8.9,
    "test_limits.py": 7.5, "test_brains.py": 7.5, "test_approvals.py": 6.6,
    "test_amendments.py": 5.8, "test_prove_checks.py": 5.7, "test_toolchain.py": 5.6,
    "test_agent_foundation.py": 5.2, "test_stockroom_startup.py": 3.1, "test_gate_env.py": 3.0,
    "test_sandbox.py": 2.8, "test_reviewer_lenses.py": 2.5, "test_scheduling.py": 2.2,
    "test_setup_doctor.py": 1.6, "test_usage.py": 1.3, "test_worker_tools.py": 1.1,
    "test_planning.py": 0.7, "test_touched_code.py": 0.6, "test_knowledge.py": 0.6,
    "test_config.py": 0.4, "test_review_schema.py": 0.1, "test_pocket_todo_triage.py": 0.1,
    "test_review_decode.py": 0.1, "test_repair_validation.py": 0.1,
}
DEFAULT_WEIGHT = 2.0


class ShardError(Exception):
    pass


def test_files(tests=TESTS):
    return sorted(path.name for path in Path(tests).glob("test_*.py"))


def weight(name):
    return WEIGHTS.get(name, DEFAULT_WEIGHT)


def assign(files, count):
    """The test files split into ``count`` shards, each sorted by name."""
    shards, loads = [[] for _ in range(count)], [0.0] * count
    for name in sorted(files, key=lambda name: (-weight(name), name)):
        lightest = min(range(count), key=lambda index: (loads[index], index))
        shards[lightest].append(name)
        loads[lightest] += weight(name)
    return [sorted(shard) for shard in shards]


def check(files, shards):
    """Raise ShardError unless every test file is in exactly one shard."""
    seen = Counter(name for shard in shards for name in shard)
    problems = []
    for label, names in (("in no shard", sorted(set(files) - set(seen))),
                         ("in more than one shard", sorted(name for name, n in seen.items() if n > 1)),
                         ("not a test file", sorted(set(seen) - set(files)))):
        if names:
            problems.append(f"{label}: {', '.join(names)}")
    if problems:
        raise ShardError("CI shards are wrong: " + "; ".join(problems))


def suite(shard, tests=TESTS):
    """The shard's tests, loaded as ``python -m unittest discover -s tests`` run from the
    repository root loads them: both the tests folder and the root are importable."""
    for folder in (ROOT, tests):
        if str(folder) not in sys.path:
            sys.path.insert(0, str(folder))
    loader = unittest.TestLoader()
    return unittest.TestSuite(loader.loadTestsFromName(Path(name).stem) for name in shard)


def main(argv=None, tests=TESTS):
    parser = argparse.ArgumentParser(description="Run one CI shard of Vesper's unit tests.")
    parser.add_argument("--shards", type=int, required=True)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--index", type=int, help="the shard to run, 0-based")
    action.add_argument("--list", action="store_true", help="print every shard's test files")
    args = parser.parse_args(argv)
    if args.shards < 1:
        parser.error("--shards must be at least 1")
    if args.index is not None and not 0 <= args.index < args.shards:
        parser.error(f"--index must be 0..{args.shards - 1}")
    files = test_files(tests)
    shards = assign(files, args.shards)
    check(files, shards)
    if args.list:
        for index, shard in enumerate(shards):
            print(f"shard {index}: {' '.join(shard)}")
        return 0
    print(f"shard {args.index} of {args.shards}: {' '.join(shards[args.index])}", file=sys.stderr, flush=True)
    result = unittest.TextTestRunner(verbosity=2).run(suite(shards[args.index], tests))
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
