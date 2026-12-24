#!/bin/sh
# Checks that the code facts this plan relies on are still true.
# Run from the repository root:  sh docs/plan/verify-facts.sh
# Each line prints OK or DRIFT. A DRIFT line means the code changed since the plan was
# written (baseline commit b7da4d1, 2026-11-17): re-read the affected task and adapt it.

PLAN_DIR=$(dirname "$0")
# Use the project venv (Python 3.11+, see scripts/dev-setup.sh); set PYTHON to override.
# Falls back to python3 only when the venv doesn't exist.
if [ -z "${PYTHON:-}" ] && [ ! -e .venv/bin/python3 ]; then
    PYTHON=python3
fi
PYTHON=${PYTHON:-.venv/bin/python3}
fail=0

check() {  # check "<label>" "<task ids>" <command...>
    label=$1; tasks=$2; shift 2
    if "$@" >/dev/null 2>&1; then
        echo "OK     $label"
    else
        echo "DRIFT  $label  (affects $tasks)"
        fail=1
    fi
}

check "decode_provider_report lives in builder/review_gate.py" "P1-T1" \
    grep -q "def decode_provider_report" builder/review_gate.py
check "fixture reviewer replies decode (prose + fence, fixed in P1-T1)" "P1-T1, P1-T2" \
    "$PYTHON" -B -c "
import sys; sys.path.insert(0, '.')
from builder.review_gate import decode_provider_report
for name in ('preamble-fence.json', 'preamble-fence-2.json'):
    report = decode_provider_report(open('$PLAN_DIR/fixtures/pocket-todo/reviewer-replies/' + name).read())
    assert report['verdict'] == 'approve', name"
check "brain adapters claude-code/codex/gemini-cli in builder/brains/ build worker/reviewer/consult commands (P1-T8); capabilities include mcp_servers (P4-T2) and typed_handoff (P4-T9)" "P1-T9, P1-T10, P1-T11" \
    "$PYTHON" -B -c "
import sys; sys.path.insert(0, '.')
from builder.brains import ADAPTERS
assert set(ADAPTERS) == {'claude-code', 'codex', 'gemini-cli'}
for adapter in ADAPTERS.values():
    assert set(adapter.capabilities._fields) == {'edit_files', 'run_shell', 'strict_output', 'model_select',
                                                 'effort_select', 'usage_report', 'sandbox_login', 'mcp_servers',
                                                 'typed_handoff'}
    assert all(callable(getattr(adapter, name)) for name in
               ('worker_command', 'reviewer_command', 'consult_command', 'parse_result', 'environment'))"
check "reviewers get a JSON Schema (review.schema.json; --json-schema for strict-output brains; P1-T2, P1-T8)" "P3-T4" \
    sh -c 'grep -q "json-schema" builder/brains/claude_code.py && grep -q "if adapter.capabilities.strict_output else None" builder/brains/__init__.py && grep -q "review.schema.json" builder/runner.py && grep -q "review.schema.json" builder/planning.py && grep -q "structured_output" builder/review_gate.py'
check "checks may set a timeout (1-1800 s; default 45, 1800 for VESPER_REGRESSION; P1-T3, P1-G, finding 82)" "P1-T7" \
    sh -c 'grep -q "Invalid timeout for check" builder/contracts.py && grep -q "limit = check.get(\"timeout\", REGRESSION_TIMEOUT if check\[\"id\"\] == \"VESPER_REGRESSION\" else 45)" builder/runner.py && grep -q "^REGRESSION_TIMEOUT = 1800$" builder/runner.py'
check "reviewer timeout and max turns are flags (--review-timeout/--review-max-turns; P1-T3)" "P1-T7" \
    sh -c 'grep -q "def review_limits" builder/providers.py && grep -q "\"--max-turns\", str(max_turns)" builder/brains/claude_code.py && grep -q "timeout=review_timeout" builder/runner.py && grep -q -- "--review-max-turns" build_local.py && grep -q "review_limit_options(plan_review)" vesper.py'
check "gate env is a fixed base (home and tool caches in the gate temp dir) plus the contract's gate_env names (no secrets; P1-T4, P1-T5, P1-T6)" "P1-T9" \
    sh -c 'grep -q "\"PYTHONDONTWRITEBYTECODE\": \"1\"" builder/runner.py && grep -q "for name in gate_env if name in os.environ" builder/runner.py && grep -q "\"GOCACHE\": str(cache" builder/runner.py && grep -q "def validate_gate_env" builder/contracts.py && grep -q "^CREDENTIALS = frozenset" builder/brains/__init__.py'
check "gates are Python scripts or bare-program commands run in a throwaway copy with an overlay (P1-T5)" "P1-T9" \
    sh -c 'grep -q "script.endswith(\".py\")" builder/contracts.py && grep -q "PROGRAM_NAME.fullmatch(command\[0\])" builder/contracts.py && grep -q "def execute_command_check" builder/runner.py && grep -q "\"check-command\"" builder/runner.py'
check "config: personal config.toml + project vesper.toml, section levels in LEVELS, secret-like keys refused, vesper config show (P1-T7)" "P1-T8, P1-T9, P1-T11, P2-T3" \
    sh -c 'grep -q "^LEVELS = {" builder/config.py && grep -q "def secret_like" builder/config.py && grep -q "def load_config" builder/config.py && grep -q "add_parser(\"config\")" vesper.py'
check "safe_path rejects node_modules (build dirs pass only as ignored top-level entries; P1-T6)" "P4-T8" \
    grep -q '"node_modules"' builder/contracts.py
check "inventory rejects linked or special paths" "P1-T9" \
    grep -q "Linked or special path is unsupported" builder/contracts.py
check "contract build: ignored top-level dirs and a setup step before the first gate (launcher op setup; P1-T6)" "P1-T9, P4-T8" \
    sh -c 'grep -q "def validate_build" builder/contracts.py && grep -q "def inventory(root, ignore=())" builder/contracts.py && grep -q "def run_setup" builder/runner.py && grep -q "launch_command(\"setup\"" builder/runner.py && grep -q "Build setup changed tracked files" builder/runner.py'
check "role tools in PROFILES; shell (Claude Code Bash, Codex danger-full-access, Gemini run_shell_command) only inside a real sandbox backend (P1-T10)" "P3-T5" \
    sh -c 'grep -q "^def tools(brain, operation, role=None, sandboxed=False):" builder/brains/__init__.py && grep -q "(\"shell\", (\"Bash\",))" builder/brains/claude_code.py && grep -q "^REVIEWER_TOOLS = (\"read\", \"search\", \"shell\")" builder/team.py'
check "--brain NAME (config brain or adapter) on run/review-candidate; --provider claude|codex a deprecated alias (P1-T8)" "P1-T11, P5-T1" \
    sh -c 'grep -q "def brain_options" build_local.py && grep -q "brain_options(run, reviewer=True)" build_local.py && grep -q "^LEGACY = {\"claude\": \"claude-code\", \"codex\": \"codex\"}" builder/brains/__init__.py'
check "sandbox backends docker (default)/podman/none in builder/sandbox/; runner hands jobs to the backend (P1-T9)" "P1-T10, P1-T11, P5-T2" \
    sh -c 'grep -q "^BACKENDS = (\"docker\", \"podman\", \"none\")" builder/sandbox/__init__.py && grep -q "isinstance(launcher, Sandbox)" builder/runner.py && grep -q "\"sandbox.backend\": \"docker\"" builder/config.py && test -f sandbox/Dockerfile && test -x sandbox/selftest.sh'
check "sandbox jobs: your uid, read-only root, cap-drop ALL, no-new-privileges; brains reach only sandbox_hosts via tinyproxy (P1-T9)" "P1-T10" \
    sh -c 'grep -q "\"--read-only\", \"--cap-drop\", \"ALL\"" builder/sandbox/__init__.py && grep -q "FilterDefaultDeny Yes" builder/sandbox/__init__.py && grep -q "sandbox_hosts = " builder/brains/base.py'
check "vesper setup (builder/wizard.py) and vesper doctor (builder/doctor.py: each adapter's flags against its --help); bin/vesper finds Python 3.11+ (P1-T11)" "P1-G, P5-T2, P5-T3" \
    "$PYTHON" -B -c "
import sys; sys.path.insert(0, '.')
from pathlib import Path
from builder.brains import ADAPTERS
from builder.doctor import doctor, used_flags
from builder.wizard import setup
assert all(used_flags(adapter) and adapter.install_help for adapter in ADAPTERS.values())
assert 'bin\" / \"vesper' in Path('vesper.py').read_text() and Path('bin/vesper').stat().st_mode & 0o111"
check "review_bundle requires the four plan files" "P2-T5" \
    grep -q '"product.md", "design.md", "architecture.md", "decisions.md"' builder/contracts.py
check "validate_design lives in builder/team.py" "P4-T2" \
    grep -q "def validate_design" builder/team.py
check "role catalogue PROFILES in builder/team.py" "P1-T10, P3-T1" \
    grep -q "^PROFILES = {" builder/team.py
check "frontend role allows only dependencies listed in the approved spec (P4-T4)" "P4-T8, P4-G, P4-T14" \
    grep -q "only dependencies listed in the approved" team/roles/frontend.md
check "repair commands exist" "P5-T3" \
    grep -q 'add_parser("repair-run")' vesper.py
check "repair uses typed VESPER_REPRO evidence with a failure id" "P5-T3" \
    grep -q 'RESULT_PREFIX = "VESPER_REPRO "' builder/repair.py
check "plan routing and critique live in builder/planning.py" "P2-T5, P4-T6, P4-T7" \
    grep -q "^IMPACTS = " builder/planning.py
check "planning manifest v2: sections by depth in SECTIONS; new runs write planning_version 2 (P2-T5)" "P2-G, P4-T6, P4-T7" \
    sh -c 'grep -q "^SECTIONS = {" builder/planning.py && grep -q "\"planning_version\": 2}" vesper.py'
check "add-check: amendments in builder/amendments.py chained to the approval digest; a protected action (P2-T6)" "P2-T7, P3-T3, P5-T1" \
    sh -c 'grep -q "^def add(runner, check_id" builder/amendments.py && grep -q "\"add-check\": \"Adding this check\"" builder/approvals.py'
check "findings have a category; backlog.json and decide (--fix/--accept-risk) in builder/decisions.py (P2-T7)" "P2-G, P3-T4, P5-T1, P5-T3" \
    sh -c 'grep -q "^CATEGORIES = " builder/review_gate.py && grep -q "^def decide(runner, finding_id" builder/decisions.py && grep -q "\"accept-risk\": \"Accepting this risk\"" builder/approvals.py'
check "candidate reviews sweep touched code: touched_code and TOUCHED_SWEEP in builder/review_gate.py (P2-T8)" "P2-G, P3-T4" \
    sh -c 'grep -q "^def touched_code(before, after, paths)" builder/review_gate.py && grep -q "^TOUCHED_SWEEP = (" builder/review_gate.py'
check "estimates you can check: only marked reading pairs calibrate, approve keeps the estimate, usage check (P2-T9)" "P2-G, P4-T6" \
    sh -c 'grep -q "^def marked_pairs(rows, account)" builder/usage.py && grep -q "^def check_run(run, state, rows)" builder/usage.py && grep -q "\"estimate\": estimate}" builder/runner.py'
check "Codex reports tokens: --json event log, usage_report=True, no reply decoded from its event log (P2-T10)" "P2-G" \
    sh -c 'grep -q "usage_report=True" builder/brains/codex.py && grep -q "\"--json\"" builder/brains/codex.py && grep -q "reply_in_log = False" builder/brains/codex.py && grep -q "^def reply_path(brain, response, log, launcher=None)" builder/brains/__init__.py'
check "every role loads critical-thinking (SHARED_SKILLS); workers write no reasoning note and nothing rejects a hand-off for lacking one; the reviewer gets only the hand-off's labelled claims, never a note-shaped section (P3-T1, P3-T1b)" "P3-G, P3-T3, P3-T4, P4-T9" \
    sh -c 'grep -q "^SHARED_SKILLS = (\"critical-thinking\",)" builder/team.py && ! grep -q "def reasoning_note" builder/providers.py && ! grep -qi "reasoning note" team/skills/critical-thinking/SKILL.md && grep -q "def keep_claims(self, state, job, brain, log)" builder/runner.py && grep -q "inside = {index for start, end in note_spans(lines)" builder/providers.py && grep -q "packet\[\"claims\"\]" builder/review_gate.py && ! grep -q "packet\[\"reasoning_note\"\]" builder/runner.py'
check "a lone claim label labels the list item above it with its nested lines; no bare label reaches review.json, a label left out warns (P3-T1c, finding 67); the text path when no typed hand-off stands in (P4-T9)" "P3-G, P4-T9" \
    sh -c 'grep -q "^def labelled_claims(text)" builder/providers.py && grep -q "^def group_start(lines, index, inside)" builder/providers.py && grep -q "attempt\[\"claims\"\], left_out = (typed, 0) if typed is not None else labelled_claims(said)" builder/runner.py && test -f docs/plan/fixtures/pocket-todo/handoffs/j-api-grouped-claims.md'
check "a labelled line takes the lines that belong to it: a list item its nested lines, a line ending in \":\" the list on the next line; a nested label stays its own claim (P3-T1d, finding 70)" "P3-G, P4-T9" \
    sh -c 'grep -q "^def group_end(lines, index, inside)" builder/providers.py && grep -q "end = group_end(lines, index, inside)" builder/providers.py && test -f docs/plan/fixtures/pocket-todo/handoffs/j-api-heading-claims.md'
check "knowledge packs in team/knowledge/<role>/ with front matter, BM25 search (builder/knowledge.py, vesper kb search), part of the role revision; the approved tree is mounted read-only at /knowledge for workers and reviewers (P3-T2)" "P3-T4, P4-T1, P4-T5, P4-T7, P5-T3" \
    sh -c 'grep -q "^def search(files, query, limit=PROMPT_PASSAGES)" builder/knowledge.py && grep -q "^STALE_DAYS = 180" builder/knowledge.py && grep -q "result\[\"knowledge\"\] = files" builder/team.py && grep -q "\"/knowledge\", True" builder/sandbox/__init__.py && grep -q "add_parser(\"kb\"" vesper.py && grep -q "frozen\[\"knowledge\"\] = packs" builder/team.py && grep -q "knowledge=packs)" builder/runner.py && test -d team/knowledge/qa && test -d team/knowledge/reviewer'
check "designer knowledge pack in team/knowledge/designer/ (P4-T1): directions-<type>.md playbooks; every anti-patterns.md entry (## AP-NN) holds one json rule (source/share/dom) or a 'Review only:' line, proven by DesignerPackTests" "P4-T2, P4-T3, P4-T4" \
    sh -c 'test -f team/knowledge/designer/anti-patterns.md && test -f team/knowledge/designer/layout-patterns.md && test -f team/knowledge/designer/directions-saas.md && grep -q "^## AP-01 " team/knowledge/designer/anti-patterns.md && grep -q "^class DesignerPackTests" tests/test_knowledge.py && grep -q "def test_every_anti_pattern_has_a_machine_check_or_is_review_only" tests/test_knowledge.py'
check "QA owns checks: broken variants in checks/_broken/<CHECK_ID>/, prove-checks (builder/qa.py) required before approve at focused/full depth, draft-checks, record-only checks (blocking false; P3-T3)" "P3-G, P3-T5, P5-T3" \
    sh -c 'grep -q "^BROKEN = \"_broken\"" builder/qa.py && grep -q "^def prove(runner, against=None, launcher=None)" builder/qa.py && grep -q "check_proof = approval_proof(self, bundle)" builder/runner.py && grep -q "add_parser(\"draft-checks\"" vesper.py && grep -q "\"prove-checks\"" build_local.py && test -d docs/plan/fixtures/pocket-todo/checks/_broken/G_BROWSER'
check "reviewer findings carry repro and confidence; a blocker without repro is a suspected advisory; four lens reviews at full depth merged deterministically; 400-line size note; calibration.jsonl and decide --dismiss (P3-T4)" "P3-G, P3-T3b, P5-T4" \
    sh -c 'grep -q "^LENSES = (\"correctness\", \"security\", \"performance\", \"readability\")" builder/review_gate.py && grep -q "^def downgrade(report)" builder/review_gate.py && grep -q "^def merge(reports, packet)" builder/review_gate.py && grep -q "^SIZE_LIMIT = 400" builder/review_gate.py && grep -q "^FILE = \"calibration.jsonl\"" builder/calibration.py && grep -q "\"--dismiss\"" build_local.py'
check "Pocket Todo gates fold P2-G's 169 accepted findings, each decided once in findings-triage.md; G_API also checks the bind, parser replies, framing, races and the deployed layout; G_BROWSER the layouts and stale actions (P3-T3b)" "P3-G, P3-T5, P5-T4" \
    sh -c 'test -f docs/plan/fixtures/pocket-todo/findings-triage.md && test -f tests/test_pocket_todo_triage.py && grep -q "^def deployed(root)" docs/plan/fixtures/pocket-todo/checks/api.py && grep -q "^def second_loopback()" docs/plan/fixtures/pocket-todo/checks/api.py && grep -q "^def layouts(browser, base)" docs/plan/fixtures/pocket-todo/checks/browser.py'
check "exploratory QA session on a frontend candidate that passed its gates at focused/full depth (builder/exploratory.py, vesper explore, run --explore); findings in the backlog with source exploratory, blockers and security/data findings join the candidate's owner decisions after its review; proposed checks only through add-check; counted against the reserve (P3-T5)" "P3-G, P5-T1, P5-T3" \
    sh -c 'grep -q "^def explore(runner, brain, launcher, trust_host" builder/exploratory.py && grep -q "^def record_exploratory(root, attempt, session, findings)" builder/decisions.py && grep -q "add_parser(\"explore\"" vesper.py && grep -q "\"--explore\"" build_local.py && grep -q "def explore_candidate(self, state, brain, launcher, trust_host)" builder/runner.py && grep -q "^def exploratory_waiting(attempt)" builder/decisions.py && grep -q "project_calls(attempt_calls(bundle, job, brains, explore), rows)" builder/usage.py'
check "exploratory report kept before it is checked; repro may be a list of steps; a malformed finding reaches the owner as a blocker and never discards the others (P3-T5b, finding 68)" "P3-G, P5-T1, P5-T3" \
    sh -c 'grep -q "^def keep_report(source, folder)" builder/exploratory.py && grep -q "^def unreadable(item, number, reason)" builder/exploratory.py && grep -q "^def steps(value, name)" builder/exploratory.py && grep -q "markdown, data, scripts, malformed = read_report" builder/exploratory.py'
check "estimates the guard can trust: weighted tokens (cache reads 0.1), the reported model, per-model rates with the account as fallback below CONFIDENT, the 80th percentile for the guard only, checked before every attempt (P4-T0)" "P4-T12, P4-T6" \
    sh -c 'grep -q "^CACHE_READ_WEIGHT = 0.1" builder/usage.py && grep -q "^def weighted_tokens(call)" builder/usage.py && grep -q "^def guard_rate(calibration, account, model, limit)" builder/usage.py && grep -q "^def project_attempt(bundle, job, rows, \*, brains, explore=False)" builder/usage.py && grep -q "def model(self, text)" builder/brains/claude_code.py && grep -q "attempt=len(self.attempts_for(state, ready)) + 1" builder/runner.py && test -f tests/fixtures/usage-before-g4.jsonl'
check "top model by default: each adapter declares top_model, a brain with no model runs it, attempts record adapter and model, the plan sheet shows each job's brain, doctor names each brain's model (P4-T12)" "P4-G, P5-T4" \
    sh -c 'grep -q "top_model = None" builder/brains/base.py && grep -q "^def default_model(adapter, model)" builder/brains/__init__.py && grep -q "    top_model = \"" builder/brains/claude_code.py && grep -q "    top_model = \"" builder/brains/codex.py && grep -q "    top_model = \"" builder/brains/gemini_cli.py && grep -q "\"adapter\": adapter, \"model\": model" builder/runner.py && grep -q "^def brain_line(brain, mapping)" builder/sheets.py && grep -q "^def model_text(brain, values)" builder/doctor.py'
check "designer tools (P4-T2): plan/design/ artifacts checked by validate_design for a build/design run with a frontend job (builder/design.py), draft-design and render commands, per-role MCP servers ([mcp] config, builder/brains/mcp.py, sandbox only), design kit in team/design-kit/" "P4-T3, P4-T4" \
    sh -c 'grep -q "^def check_artifacts(plan_root, plans, spec, problems=None)" builder/design.py && grep -q "def validate_design(spec, artifacts=None)" builder/team.py && grep -q "add_parser(\"draft-design\"" vesper.py && grep -q "add_parser(\"render\"" vesper.py && grep -q "^def servers_for(role, settings)" builder/brains/mcp.py && grep -q "\"mcp\": \"personal\"" builder/config.py && test -f team/design-kit/sketch.py && test -f team/design-kit/render.py && test -f team/design-kit/fonts/OFL.txt'
check "design gates (P4-T3): gates/design/ (gate.ts tokens|antipatterns|a11y|motion|fidelity, rules.json from anti-patterns.md); draft-checks installs it for a frontend job with DESIGN_* command gates (install_gates in builder/design.py); the frozen designer reviews a frontend candidate first (lens design, on roles.designer else the reviewer brain) and a design blocker returns the job before the code reviewer; axe-core in the sandbox image" "P4-T4, P4-G" \
    sh -c 'test -f gates/design/gate.ts && test -f gates/design/browser.ts && test -f gates/design/source.ts && test -f gates/design/rules.json && grep -q "^def install_gates(workspace)" builder/design.py && grep -q "install_gates(workspace)" builder/qa.py && grep -q "frozen\[\"designer\"\] = profile(\"designer\")" builder/team.py && grep -q "review_max_turns, DESIGN_LENS," builder/runner.py && grep -q "^def with_design(report, design)" builder/review_gate.py && grep -q "    def designer(self, fallback):" builder/brains/__init__.py && grep -q "axe-core@\${AXE_CORE_VERSION}" sandbox/Dockerfile'
check "frontend contract (P4-T4): a build/design run with frontend jobs needs J_COMPONENTS first, every other frontend job depending on it (components_first in builder/design.py, called by review_bundle); its DESIGN_STORIES gate (gate.ts stories) checks every component and state in components.json has a Storybook story; a worker's ## Design deviations become design backlog items (record_deviations) the designer's review decides; skills vite-app, astro-site, storybook-components, web-performance" "P4-T6, P4-T8, P4-G" \
    sh -c 'grep -q "^def components_first(contract)" builder/design.py && grep -q "components_first(contract)" builder/contracts.py && grep -q "\"DESIGN_STORIES\", \"stories\"" builder/design.py && grep -q "^export async function stories(" gates/design/browser.ts && grep -q "^def design_deviations(text)" builder/providers.py && grep -q "^def record_deviations(root, attempt, deviations)" builder/decisions.py && test -f team/skills/vite-app/SKILL.md && test -f team/skills/astro-site/SKILL.md && test -f team/skills/storybook-components/SKILL.md && test -f team/skills/web-performance/SKILL.md'
check "backend Go role (P4-T5): team/knowledge/backend/ pack (security-baseline.md items ## SB-NN, go-readability, api-standards, observability, migrations, dependencies); skill go-delivery; draft-checks offers QA the six Go gates (GO_GATES in builder/qa.py) for a plan with a backend job; a backend job's review packet carries the frozen security checklist (security_checklist) for the combined review and the security lens" "P4-T6, P4-T8, P4-T11, P4-G, P4-T14" \
    sh -c 'test -f team/knowledge/backend/security-baseline.md && grep -q "^## SB-02 Request body size limit" team/knowledge/backend/security-baseline.md && test -f team/skills/go-delivery/SKILL.md && grep -q "\"go-delivery\", \"sqlite\", \"postgres\"" builder/team.py && grep -q "^GO_GATES = (" builder/qa.py && grep -q "prompt += GO_GATES_TASK" builder/qa.py && grep -q "^def security_checklist(text)" builder/review_gate.py && grep -q "packet\[\"security_checklist\"\]" builder/runner.py && test -f tests/fixtures/go-service/server.go'
check "tech lead (P4-T7): team/knowledge/technical-lead/ pack (options-memo, component-table, decision-record, library-rubric, threat-model, operations-plan, hosting, data-modelling, ci); a full-depth architecture artifact needs ## Options memo and ## Components (architecture_templates in builder/planning.py); decision records in plan/adr/ are checked (decision_records) and delivered to docs/adr/ by export and the Git patch (Runner.delivery); hosting.md's local-disk rule warns on review (hosting_warnings); spike runs only after the owner confirms run-spike (builder/spike.py)" "P4-T6, P4-T8, P4-T11, P5-T8, P4-T14" \
    sh -c 'test -f team/knowledge/technical-lead/hosting.md && test -f team/knowledge/technical-lead/ci.md && grep -q "^def architecture_templates(name, text)" builder/planning.py && grep -q "^def decision_records(root, plans, seed)" builder/planning.py && grep -q "^def hosting_warnings(manifest)" builder/planning.py && grep -q "def delivery(self, state)" builder/runner.py && grep -q "after = runner.delivery(state)" builder/git_bridge.py && grep -q "confirm(\"run-spike\"" builder/spike.py && grep -q "\"run-spike\": \"Running this spike\"" builder/approvals.py'
check "planner (P4-T6): every PROFILES core slot is a tuple; owner-decisions is a core skill of the planner and the tech lead (team/skills/owner-decisions/); planning.json decisions (decisions_section, required at full depth) name an accepted record or open, and approve refuses an open one a job depends on (waiting_decisions); the plan sheet lists them (decision_lines); the plan critic gets the discovery checklist (discovery_note)" "P4-T8, P4-T11, P5-T8, P4-T14, P5-T12, P5-T13" \
    sh -c 'test -f team/skills/owner-decisions/SKILL.md && grep -q "\"planner\": (\"consult\", (\"discovery\", \"owner-decisions\", " builder/team.py && grep -q "(\"interface-coordination\", \"owner-decisions\")" builder/team.py && grep -q "^def decisions_section(value, plan)" builder/planning.py && grep -q "^def waiting_decisions(manifest)" builder/planning.py && grep -q "^def decision_lines(manifest, bundle)" builder/planning.py && grep -q "discovery_note(bundle)" builder/planning.py && grep -q "waiting = waiting_decisions(" builder/runner.py && grep -q "decision_lines(manifest, bundle)" builder/sheets.py && test -f docs/plan/fixtures/pocket-todo/plan/adr/0003-hosting.md'
check "product manager (P5-T12): the planner role is Product manager (planner), id unchanged and consult; team/knowledge/planner/ holds 11 files (problem-framing, discovery-interview, question-design, product-brief, acceptance-criteria, scope-and-slicing, metrics, risks-and-assumptions, product-types, privacy-and-compliance, anti-patterns); core skills discovery, owner-decisions, product-brief, acceptance-criteria, scope-and-slicing" "P5-T13, P5-T16, P5-T20" \
    sh -c 'grep -q "^# Product manager (planner)$" team/roles/planner.md && [ "$(ls team/knowledge/planner/*.md | wc -l)" -eq 11 ] && test -f team/skills/product-brief/SKILL.md && test -f team/skills/acceptance-criteria/SKILL.md && test -f team/skills/scope-and-slicing/SKILL.md && grep -A1 "\"planner\": (\"consult\"" builder/team.py | grep -q "\"scope-and-slicing\"), (), CONSULT_TOOLS)"'
check "starter seeds (P4-T8): seeds/<name>/ with a manifest seeds/<name>.json (build step and command gates) for vite-app, astro-site and go-api (builder/seeds.py); vesper start --mode build --seed NAME copies the seed and drafts its build and gates into the contract; each seed ships .github/workflows/ci.yml; GO_VULN reads the database build setup fetched (GO_BUILD in builder/qa.py, .vulndb); the sandbox image has staticcheck, golangci-lint, govulncheck and gcc, so QA is offered all six Go gates (finding 77 closed)" "P4-T11, P4-G, P5-T8, P4-T14" \
    sh -c 'for s in vite-app astro-site go-api; do test -f seeds/$s.json && test -f seeds/$s/.github/workflows/ci.yml || exit 1; done && test -f seeds/vite-app/pnpm-lock.yaml && test -f seeds/astro-site/pnpm-lock.yaml && grep -q "^def place(name, target)" builder/seeds.py && grep -q "intake.add_argument(\"--seed\"" vesper.py && grep -q "^GO_BUILD = " builder/qa.py && ! grep -q "finding 77" builder/qa.py && grep -q "golangci-lint@" sandbox/Dockerfile && grep -q " gcc libc6-dev " sandbox/Dockerfile'
check "typed hand-off (P4-T9): builder/handoff_mcp.py is a standard-library MCP server over stdio with one tool, submit_handoff (summary, claims of text/label/evidence, optional changed and blocked; no reasoning field), writing only handoff.json; Claude Code and Codex declare typed_handoff and start it (mcp.HANDOFF) for a sandboxed worker only; the runner reads its claims for review.json (typed_claims) and falls back to the final message with a warning" "P4-G, P5-T1" \
    sh -c 'grep -q "^TOOL = \"submit_handoff\"" builder/handoff_mcp.py && grep -q "^def claim_lines(handoff)" builder/handoff_mcp.py && grep -q "    typed_handoff: bool = False" builder/brains/base.py && grep -q "typed_handoff=True" builder/brains/claude_code.py && grep -q "typed_handoff=True" builder/brains/codex.py && grep -q "^HANDOFF = Server(\"vesper_handoff\"" builder/brains/mcp.py && grep -q "^def typed_handoff(brain, launcher)" builder/brains/__init__.py && grep -q "    def typed_claims(self, attempt):" builder/runner.py && grep -q "^TOOL_HANDOFF_PROMPT = " builder/providers.py'
check "CI runs the gates (P4-T11): builder/ci.py reads a workflow and checks that ci.yml runs exactly the contract's command gates (a step per gate ID, word for word, never skipped; script and overlay gates stay out); the runner's vesper.ci and vesper.actionlint gates run first (runner_gates; in Git mode only actionlint, for a job that changes a workflow); Git mode lists the repository CI's gaps against ci.md as backlog advisories (record_ci_gaps), never editing it; actionlint pinned in the sandbox image" "P4-G, P5-T8" \
    sh -c 'grep -q "^def gate_problems(contract, text, later=frozenset())" builder/ci.py && grep -q "^def runner_gates(\*, git_mode, final, changed, candidate)" builder/ci.py && grep -q "^def rule_gaps(files)" builder/ci.py && grep -q "    def run_ci_gate(self, state, contract, candidate, directory):" builder/runner.py && grep -q "    def ci_review(self, contract, bundle):" builder/runner.py && grep -q "^def record_ci_gaps(root, gaps)" builder/decisions.py && grep -q "^ARG ACTIONLINT_VERSION=" sandbox/Dockerfile && grep -q "## How Vesper checks it (P4-T11)" team/knowledge/technical-lead/ci.md'
check "runs survive a sleeping Mac (P4-T13, finding 71): on macOS Runner.run holds caffeinate -i -s -w <its pid> until it returns (kept_awake in builder/process.py), a warning once when caffeinate is missing; run relaunches a candidate review that exited 124 with no reply once with the same limits (ReviewTimedOut), never a verdict or an attempt; a second timeout leaves it pending" "P4-G" \
    sh -c 'grep -q "^def kept_awake():" builder/process.py && grep -q "with kept_awake():" builder/runner.py && grep -q "^class ReviewTimedOut(BuilderError):" builder/runner.py && grep -q "\"retry_timed_out\": True" builder/runner.py'
check "every material choice put to the owner (P4-T14): the owner-decisions skill puts the stack (Go first), the framework (always), the Go API style and each capability's library (team/knowledge/technical-lead/capabilities.md) to the owner as one recommended set; a decisions entry may list packages, registries, recommended, alternatives, choice and seed (decision_fields, seed_rules in builder/planning.py); Runner.verify reads every package-manager file before build setup and the gates and sends back a direct dependency, alias, override, catalog entry, replace or registry no accepted decision approves (builder/dependencies.py, failure kind dependencies; Git mode only what the candidate adds); GOTOOLCHAIN=local is in GATE_FIXED_ENV; each seed manifest lists its decisions and start --seed drafts them as open" "P4-G, P5-T8" \
    sh -c 'grep -q "^def check(root, files, packages, registries, \*, baseline, git_mode=False):" builder/dependencies.py && grep -q "    def check_dependencies(self, state, candidate, proposed, base):" builder/runner.py && grep -q "^def seed_rules(value, plan):" builder/planning.py && grep -q "\"GOTOOLCHAIN\"," builder/contracts.py && grep -q "^def draft_decisions(data):" builder/seeds.py && grep -q "\"decisions\"" seeds/vite-app.json && test -f team/knowledge/technical-lead/capabilities.md && grep -q "## The recommended set" team/skills/owner-decisions/SKILL.md'
check "a run pauses for limits only between attempts (paused_for_limits, next_reset); the sandbox HOME is a tmpfs, so a CLI's session transcript ends with its container (P5-T9 to P5-T11 build on these)" "P5-T9, P5-T11" \
    sh -c 'grep -q "paused_for_limits" builder/runner.py && grep -q "def next_reset" builder/usage.py && grep -q -- "--tmpfs\", f\"{HOME}" builder/sandbox/__init__.py'
check "a limit is a pause (P5-T9): each adapter declares limit_hit (Claude Code reads its message; Codex and Gemini CLI None until a sample is recorded); a call stopped on a limit pauses (builder/pause.py: LimitReached, a 100 % ledger reading), is never an attempt or a verdict, keeps its work (a sandboxed worker's session folder at the adapter's session_mount) and resumes on the next run or round; run --wait and the planning commands' --wait sleep until the reset; draft-design and draft-checks keep a stopped round in .builder/rounds/ROLE" "P5-T10, P5-T11" \
    "$PYTHON" -B -c "
import sys; sys.path.insert(0, '.')
from builder.brains import ADAPTERS
from builder.pause import LimitReached, RESUME_PROMPT, ROUNDS, wait_for
import builder.runner as runner, builder.design as design, builder.qa as qa, vesper, build_local
from pathlib import Path
text = Path('build_local.py').read_text() + Path('vesper.py').read_text()
sys.exit(0 if callable(ADAPTERS['claude-code'].limit_hit) and ADAPTERS['codex'].limit_hit is None
         and ADAPTERS['gemini-cli'].limit_hit is None and ADAPTERS['claude-code'].session_mount == '/session'
         and ROUNDS == 'rounds' and 'stop_round' in Path('builder/design.py').read_text()
         and 'stop_round' in Path('builder/qa.py').read_text() and 'wait=args.wait' in text
         and text.count('wait_option(') >= 5 and 'def hold_review' in Path('builder/runner.py').read_text() else 1)"
check "planning-stage writers guarded, told their shapes, scoped safely (P5-T10): draft-design, draft-checks, review-plan, explore and spike call the reserve guard (builder/pause.py guard over usage.check_calls) before they start and take --ignore-limits; a change outside a round's scope is refused, named (refused) and kept in .builder/rounds/refused/, the rest copied; draft-design runs round_problems at the end of the round and resumes the designer with them up to FIX_ROUNDS times before copying; round 1 (sketch_round) is sketches only, light at 375 and 1280 px, with a distinct interaction per direction (validate_directions); draft-checks tells QA draft_depth and takes --task; the smokes pass guard=False (their own guard ran)" "P5-T11, P5-T13" \
    "$PYTHON" -B -c "
import sys; sys.path.insert(0, '.')
from pathlib import Path
from builder.pause import REFUSED, guard, keep_refused, staged_copy, fix_call
from builder.usage import check_calls
from builder.design import FIX_ROUNDS, SKETCH_TASK, round_problems, sketch_round
from builder.team import validate_directions
from builder.planning import draft_depth
text = Path('vesper.py').read_text()
writers = [Path(name).read_text() for name in ('builder/design.py', 'builder/qa.py', 'builder/planning.py',
                                               'builder/exploratory.py', 'builder/spike.py')]
sys.exit(0 if REFUSED == 'refused' and FIX_ROUNDS == 2 and 'Round 1 is sketches only' in SKETCH_TASK
         and all('guard(' in item for item in writers) and text.count('ignore_limits_option(') >= 6
         and 'drafting.add_argument(\"--task\"' in text
         and Path('builder/smoke.py').read_text().count('guard=False') == 3
         and 'guard=False' in Path('builder/smoke_jobs.py').read_text() else 1)"
check "README step 6 runs once per task on the final commit, through scripts/step6.sh (unit shards and the three replays in parallel, then ruff and the plan facts); dev-setup.sh installs CI's ruff pin and the design gates' browser modules (owner, 5 Dec 2026)" "every task" \
    sh -c 'test -f scripts/step6.sh && grep -q "ci_shard.py --shards" scripts/step6.sh && grep -q "replay_repair.py" scripts/step6.sh && grep -q "sh scripts/step6.sh" docs/plan/README.md && grep -q "RUFF_PIN=" scripts/dev-setup.sh && grep -q "AXE_PIN=" scripts/dev-setup.sh'
check "approve requires an approving plan critique at full/focused depth, or the owner's decision on each blocker (P2-T7)" "P2-T2, P2-T5" \
    grep -q "Independent plan critique must approve" builder/runner.py
check "review_plan decodes through the brain adapter (tolerant decoder; P1-T1, P1-T8)" "P3-T4" \
    sh -c 'grep -q "parse_result(brain, reply)" builder/planning.py && grep -q "return decode_provider_report(text)" builder/brains/base.py'
check "plan critique uses the review limits (P1-T3)" "P1-T7, P1-T8" \
    grep -q "timeout=review_timeout, response=response, schema=schema, max_turns=review_max_turns" builder/planning.py
check "review-plan, consult and repair-run take --brain (P1-T8)" "P5-T1, P5-T3" \
    sh -c 'grep -q "brain_options(plan_review, group=choice)" vesper.py && grep -q "brain_options(advice)" vesper.py && grep -q "brain_options(repair_run, reviewer=True)" vesper.py'
check "specialist evals call a brain adapter (--brain, default codex; P1-T8)" "P5-T4" \
    grep -q "command(args.brain, 'consult'" examples/specialist_evals/run_evals.py
check "fixture architecture revision matches the technical-lead role" "P1-G, P4-T7, P4-T6" \
    "$PYTHON" -B -c "
import json, sys; sys.path.insert(0, '.')
from builder.team import profile
plan = json.load(open('$PLAN_DIR/fixtures/pocket-todo/plan/planning.json'))
sys.exit(0 if plan['architecture']['revision'] == profile('technical-lead')['revision'] else 1)"
check "Vesper's CI: one run per PR commit, unit tests in 4 shards (scripts/ci_shard.py) on 3.11-3.14, macOS on push only, actions pinned to SHAs, ruff lint (P4-T10)" "P4-T11" \
    sh -c 'W=.github/workflows/checks.yml; "$0" -B scripts/ci_shard.py --shards 4 --list \
        && grep -q "scripts/ci_shard.py --shards 4 --index" $W && grep -q "if: github.event_name == .push." $W \
        && grep -q "ruff check" $W && test -f ruff.toml && ! grep -Eq "uses: [^ ]+@v[0-9]" $W' "$PYTHON"

check "stage smokes (P5-T22a): vesper smoke runs design-round, qa-draft and critique on bench/fixtures/ (builder/smoke.py); every fixture manifest is valid (problems()), budgets fail a smoke with the numbers, the ledger records each call's turns" "P5-T22b, P5-T23, P5-T13, P5-T4" \
    "$PYTHON" -B -c "
import sys; sys.path.insert(0, '.')
from builder.smoke import STAGES, problems
found = problems()
print(*found, sep='\\n')
sys.exit(1 if found or not {'design-round', 'qa-draft', 'critique'} <= set(STAGES) else 0)"
check "stage smokes on an approved run (P5-T22b): worker-components, worker-frontend, worker-backend, review, explore and export-ci (builder/smoke_jobs.py); each starts from the owner's own recorded approval in bench/fixtures/<project>/approval/ only while the inputs give its digest, never a new approval; only planner (P5-T13) is still to come" "P5-T23, P5-T13, P5-T4" \
    "$PYTHON" -B -c "
import sys, tempfile; sys.path.insert(0, '.')
from pathlib import Path
from builder import smoke
from builder.runner import Runner
from builder.smoke_jobs import JOB_STAGES, approved_run
ok = True
for manifest in smoke.fixtures():
    if manifest['stage'] not in JOB_STAGES:
        continue
    with tempfile.TemporaryDirectory() as temp:
        state = Runner(approved_run(manifest, Path(temp) / 'run')).state()
    ok = ok and state['digest'] == manifest['resolved']['record']['digest'] and state['confirmation']['confirmer'] in ('tty', 'macos-dialog')
sys.exit(0 if ok and set(JOB_STAGES) == {'worker-components', 'worker-frontend', 'worker-backend', 'review', 'explore', 'export-ci'}
         and set(JOB_STAGES) <= set(smoke.STAGES) and set(smoke.LATER) == {'planner'} else 1)"
check "vesper continue and plan readings (P5-T11): builder/steps.py names each next step with whose it is (next_step) and does only Vesper's own (advance, DO); the status-line hook (builder/statusline.py, offered by vesper setup) records only five_hour and seven_day into the ledger (source: statusline), read per limit by the guard and never calibrating; the estimate has a schedule in windows and days" "P5-T1, P5-T13, P5-T19" \
    "$PYTHON" -B -c "
import sys; sys.path.insert(0, '.')
from builder import statusline, steps, usage
row = {'kind': 'reading', 'account': 'claude', 'source': 'statusline', 'session': 9, 'week': 9, 'at': usage.now(), 'resets': {'session': usage.now()}}
sys.exit(0 if set(steps.WHOSE) == {'vesper', 'owner', 'planner', 'assistant', 'nobody'}
         and set(steps.DO) == {'draft-design', 'draft-checks', 'review', 'prove-checks', 'review-plan', 'run', 'explore', 'review-candidate', 'export'}
         and {name for name, _ in statusline.WINDOWS.values()} == {'five_hour', 'seven_day'}
         and usage.last_reading([row], 'claude', 'session') is row and usage.last_reading([row], 'claude') is None
         and usage.schedule({'claude': {'calibrated': True, 'session': [400, 450], 'week': [1, 2]}}, 25, None)['days'] == [2, 3] else 1)"
check "QA's session is prepared (P5-T27, finding 114): in a sandbox explore() installs the candidate's packages in QA's throwaway app/ through worker_dependencies.prepare as a job that owns only the go.mod files, so from the lockfiles only; the session gets the run's cache read-only; a failed preparation is a warning; a session cut off by its time limit after a complete report has its findings recorded" "P5-T13" \
    sh -c 'F=builder/exploratory.py; grep -q "from .worker_dependencies import prepare as prepare_dependencies" $F && grep -q "\"paths\": modules" $F \
        && grep -q "dependencies=cache)" $F && grep -q "code in (0, TIMED_OUT)" $F && grep -q "^PREPARED = " $F'
check "a promise is checked in the code (P5-T28, findings 117 and 121): the correctness lens, and the whole review where there are no lenses, get the changed source files (packet key sources) and PROMISE_SWEEP: a comment is no evidence of behaviour, and the line that keeps each promise is cited; after a code review Vesper warns about each listed file the correctness report names neither by path nor by an unshared file name; the warning never changes a verdict" "P5-T13" \
    "$PYTHON" -B -c "
import sys; sys.path.insert(0, '.')
from builder import review_gate as gate
report = {'evidence': {'correctness': 'src/a.ts:3 keeps it; I did not read b'}, 'findings': []}
source = open('builder/runner.py', encoding='utf-8').read()
sys.exit(0 if gate.PROMISE_LENSES == (None, 'correctness') and gate.not_covered(['src/a.ts', 'src/b.ts'], report) == ['src/b.ts']
         and 'packet[\"sources\"] = source_files(' in source and 'coverage_warning(packet.get(\"sources\", ()), code_review)' in source else 1)"
check "the regression gate in shards (P5-T24, finding 112): MAINTENANCE_GATE runs the frozen baseline suite in SHARDS processes at once, each on its own copy, and passes only when every shard passes and the shards ran each test of the suite exactly once (missing); REGRESSION_TIMEOUT stays 1800" "P5-T22b" \
    "$PYTHON" -B -c "
import sys; sys.path.insert(0, '.')
from builder.maintenance import MAINTENANCE_GATE, SHARDS
from builder.runner import REGRESSION_TIMEOUT
sys.exit(0 if SHARDS >= 2 and f'SHARDS = {SHARDS}' in MAINTENANCE_GATE and 'problems = missing(expected, ran)' in MAINTENANCE_GATE
         and REGRESSION_TIMEOUT == 1800 else 1)"
check "lighter gates (P5-T23, owner 13 Dec 2026): README has 'What a phase gate runs' (stage smokes, one smallest end-to-end run, the owner's judgements) and P5-G's paragraph names its stages, brief and judgements; README, both CLAUDE.md copies and /next-task hold the fourth merge condition (a task that changes a stage runs its smoke on the final commit); /phase-gate reads the gate section" "P5-G, P5-T13" \
    sh -c 'R=docs/plan/README.md; P=docs/plan/phase-5-doors-repair-release.md
        grep -q "^## What a phase gate runs$" $R && grep -q "^\*\*Phase gate (P5-G)" $P \
        && grep -q "^- Merge into .dev. yourself only when all four are true:" $R \
        && grep -q "4\. a task that changes a stage" $R \
        && for C in CLAUDE.md docs/plan/CLAUDE.md; do grep -q "only when all four are true:" $C && grep -q "4\. a task that changes a stage" $C || exit 1; done \
        && grep -q "vesper smoke STAGE" .claude/skills/next-task/SKILL.md && grep -q "README.s four" .claude/skills/next-task/SKILL.md && grep -q "What a phase gate runs" .claude/skills/phase-gate/SKILL.md \
        && ! grep -q "all three are true" $R CLAUDE.md docs/plan/CLAUDE.md'
echo
if [ "$fail" -eq 0 ]; then
    echo "All plan facts hold."
else
    echo "Some facts drifted. DRIFT on a task already marked done is expected (that task"
    echo "changed the code). DRIFT on a task still todo: see README.md, 'When the code has changed'."
fi
exit $fail
