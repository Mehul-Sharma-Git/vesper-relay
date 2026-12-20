"""A stable verifier for proposed changes to Vesper itself.

MAINTENANCE_GATE is the reviewed text of a maintenance or repair run's VESPER_REGRESSION gate
(contracts.validate_maintenance pins it). It runs Vesper's frozen baseline suite against the
candidate in SHARDS processes at once, each on its own copy (P5-T24: the suite in one process
reached the 1800 s a check may take; findings 40, 82, 112). The shards take the suite's test
classes from one shared list, each class claimed by exactly one shard when that shard is ready
for it, so the work balances without knowing how long each class takes; each shard is one
ordinary unittest run, so class and module fixtures run as they do in one process. On a machine
with fewer CPUs than SHARDS, the gate starts one shard per CPU. The gate passes only when every shard passes and the
shards together ran each test of the suite exactly once.
"""

SHARDS = 4

MAINTENANCE_GATE = """\
from collections import Counter
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

SHARDS = 4


def tests_of(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from tests_of(item)
        else:
            yield item


def unit(test):
    return type(test).__module__ + "." + type(test).__qualname__


def discover(workspace):
    tests = workspace / "tests"
    for folder in (str(tests), str(workspace)):
        if folder not in sys.path:
            sys.path.insert(0, folder)
    return list(tests_of(unittest.defaultTestLoader.discover(str(tests), top_level_dir=str(tests))))


def missing(expected, ran):
    expected, ran = Counter(expected), Counter(ran)
    problems = [f"never ran: {name}" if not ran[name] else f"ran {ran[name]} of {expected[name]} times: {name}"
                for name in sorted(expected - ran)]
    problems += [f"ran {ran[name]} times: {name}" for name in sorted(ran)
                 if name in expected and ran[name] > expected[name]]
    problems += [f"not in the suite: {name}" for name in sorted(ran) if name not in expected]
    return problems


class Stream:
    def write(self, text):
        sys.stderr.write(text)

    def writeln(self, text=""):
        sys.stderr.write(text + "\\n")

    def flush(self):
        sys.stderr.flush()


class Recorder(unittest.TextTestResult):
    def __init__(self):
        super().__init__(Stream(), True, 1)
        self.ran = []

    def startTest(self, test):
        self.ran.append(test.id())
        super().startTest(test)


def listing(workspace, output):
    found = discover(workspace)
    order = {}
    for test in found:
        order[unit(test)] = order.get(unit(test), 0) + 1
    # Larger classes first, so a large class is not the last thing left to run.
    units = sorted(order, key=lambda name: (-order[name], name))
    Path(output).write_text(json.dumps({"tests": [test.id() for test in found], "units": units}))


# One top-level run whose tests are the classes this shard claims, each claimed only when the
# shard is ready for it. unittest sets up and tears down each class and module around them as
# in one ordinary run.
class Claimed(unittest.TestSuite):

    _cleanup = False  # the tests are produced as the run goes, not held in a list

    def __init__(self, units, groups, claims):
        super().__init__()
        self.units, self.groups, self.claims = units, groups, Path(claims)
        self.took = {}  # seconds per class this shard ran, to find a slow one

    def __iter__(self):
        for index, name in enumerate(self.units):
            try:
                os.close(os.open(self.claims / str(index), os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            except FileExistsError:
                continue  # another shard took this class
            began = time.monotonic()
            yield from self.groups.get(name, [])
            self.took[name] = time.monotonic() - began


def shard(workspace, plan, claims, output):
    units = json.loads(Path(plan).read_text())["units"]
    groups = {}
    for test in discover(workspace):
        groups.setdefault(unit(test), []).append(test)
    began = time.monotonic()
    result = Recorder()
    result.startTestRun()
    claimed = Claimed(units, groups, claims)
    claimed.run(result)
    result.stopTestRun()
    result.printErrors()
    ok = result.wasSuccessful()
    print(f"\\nRan {result.testsRun} tests in {time.monotonic() - began:.0f} s: {'OK' if ok else 'FAILED'}"
          f" ({len(result.failures)} failures, {len(result.errors)} errors, {len(result.skipped)} skipped)",
          file=sys.stderr)
    slowest = sorted(claimed.took.items(), key=lambda item: -item[1])[:3]
    if slowest:
        print("Slowest classes: " + ", ".join(f"{name} {took:.0f} s" for name, took in slowest), file=sys.stderr)
    sys.stderr.flush()
    Path(output).write_text(json.dumps({"ran": result.ran, "ok": ok}))
    return 0 if ok else 1


def main(candidate):
    started = time.monotonic()
    baseline = Path(__file__).resolve().parent / "baseline_tests"
    script = str(Path(__file__).resolve())
    count = max(1, min(SHARDS, os.cpu_count() or 1))
    with tempfile.TemporaryDirectory() as temporary:
        temporary = Path(temporary)
        template = temporary / "vesper"
        shutil.copytree(candidate, template)
        tests = template / "tests"
        if tests.exists():
            shutil.rmtree(tests)
        shutil.copytree(baseline, tests)
        plan = temporary / "plan.json"
        subprocess.run([sys.executable, "-I", "-B", script, "--list", str(template), str(plan)],
                       cwd=template, check=True)
        expected = json.loads(plan.read_text())["tests"]
        claims = temporary / "claims"
        claims.mkdir()
        shards = []
        for index in range(count):
            workspace = temporary / f"shard-{index}"
            shutil.copytree(template, workspace)
            log = open(temporary / f"shard-{index}.log", "w")
            output = temporary / f"shard-{index}.json"
            process = subprocess.Popen(
                [sys.executable, "-I", "-B", script, "--shard", str(workspace), str(plan), str(claims), str(output)],
                cwd=workspace, stdout=log, stderr=subprocess.STDOUT)
            shards.append((index, process, log, output))
        ran, failed = [], []
        while shards:  # each shard's log as soon as it finishes, so a timeout keeps the finished ones
            for item in [item for item in shards if item[1].poll() is not None]:
                shards.remove(item)
                index, process, log, output = item
                log.close()
                print(f"-- shard {index}: exit {process.returncode} after {time.monotonic() - started:.0f} s")
                print((temporary / f"shard-{index}.log").read_text(), flush=True)
                result = json.loads(output.read_text()) if output.exists() else {"ran": [], "ok": False}
                ran += result["ran"]
                if process.returncode != 0 or not result["ok"]:
                    failed.append(index)
            time.sleep(0.2)
        problems = missing(expected, ran)
        print(f"VESPER_REGRESSION: {count} shards ran {len(ran)} of the suite's {len(expected)} tests"
              f" in {time.monotonic() - started:.0f} s")
        for problem in problems:
            print(problem)
        if failed:
            print("failed shards: " + ", ".join(map(str, failed)))
        return 1 if failed or problems else 0


if __name__ == "__main__":
    if sys.argv[1] == "--list":
        listing(Path(sys.argv[2]), sys.argv[3])
    elif sys.argv[1] == "--shard":
        sys.exit(shard(Path(sys.argv[2]), *sys.argv[3:6]))
    else:
        sys.exit(main(Path(sys.argv[1])))
"""
