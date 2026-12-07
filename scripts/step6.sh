#!/bin/sh
# README step 6, in parallel: Vesper's unit tests in shards (scripts/ci_shard.py, the split CI
# uses, which checks that every test file is in exactly one shard) and the three replays, all
# at once, then ruff lint and the plan facts. The same checks as running each command in turn,
# in about half the time.
#
# The repair replay is the long pole: its VESPER_REGRESSION gate runs the whole suite again
# (1800 s limit since finding 82). Two shards finish well inside its time; more shards do not
# shorten the run and starve that gate (4 shards plus other test work timed it out, 5 Dec 2026).
# Run nothing else heavy meanwhile. STEP6_SHARDS overrides the shard count.
#
#   sh scripts/step6.sh [LOG_DIR]    LOG_DIR defaults to a new temporary folder
#
# Run it once per task, on the final commit (after the review's fixes): README, "How to work
# through the plan". Exit 0 only when every check passed. The summary is for the PR.

set -u

LOGS=${1:-$(mktemp -d "${TMPDIR:-/tmp}/vesper-step6.XXXXXX")}
mkdir -p "$LOGS" && LOGS=$(cd "$LOGS" && pwd) || exit 1  # absolute, from where you ran it
ROOT=$(cd "$(dirname "$0")/.." && pwd) || exit 1
cd "$ROOT" || exit 1
PY=.venv/bin/python3
SHARDS=${STEP6_SHARDS:-2}  # the owner's choice, 5 Dec 2026 (see above)
rm -f "$LOGS"/*.exit  # a reused folder must not lend a check an earlier run's result

if [ ! -x "$PY" ]; then
    echo "step6: $PY is missing; run: sh scripts/dev-setup.sh" >&2
    exit 2
fi

# The design gates' browser tests run when Playwright and axe-core are installed for Node
# (scripts/dev-setup.sh puts them in examples/stockroom-browser), as in CI.
MODULES="$ROOT/examples/stockroom-browser/node_modules"
if [ -z "${VESPER_DESIGN_MODULES:-}" ] && [ -d "$MODULES/playwright" ] && [ -d "$MODULES/axe-core" ]; then
    VESPER_DESIGN_MODULES=$MODULES
    export VESPER_DESIGN_MODULES
fi

started=$(date +%s)
run() {  # run <name> <command...>: in the background, output in LOGS/<name>.log
    name=$1
    shift
    ( "$@" > "$LOGS/$name.log" 2>&1; echo $? > "$LOGS/$name.exit" ) &
}

index=0
while [ "$index" -lt "$SHARDS" ]; do
    run "unit-$index" "$PY" -B scripts/ci_shard.py --shards "$SHARDS" --index "$index"
    index=$((index + 1))
done
run replay_repo_fix "$PY" -B examples/replay_repo_fix.py "$(mktemp -d)/repo-pilot"
run replay_stockroom "$PY" -B examples/replay_stockroom.py "$(mktemp -d)/build-pilot"
run replay_repair "$PY" -B examples/replay_repair.py "$(mktemp -d)/repair-pilot"
wait

if [ -x .venv/bin/ruff ]; then
    run lint .venv/bin/ruff check .
else
    echo "ruff is not installed (sh scripts/dev-setup.sh installs it); CI's lint job still runs" > "$LOGS/lint.log"
    echo skipped > "$LOGS/lint.exit"
fi
run facts env PYTHON="$PY" sh docs/plan/verify-facts.sh
wait

failed=0
total=0
commit=$(git rev-parse --short HEAD 2>/dev/null || echo unknown)
version=$("$PY" -c "import platform; print(platform.python_version())")
elapsed=$(( $(date +%s) - started ))
echo "Step 6 on $commit ($(uname -s), Python $version, $SHARDS shards), $elapsed s; logs in $LOGS"
names=""
index=0
while [ "$index" -lt "$SHARDS" ]; do
    names="$names unit-$index"
    index=$((index + 1))
done
for name in $names replay_repo_fix replay_stockroom replay_repair lint facts; do
    code=$(cat "$LOGS/$name.exit" 2>/dev/null || echo missing)
    case $name in
        unit-*)
            ran=$(grep -E '^Ran [0-9]+ tests?' "$LOGS/$name.log" | tail -1)
            count=$(echo "$ran" | awk '{print $2}')
            total=$((total + ${count:-0}))
            detail="$ran, $(grep -E '^(OK|FAILED)' "$LOGS/$name.log" | tail -1)"
            ;;
        replay_repair) detail=$(grep -o '\\"outcome\\": \\"[a-z_]*\\"' "$LOGS/$name.log" | tail -1 | tr -d '\\') ;;
        *) detail=$(grep -v '^[[:space:]]*$' "$LOGS/$name.log" | tail -1) ;;
    esac
    if [ "$code" = 0 ]; then status=pass; elif [ "$code" = skipped ]; then status=skip; else status="FAIL ($code)"; failed=1; fi
    printf '  %-17s %-9s %s\n' "$name" "$status" "$detail"
done
# The shards must run exactly the tests the full suite has: none dropped, none run twice.
expected=$("$PY" -B -c 'import sys, unittest; sys.path.insert(0, "tests"); print(unittest.defaultTestLoader.discover("tests").countTestCases())' 2>/dev/null)
if [ -n "$expected" ] && [ "$total" -eq "$expected" ] && [ "$total" -gt 0 ]; then
    echo "  unit total        $total tests (the full suite has $expected)"
else
    echo "  unit total        FAIL: the shards ran $total tests, the full suite has ${expected:-?}"
    failed=1
fi
if grep -q "VESPER_REGRESSION exited 124" "$LOGS/replay_repair.log" 2>/dev/null; then
    echo "  note: the repair replay's VESPER_REGRESSION gate timed out (1800 s): a busy machine, or the"
    echo "        suite nearing the limit (finding 82). Run step 6 again with nothing else running."
fi
if [ -z "${VESPER_DESIGN_MODULES:-}" ]; then
    echo "  note: the design gates' browser tests were skipped (no Playwright and axe-core for Node)"
fi
exit "$failed"
