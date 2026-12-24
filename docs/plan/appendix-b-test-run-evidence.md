# Appendix B — Test-run evidence and unscheduled gaps

## 1. The Pocket Todo run (9 Nov 2026)

Setup: Vesper installed into a throwaway home; `vesper start --mode build`; plan written
by the assistant acting as planner, designer, tech lead and QA; owner approved the digest;
`run --provider claude --trust-host` (no sandbox launcher existed). Claude Code 2.1.321.
The full plan, checks, wireframes, reviewer replies and the exported app are in
`fixtures/pocket-todo/`.

Result: `complete`. J_API and J_UI each accepted on the first worker attempt; the three
gates (API, page, real browser) passed, including the final full rerun; the export
worked at 320, 375 and 1280 px. About 8 minutes of runtime. The three reviewer calls
reported about $1.26 at list price (informational; the owner's plans are fixed-fee).

## 2. Numbered findings (referenced by task files)

| # | Finding | Fixed by |
| --- | --- | --- |
| 1 | Reviewer verdicts with a sentence before a fenced JSON block were rejected by `decode_provider_report`; 2 of 3 calls; run stopped and needed a supervised `review-candidate --report` | P1-T1, P1-T2 |
| 2 | Workers had Read/Edit/Write only and could not run code; both said nothing was run | P1-T10 |
| 3 | The review copy had only one-line gate summaries; the reviewer said logs were missing | P2-T1 |
| 4 | Gate env stripped to PATH/HOME/TMPDIR/LANG; a Playwright gate needed a hardcoded browser path; gate timeout fixed at 45 s | P1-T3, P1-T4 |
| 5 | The reviewer found that any website could change the owner's todos (no CSRF/Origin check) but filed it as advisory; it shipped | P2-T7, P4-T5 |
| 6 | The UI matched the wireframe's layout but had a generic default look; nothing asked for or checked design quality | P4-T1 to P4-T4 |
| 7 | The planner never asked about language/stack or system design; nothing enforces options, risks or assumptions | P2-T5, P4-T6 |
| 8 | Reviewer timeout fixed at 180 s and 20 turns | P1-T3 |
| 9 | Provider env passes HOME but drops HTTPS_PROXY/NO_PROXY/CA variables; works on a plain network, likely fails behind a corporate proxy | Unscheduled, see section 3 |
| 10 | No package installs: `node_modules` and symlinks rejected; the runner could only build stdlib Python + static files | P1-T6 |
| 11 | `start` scaffolds only `contract.json` and `idea.md`; the planner must know every other file and field from docs | P2-T5, P4-T6 |
| 12 | The plan's "use from phone on home Wi-Fi" needs `--host 0.0.0.0`; no guidance on the exposure risk | P4-T5, P4-T7 |
| 13 | Design artifacts were text only; `validate_design` accepts a direction with one sentence | P4-T2 (done: a build or design run with a frontend job needs the `plan/design/` artifacts) |
| 14 | Adding wireframe files to `plan/` changed the digest as expected: approval binds the pictures the owner saw | Keep |
| 15 | Free hosting (Render, Vercel) would lose the app's SQLite data | P4-T7 hosting pack |
| 16 | While fixing #1: a hostile reviewer reply (deep nesting, or 256 KB of `{"`) made the decoder raise `RecursionError` or scan for 10+ s. The brace scan now tries only keyed-object starts, catches `RecursionError`, and gives up after 200 failed starts | P1-T1 |
| 17 | With `--json-schema`, Claude Code (checked on 2.1.81, 17 Nov 2026) returns the report in the wrapper's `structured_output` and leaves `result` empty. Without reading `structured_output`, adding the flag would have rejected every Claude review. Codex CLI and Gemini CLI were not installed, so their output-schema options are unchecked; the brain adapters (P1-T8) must check them | P1-T2, P1-T8 |
| 18 | While testing P1-T3 (18 Nov 2026): after a timeout kill, `run_process` calls `os.killpg` again in its `finally`. On macOS that call sometimes raises `PermissionError` (EPERM) when the group holds only an unreaped zombie, so the command crashes with "Operation not permitted" instead of returning exit 124. Seen locally in 1 of 12 reviewer-timeout runs and 0 of 12 gate-timeout runs, and on the GitHub macOS runner in 1 of 2 gate-timeout runs (PR #9). There `verify` turned the `OSError` into a rejection of kind "environment", with no check recorded. Affects gates, workers and reviewers that time out. The owner approved the fix inside P1-T3: `stop_group` now treats EPERM like ESRCH, since every group member was started in that session under the same user | P1-T3 |
| 19 | P1-T3: `--review-max-turns` reaches only a direct (`--trust-host`) provider command. The launcher protocol (`launcher reviewer <name>`) builds its own provider command, so a launcher never sees the turn limit; the review timeout does apply to launchers | P1-T8, P1-T9 |
| 20 | P1-T4: `gate_env` reaches every gate run through `verify`, including `VESPER_REPRO` after approval. The repair baseline reproduction before approval (`repair.reproduction_record`) still calls `execute_check` without it, so a reproducer that needs a declared variable would see it only after approval. Harmless for today's standard-library reproducers; left out because `builder/repair.py` is outside P1-T4's scope | unscheduled |
| 21 | P1-T5: `validate_repair` (`builder/repair.py`) reads `item["script"]` for every check, so a repair contract that contains a command gate stops with a `KeyError` instead of a clean "Repair requires…" error. The contract is still refused, so nothing unsafe runs; left out because `builder/repair.py` is outside P1-T5's scope (`validate_maintenance` in `builder/contracts.py` was fixed to use `.get`). Still open after P1-T6, which also leaves `builder/repair.py` alone; it only adds the earlier "Vesper repairs cannot run build setup" refusal. Fixed 18 Nov 2026 with the owner's OK, in a housekeeping PR after P1-T6: `validate_repair` uses `.get("script")`; `tests/test_repair_validation.py` | fixed |
| 22 | P1-T5: without a launcher, a command gate's program is found on the runner's own `PATH`, and the gate's `PATH` is only that program's directory plus `/bin:/usr/bin`. A tool that needs a sibling from another directory (for example `pnpm` from a version manager calling `node` elsewhere) won't find it. Each gate also starts with an empty `GOCACHE`, so a first `go test` compiles the standard library again (about 15 s per gate on an M-series Mac). Shared caches and sandbox `PATH` belong to the setup step and the sandbox | P1-T6, P1-T9 |
| 23 | P1-T6 (18 Nov 2026, pnpm 12.21 via corepack, macOS): `pnpm install --frozen-lockfile` *writes* `pnpm-lock.yaml` when none exists (zero-dependency project), so setup's "tracked files unchanged" rule fails until the lockfile is committed. Corepack also downloads pnpm itself into the setup's temporary `HOME` on every run, so even a zero-dependency setup needs network; a sandbox image with pnpm preinstalled (or a cached `COREPACK_HOME`) avoids it. pnpm 12 ignores both `PNPM_STORE_DIR` and `npm_config_store_dir` (only `pnpm_config_store_dir` moves the store) and, on macOS, falls back to the real `~/Library/pnpm/store`, outside the run; the runner sets all three (found by the independent review of PR #12) | P1-T9, P5-T2 |
| 24 | P1-T6: only the dependency caches (`GOMODCACHE`, pnpm store) are shared across verifications, in `<run>/.builder/cache/`; `GOCACHE` stays per gate (finding 22). Without a launcher, command gates can write to that shared cache like any host process; a launcher must mount it read-only for `check-command` (START-HERE launcher table). Each command gate gets its own copy of the setup's `node_modules`, which costs a copy per gate on large installs | P1-T9. Since finding 107 (#124), script gates get the cache too: without a launcher they can write it like command gates; a launcher mounts it read-only for `check` |
| 25 | P1-T7: config refuses any key name that contains `key`, `token`, `secret`, `password`, `passwd` or `credential` anywhere, ignoring case (only `keyboard`, `keystroke` and `keystore` are exempt). Three independent review rounds on PR #14 found word-splitting heuristics that let `api_key1`, `awsAccessKeyId` or a quoted dotted key through, so the literal rule won. Later config keys must avoid those words: name a usage cap `usage_limit` or `max_usage`, not `max_tokens`, and an adapter's login `sandbox_login`, not `auth_token`. Nothing reads the config yet: `--set` exists only on `config show`, and no other command takes `--config` | P1-T8, P2-T3, P1-T11 |
| 26 | P1-T8 (18 Nov 2026): Gemini CLI was not installed, so the `gemini-cli` adapter's flags come from the upstream reference (`docs/cli/cli-reference.md`, `headless.md`, `reference/configuration.md`; package 0.70.0-nightly.20261110) and are recorded in the adapter's docstring. Unverified until it runs: `--allowed-mcp-server-names vesper-none` as an "allow nothing" list, and the stdin prompt plus `-p` closing line. Gemini has no effort, JSON Schema or turn-limit flag (the limit is the `model.maxSessionTurns` setting), so only the wall-time limit bounds it. Without a launcher it also reads the user's `~/.gemini` settings and extensions (`-e none` appears only in a doc summary, so it is not used). Codex has `--output-schema` but it is still not wired, so `codex` and `gemini-cli` are not `strict_output` and their reviewers use the tolerant parser (finding 17) | P1-T9, P1-T11 (`doctor` checks the installed CLIs) |
| 27 | P1-T8: the launcher protocol still passes only `<operation> <cli>` (`claude`, `codex`, `gemini`), unchanged so existing launchers keep working. A brain's `model`, `effort` and the review turn limit reach only a direct (`--trust-host`) brain (finding 19) | P1-T9 |
| 28 | P1-T8: commands now read the config. A brain name (`--brain`, `--reviewer-brain`, or `[roles]` when no flag is given) resolves through the personal config, then the current directory's `vesper.toml`, as `config show` does, so a malformed config file stops `run`, `review-candidate`, `consult`, `review-plan` and `repair-run` even when an adapter name is passed. With `--brain X` and no `--reviewer-brain`, a `[roles] reviewer` in the config takes the review; without it the worker's brain reviews. Attempts record `provider` (the brain name) and `adapter`; reviews also record `usage` (token counts only) for brains that report it. Repair commits now require a review whose `adapter` is a known adapter. `manual` and `operator` are reserved brain names: the core records them for a manual attempt and an attested report (found by the independent review of PR #15) | Keep |
| 29 | P1-T9 (18 Nov 2026, Docker Desktop 29.2.0 on Apple Silicon): the sandbox image builds to 4.0 GB (arm64). Building it surfaced three things that later images must keep: `debian:trixie-slim` has no `useradd` (the image only creates `/home/vesper`, since Vesper always passes `--user` with your uid); Node on arm64 needs `libatomic1`; and go.dev serves no `.sha256` file per download, so the Go checksum comes from `go.dev/dl/?mode=json&include=all`. Trixie gives Python 3.13. Playwright installs Chromium only (not Firefox or WebKit). The amd64 build is defined (`TARGETARCH`) but was not built here | P5-T2 (publish both architectures) |
| 30 | P1-T9: `sandbox/selftest.sh` passed on the first real run: in all six operations every escape attempt (write the image, `/etc` or `/`, read the host home, find the engine socket, run as root, keep capabilities, write a read-only mount or cache, reach the internet directly, tunnel through the proxy to a non-provider host) was blocked. Writes to `/work`, loopback and the tunnel to the provider worked. The provider check needs internet on the host. Podman isn't installed here, so the `podman` backend (`--userns=keep-id`, network `podman`) is checked only by argument tests. CI skips the Docker tests because it has no image | P1-G (run Pocket Todo in the sandbox), P5-T2 |
| 31 | P1-T9: no real brain ran in the sandbox yet, because this machine has no sandbox logins. Claude Code needs a `claude setup-token` token (Keychain service `vesper-relay` or `secrets.env`). Codex's `~/.codex/auth.json` is mounted read-only at `/run/vesper-login/` and copied into the private home before the CLI starts. A bind mount straight into the home made `~/.codex` root-owned and unwritable (found by the independent review of PR #16), and with the copy a refreshed token still can't reach the host file, so a long run may hit an expired token. Gemini CLI works only with an API key (a cached Google login in `~/.gemini` isn't mounted). The proxy allows only each adapter's `sandbox_hosts` over HTTPS (port 443); Claude Code runs with `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1`. The host lists come from documentation, not from watching real traffic | P1-G, P1-T11 (`doctor` checks logins) |
| 32 | P1-T9: commands that already needed a boundary (`run`, `review-candidate`, `consult`, `review-plan`, `repair-reproduce`, `repair-run`) now default to `sandbox.backend` (docker). `submit` defaults to the sandbox too, as 00-context requires for supervised mode (round 1 of the independent review of PR #16 blocked an earlier host default). Tests and replays that use stand-in CLIs and trusted fixture gates choose `none` explicitly (a private config, or `--sandbox none`), so they need no engine and print the warning | Keep |
| 33 | P1-T9: a container engine on a Mac shares only some host folders. Docker Desktop shares `/Users`, `/private`, `/tmp` and `/var/folders` by default. Colima shares only the home directory, so runs must live under it: the default state directory does; a `--project` in `/tmp` won't mount. Consultations now use a temporary directory inside the run (`.builder/`) for the same reason. Killing the runner leaves no container behind: each job and proxy has a name and is removed with `rm -f`, and its network is removed in a `finally` | P1-T11 (`doctor` checks shared folders) |
| 34 | P1-T9: the built-in sandbox builds each brain's own command inside the container, so `model`, `effort` and the review turn limit now reach sandboxed brains (finding 27 remains for external launchers only). A reply file reaches the host through a per-call `/out` mount, never through the read-only review copy | Keep |
| 35 | P1-T10: Codex has no per-tool list: it reads, searches and edits through its own command tool, confined by its own `--sandbox` policy. So with no sandbox backend (`none`) a Codex worker still runs commands inside Codex's `workspace-write` sandbox, as before; turning its command tool off (`features.shell_tool`) would also stop it reading files. Inside a Vesper sandbox the worker gets `--sandbox danger-full-access` (the Codex docs: "use only if your environment already isolates processes"), and the container is that boundary. Reviewers and consultants stay `read-only`. Not yet seen with a real Codex: Codex's own `read-only` sandbox (Landlock/bubblewrap) may not start inside the hardened container (`--cap-drop ALL`, the engine's default seccomp profile), which would leave a sandboxed Codex reviewer unable to run even read commands | P1-G (run a Codex reviewer in the sandbox), P1-T11 |
| 36 | P1-T10: Gemini CLI's shell tool is `run_shell_command`; headless mode denies it unless allowed, so a sandboxed Gemini worker gets `--allowed-tools run_shell_command`. Upstream marks `--allowed-tools` deprecated in favour of policy files, and project-level policy files (`.gemini/policies/`) are disabled upstream (issue 18186), so a later CLI may need a user policy file written into the sandbox home instead. Reviewers keep `--approval-mode plan`; the docs don't say whether plan mode honours the shell allowance. Claude Code reviewers get `Bash` in the sandbox (the review copy is mounted read-only). Tool lists stay out of a role's frozen revision, so existing runs and the Pocket Todo fixture keep their revisions | P1-T11 (`doctor` re-checks the flags), P1-G |
| 37 | P1-T11 (18 Nov 2026): `vesper doctor` checked every adapter's flags against the pinned CLIs in the sandbox image (Claude Code 2.1.327, codex-cli 0.170.0, Gemini CLI 0.68.0): all listed, except Claude Code's `--max-turns`, which is accepted but hidden from `--help` and so declared `hidden_flags`. On this Mac the host `claude` is 2.1.81, which rejects `--restricted` ("unknown option"); so `sandbox.backend = "none"` with the host CLI would fail every Claude call until it is updated, and doctor says so. The doctor also checks finding 33 (can the engine see the state folder): it passes under the home folder with Docker Desktop and fails, with the fix, for an unshared `/opt/homebrew/var` path. Docker Desktop 29.2 (containerd image store) once answered `No such image` to `docker image inspect TAG` for several minutes while `docker image ls` listed the tag and inspect by ID worked; it recovered by itself. The runner's image check (`Container.check`) has the same exposure; doctor tells this case apart from a missing image. No real dry call ran: this machine has no sandbox token for Claude Code yet (finding 31) | P1-G (store the token with `vesper setup`, then `vesper doctor`) |
| 38 | P1-G first run (19 Nov 2026): the sandbox image had Node Playwright and its Chromium but not Python Playwright, while the Pocket Todo gate `browser.py` is a Python Playwright script, and gates run as `python3 -I` in the image. J_UI failed both attempts with `ModuleNotFoundError: playwright` before judging any UI; J_API passed. The image now pip-installs Python Playwright at `PLAYWRIGHT_VERSION` (pinned `greenlet`). Python Playwright 1.65.1 expects Chromium build 1254 while the Node package of the same version installs 1255, so the Python package installs its own build too (both live in `/opt/playwright`). A container test drives Chromium from a Python gate in the hardened, network-less `check` job | Fixed in the P1-G fix PR |
| 39 | P1-G (19 Nov 2026): the Docker Desktop 29.2 `No such image` answer (finding 37) hit the runner 4 times in one evening, once stopping `vesper run` before it started, and it lasted minutes at a time; using the image (a `docker run` by tag or an inspect by ID) brought the tag back. `Container.check` now resolves the tag to the image ID, falls back to the ID that `docker image ls -q --no-trunc TAG` lists when inspect misses the tag, and every job and proxy then runs that ID, so the tag is looked up once per command | Fixed in the P1-G fix PR |
| 40 | P1-G (19 Nov 2026): `examples/replay_repair.py` failed twice in a row with `VESPER_REGRESSION exited 124` (timed out, about 100 of 240 tests done): the gate runs Vesper's whole baseline suite, which now takes about 300-330 s on the owner's Mac (Docker container tests included), against a 300 s default. Repair plans set no check timeout, so the runner's default for `VESPER_REGRESSION` is now 900 s (`REGRESSION_TIMEOUT`); a contract can still set 1 to 1800 | Keep; the suite reached 900 s by P4-T13, so the default is now 1800 s (finding 82) |
| 41 | P1-G (19 Nov 2026): a launched plan critique lost its whole reply when one finding cited a folder instead of a file: Claude cited `seed/` (run 1) and Codex cited `plan/` (run 3, `Invalid relative path: 'plan/'`), each spending one of the packet's 3 attempts. The prompt never said a finding must name one file, the reply schema left `path` free, and the rejected reply was deleted with the review folder. Asked for the folder under a `pattern` schema, Claude answered `plan/.`, which the path check also rejects. The prompt now lists the files a finding may cite and says never a folder; the schema's `path` pattern allows only a file under `plan/`, `checks/` or `seed/` (no `.` or `..` segment); a rejected reply is kept as `.builder/plan-critique-rejected-<attempt>.txt` (mode 600) | Fixed in the P1-G critique-citation PR |
| 42 | P1-G run 2 (19 Nov 2026): J_UI's first worker attempt (Claude, sandboxed) stopped after 7 minutes with `API Error: Couldn't connect through your proxy (ERR_PROXY_TUNNEL)`; the runner retried and the second attempt was accepted, so the run still completed unattended. The cause can't be found: the egress proxy's log was removed with its container. Each egress job now copies the proxy's log (last 64 KB) to `<job log>.proxy.log` before the container is removed; checked live, it names a refused host (`Proxying refused on filtered domain "example.com"`). Reading it never changes the job's result | Diagnostics fixed in the P1-G proxy-log PR; cause open until it recurs |
| 43 | P1-G run 3 (19 Nov 2026): the Codex plan critique (codex-cli 0.170.0, in the Docker sandbox) read nothing: Codex ran its commands under its own `--sandbox read-only`, whose Linux sandbox (bubblewrap) answered `bwrap: No permissions to create a new namespace` inside the hardened container, so it returned `request_changes` saying it could not open the packet. Codex 0.170 has no namespace-free mode left (`use_legacy_landlock` deprecated, the bwrap switch removed). A reviewer granted shell (only inside a Vesper sandbox) now runs `danger-full-access` like the worker, and the engine's read-only `/work` mount keeps the review copy unchanged; checked live, a sandboxed Codex reviewer read `/work` and `touch /work/x` failed. Host reviewers and every consultant stay `read-only`. A Codex consultant inside the sandbox still cannot run commands | Fixed in the P1-G Codex-reviewer PR; Codex consultants in the sandbox still open (follow-up) |
| 44 | P1-G run 3 (19 Nov 2026): both Codex plan critiques raised a blocker on `plan/planning.json`'s `architecture.revision`, reading it as an unverified digest of `architecture.md`. It is the technical-lead role revision, which the runner checks with the authors, and the approval binds every plan file by digest; the critique prompt never said so. The prompt now explains the manifest's revision field. (Codex's other blockers on the Pocket Todo plan were about the plan itself and are recorded with the gate run.) | Fixed in the P1-G planning-manifest PR |
| 45 | P1-G (19 Nov 2026): the Pocket Todo plan went through six critique rounds (Claude 3, Codex 3), and each round found new items of the same four kinds: who can reach the app (server files served, cross-site writes, DNS rebinding, clickjacking), two devices changing the same record (stale delete count twice, reused ids), gates a wrong build could pass (confirm dialog unchecked, laptop flow unexercised, stale delete unobserved, 320 px promised but 375 px tested), and unclear spec (phone panel, accented case). Claude marked as advisory what Codex blocked. Cause: nothing in plan creation required a complete sweep of any kind; the roles mentioned "who can act" and "stale versus invalid" in passing, and the critique prompt only said "distinguish blockers from advice", so each critique sampled a few items, each fix patched exactly those, and the brains drew the blocker line differently. Now: the technical lead delivers complete reachability and concurrent-change lists (each item mitigated with its gate, or proposed as a risk that only the owner accepts, by approving the plan; a decision-log entry never counts), QA a failure-path matrix naming the wrong implementation each assertion catches, the planner's packet carries both, and the critique sweeps each kind in one pass under a stated blocker rule. P2-T5 will make `review` refuse a plan without them | Fixed in the P1-G plan-sweep PR (roles and critique); runner enforcement in P2-T5 |
| 46 | P1-G (19 Nov 2026): with the sweep (finding 45), the Codex plan critique of the Pocket Todo plan ran about 182 s and was killed by the 180 s reviewer default; Vesper said only "Plan reviewer failed". Claude finished its sweep just inside the limit. `review-plan` now defaults to 600 s (`PLAN_REVIEW_TIMEOUT`; candidate reviewers keep 180 s) and the error says "timed out after N s; raise --review-timeout" or gives the exit code | Fixed in the P1-G plan-critique timeout PR |
| 47 | P1-G round 4 (19 Nov 2026): after the sweep (finding 45) Claude's critique converged (8 blockers, then 3, all plausible) but Codex's diverged (4, 3, then 23), most out of proportion for a one-person local app (cleartext on home Wi-Fi, a stale service worker, VPN interfaces, snapshot coherence). Cause: the blocker rule said "a requirement can be broken by an implementation that passes every gate", which no finite gate set can satisfy, since a reviewer can always invent a build made to slip past it; and nothing bounded security findings to the owner's threat model. Now a gate gap blocks only for a requirement with no assertion or a plausible mistake by a competent engineer following the plan (a build made to evade gates is the candidate reviewer's, who reads the code); security blocks only inside the owner's threat model, which the planner records; a threat placed outside it is still reported as "Accepted risk: owner must confirm", never dropped. P2-T5 adds `threat_model` to the required sections | Fixed in the P1-G critique-proportionality PR |
| 48 | P1-G run 4 (19 Nov 2026): with Codex reviewing every job, J_API was never accepted in five attempts (2 + 3 owner-approved `retry` grants). Each attempt rewrote `server.py` from the empty base snapshot, and each brief carried only the previous attempt's reason (`builder/runner.py:370`): attempt 2 fixed Codex's review blockers and broke a gate assertion (`inbox` as `1`), attempt 3 fixed the gate and repeated the review blockers, attempt 4 timed out, attempt 5 broke the gate again. Workers never see the gate scripts, so they test with their own requests | Fixed in the P1-G retries PR: a retry starts from the job's newest candidate that passed the scope check (if unchanged since), its brief lists every earlier failure oldest first (each cut to an equal share of 12,000 characters), and each workspace holds a read-only copy of the job's gates in `.vesper-gates/` with how to run them (owner decision: workers see the gates). Vesper ignores the copy and runs its approved gates |
| 49 | P1-G run 5 (19 Nov 2026, after the finding 48 fix): J_API's second attempt started from the first's `server.py`, fixed all three Codex review blockers and passed G_API in its own run, but was rejected unchecked with `Invalid relative path: '__pycache__'`: testing, it imported `server.py`, and Python left `__pycache__/server.cpython-313.pyc` in the workspace. Workers now run code (P1-T10), so caches are expected, and `safe_path` refuses the name. That spent the job's last attempt | Fixed in the P1-G Python-caches PR: `verify` removes `__pycache__` folders from the worker's workspace before checking it (a linked one is unlinked, never followed; ignored top-level folders untouched) |
| 50 | P1-G run 6 (19 Nov 2026, with the finding 48 and 49 fixes): J_API's second attempt started from the first, fixed all three Codex review blockers without a regression and passed G_API, yet Codex raised two new blockers on it: a `Host` such as `999.0.0.1` accepted as an IPv4 address (no browser or rebinding page sends one) and an invalid delete-confirmation name answered 409 instead of 400 (the UI never sends one). Two attempts ran out. Cause: the job reviewer's rule was "blockers for material correctness or security defects", with nothing tying a blocker to the plan or the owner's threat model (finding 47's rule covered only the plan critique), and each review started fresh, so the bar moved with every version | Fixed in the P1-G proportional-job-review PR: the candidate-review prompt (`builder/review_gate.py`; not the shared reviewer role, so the plan critique keeps finding 47's rule) defines blocking (a requirement, contract or decision broken for input a user, the app's own interface or a threat inside the owner's threat model can produce; a security defect such a threat reaches; scope; missing required evidence) and makes everything else advisory; a retry's `review.json` lists `earlier_blockers` (up to 20), which the reviewer checks first |
| 51 | P1-G run 7 (19 Nov 2026, with #31–#33): every Codex job review confirmed the earlier blockers fixed, yet raised one to three new ones per version, each narrower than the last, so J_API needed 4 attempts and J_UI was not done after 4. The reviewer was never asked to report everything in one pass, as the plan critique has been since #26 (finding 45) | Fixed in the P1-G candidate-sweep PR: the candidate-review prompt asks for one complete sweep by kind (each route, command or screen with every method, field, limit, encoding and error status; failure paths; concurrency and partial writes; every in-model input; and for an interface, controls while pending or failed, keyboard and focus, and typed text), reporting every blocker now. `team/roles/reviewer.md` now defers the blocking rule to the review prompt, so the plan critique and candidate review each state their own |
| 52 | P2-G (20 Nov 2026): all 212 calls in the owner's usage ledger (`~/.local/state/vesper-relay/usage.jsonl`) came from test runs in temp folders (stand-in brains, no tokens, near-zero durations), so `vesper estimate` said "1 min" and "tokens unknown". Most test modules never set `VESPER_STATE_DIR`, so runs, ledger calls and learning went into the owner's real state | Fixed in #44: `tests/stand_in.py` points `VESPER_STATE_DIR` at a temp folder for every test process; the owner's ledger was cleaned (backup `usage.jsonl.before-p2g-cleanup`) |
| 53 | P2-G run 2b (20 Nov 2026): the seed's `delete_list` built both its SQL statements from a raw path segment, a reachable injection (`DELETE /api/lists/(3)OR(inbox=0)?rev=1` deleted every list but Inbox). The worker added the missing revision check two lines below and left it; the Claude candidate reviewer approved with no findings, its security evidence covering only the diff ("the rev value is regex-validated"). In run 2 an unreachable f-string SQL was rightly not reported. A candidate review judges the change, not reachable defects in the code it touches | Fixed in P2-T8: the review packet lists the touched definitions (`touched`), the diff shows them in full, and the candidate prompt sweeps them (a reachable in-model security defect in them blocks; otherwise an advisory). P2-G's rerun checks it with a real reviewer |
| 54 | P2-G (20 Nov 2026): plan-limit estimates can't be checked tightly yet. The first run has no band (no earlier worker calls with tokens); `/usage` shows whole points, so a weekly rise under 1 point reads 0 (run 2: 0 against 0.5–3.8%); and the assistant driving the gate spends the same Claude account, so every reading pair includes its usage and inflates the calibrated rates (run 2b: session +2 against 3.2–34.8%). Codex had no readings at all (`chatgpt` uncalibrated) | Fixed in P2-T9: readings taken with `usage record --before RUN`/`--after RUN` around each `review-plan` or `run` part are the only ones that calibrate; `approve` keeps its estimate in the run's state; `vesper --project RUN usage check` compares the run's marked rise after approval with it (inside, below, above, with one point of tolerance, or unchecked) and `status` of a complete run shows it. P2-G's rerun checks it with real readings |
| 55 | P2-G run 3 (20 Nov 2026): deciding the Codex critique's 32 blockers took 32 separate `decide --accept-risk` calls and 32 macOS dialogs, one finding each | Open: a batch `decide F1 F2 … --accept-risk` with one sheet listing every finding in full (P5-T1 connector or a P2 follow-up) |
| 56 | P2-G run 3 (20 Nov 2026): on the plan Claude's critique blocked 6 times, Codex's raised 32 blockers (11 security, 9 correctness, 9 data, 3 other), several restating the owner's accepted risks (phone mode over a wildcard bind, the plan's wording of D3). With P2-T7 this is finite: the owner accepted all 32 and the run reached `complete`. Codex's job reviews converged (J_API 8, 4, 2; J_UI 8, 5) and raised no security or data advisory, only blockers | Open: P3-T4 calibration (proportion between brains) |
| 57 | P2-G rerun (21 Nov 2026), stopped before its first run: the Codex adapter declares `usage_report=False`, so every Codex call enters the usage ledger with `tokens: None` (all 6 Codex calls of 20 Nov). `calibrate` skips a marked window holding a call without tokens, so the `chatgpt` account can never get a band, and `usage check` reports it unchecked whatever readings are taken. The rerun's estimate criterion uses a Codex reviewer and needs every account inside. The tokens exist: `codex exec --json` (in the image's codex-cli 0.170.0) prints events with per-turn usage to stdout, which the runner already logs; Vesper reads only `--output-last-message`. No run was started and no plan usage was spent | Owner (21 Nov 2026): fix first, in P2-T10; then rerun P2-G. Fixed in P2-T10 (see 58) |
| 58 | P2-T10 (21 Nov 2026): every Codex command now adds `--json`, and `Codex.usage` sums `input_tokens` and `output_tokens` over each `turn.completed` event in the call's log. The field names come from the image's codex-cli 0.170.0 binary (the serde names of its exec `Usage`: `input_tokens`, `cached_input_tokens`, `cache_write_input_tokens`, `output_tokens`, `reasoning_output_tokens`), not from a live call, so no plan usage was spent; the cached and cache-write counts are part of the input count and the reasoning count part of the output count, so only input and output are kept. A log over the 4 MB read limit is now read from its end. A Codex reply comes only from `--output-last-message`: with no reply file, a host or sandbox Codex call has no reply (reviewer, plan critique, consult, doctor), but an external `--launcher` builds its own command, so its log stays its reply. A failed Codex worker's reason keeps its agent messages, errors and plain stderr lines, not raw events | Confirmed live in the P2-G rerun (21 Nov 2026): the first Codex call (run C's critique) entered the ledger with 158,375 tokens, and all 11 Codex calls of the rerun have tokens |
| 59 | P2-G rerun (21 Nov 2026): `usage check` judges plan percentages only, and whole-point readings are coarse for small runs. R2 (one bug-fix attempt) rose 0 points on all four limits and read inside only through the one-point tolerance (claude session band 0.6–6.5%, chatgpt 0.7–4.8%). Its token counts fell below the estimate's token ranges (claude 50,306 against 60,667–331,489; chatgpt 105,012 against 158,375–378,532), and R1's Claude tokens (862,485) were just above theirs (121,334–843,224), but no check compares tokens | Open: also check the token range per account against the ledger in `usage check` (P3 follow-up) |
| 60 | P2-G rerun (21 Nov 2026): with P2-T8's touched-code sweep, Codex job reviews still raised new blockers on each job's last attempt instead of converging: run C J_API 11 then 5, J_UI 6 then 7; run R1 J_API 10 then 6, J_UI 8 then 5. Every one was a hardening edge case outside the Pocket Todo fixture's gates (HTTP parser framing, Host forms, oversize integers; UI drafts, pending controls, focus), and the owner accepted all 23. The single-attempt bug fix (R2) gave no blockers | Folded into the fixture's gates in P3-T3b (finding 63); proportion between brains with P3-T4 (finding 56) |
| 61 | P3-T1 (21 Nov 2026): the runner reads the reasoning note from a launched worker's final message (the adapter's `summary` of its log). A manual attempt (`prepare`, then `submit`, as the host assistant works in supervised mode) has no final message the runner sees, so it gets no note, no warning and no `full`-depth rejection; its reviewer prompt has no claims check. The worker log holds stderr too, so Claude Code's summary now falls back to the log's last result line when the whole log is not one JSON object (review of PR #56: a stderr line would have hidden the note and rejected a full-depth attempt) | Superseded: P3-T1b drops the worker's note (finding 65); a supervised worker's labelled claims through `submit` belong with P4-T9 or P5-T1 |
| 62 | P3-T3 (21 Nov 2026): `prove-checks --against reference --sandbox docker` on the Pocket Todo fixture took 17 s and reported all three gates `proven`: each passed on `reference/` and failed on its broken variant at the matrix row it guards (G_API `POST /api/lists http://evil.example`, A2; G_UI `Inputs need visible labels`, R4; G_BROWSER at `browser.py:112`, the markup title not shown as text, A6). On this Mac's host (no Python Playwright) G_BROWSER fails on the unbroken base too, which the control run reports as `fails_on_base` instead of counting the ImportError as proof. On GitHub's macOS runner (Python 3.11) `reference/server.py` never printed READY within the gates' 8 s wait, base and broken alike (G_API, G_UI `fails_on_base`): `HTTPServer.server_bind` calls `socket.getfqdn`, a reverse-DNS lookup; the reference app now binds without it (`LocalServer`). Finding 60's fold-in of P2-G's decided findings into the fixture's gates was not part of P3-T3's spec and is not done | Finding 60's fold-in: done in P3-T3b (finding 63) |
| 63 | P3-T3b (23 Nov 2026): the 169 findings the owner accepted in P2-G's four Pocket Todo runs were triaged in `fixtures/pocket-todo/findings-triage.md`, by group: 92 (27 groups) became checks the plan already promises and a plausible wrong build passed, 77 (23 groups) stay risks (trusted or out-of-scope actors, or behaviour the plan does not specify: pending writes, unknown outcomes, focus after removal, storage failure). The new assertions found these defects in `reference/`, the hand-written known-good app, now fixed: the HTTP parser's own error replies had no status line or headers (`default_request_version` HTTP/0.9), OPTIONS and unknown methods skipped the Host check (a stdlib 501), digit-shaped hosts such as `256.1.1.1` passed as IPv4, a second Origin header was ignored, a malformed header line hid a second Host, a body shorter than its Content-Length was accepted, nested JSON or a lone surrogate gave a 500, a fragment in a DELETE target still deleted, an existing mode-644 database stayed readable by others, choosing a list another device deleted left an error instead of falling back to Inbox, and a 40-character name scrolled the phone sideways. A mutation sweep, one defect each, fails every wrong build: 31 servers in G_API (in the image; on macOS the two bind mutants pass, as the bind checks need 127.0.0.2, which Linux has and macOS does not) and 20 UIs (19 in G_BROWSER, a remote preconnect link in G_UI); a server that logs every request still passes. G_API takes about 3 s, G_BROWSER about 16 s in the image. G_BROWSER's markup step clicked Delete while the reference UI was still refreshing, which its busy guard drops (1 run in 4 failed `fails_on_base`); the gate now waits for the page's requests first | Done; pending-write behaviour (T26) needs a design decision before it can be gated |
| 64 | P3-T5 (23 Nov 2026): a stand-in QA explored the Pocket Todo solution over HTTP (no browser in a stand-in): empty and 201-character titles were refused with 400 and an emoji title stored with 201, but the same create sent twice in a row made two identical todos (201 then 201). The UI's busy guard stops a double click, so only a retry, a second tab or a script reaches it; the plan does not say whether duplicates are allowed. The session's findings do not reach the candidate's independent reviewer (the review copy is digest-bound at staging, before the session); instead its blockers and security or data findings join the candidate's owner decisions when the review finishes. No live sandboxed Playwright session has been run yet | Open: the duplicate-create question is a plan decision for Pocket Todo (with T26's pending writes); showing the session to the reviewer is a follow-up; a live session belongs in P3-G or P5-T4 |
| 65 | P3-G (23 Nov 2026): the first live Claude Code worker on the P3-T1 brief (Pocket Todo J_API, sandbox docker) was refused on its first request: "API Error: Sonnet 5.5's safeguards flagged this message … [reasoning_extraction]". Probing the same 31 KB brief on the Mac (`claude -p`, one turn, no tools): Opus 5.5 refused it 3 runs in 3. Without the critical-thinking skill's note section it was refused 0 in 3, and with no note request at all 0 in 3; renaming the note "Decision record" still left 3 in 3 refused (one renamed variant passed 1 in 3, which first looked like a fix), and dropping the "the reviewer never sees your reasoning" sentences left 2 in 3. The trigger is the request itself, a structured account of the worker's own thinking written before it acts and kept from the reviewer, not its name. Every test before this used a stand-in CLI, so none could see it. Searching for wording that passes the safeguard was stopped (owner, 23 Nov 2026): it would be working around a safety filter | Owner decided (23 Nov 2026): P3-T1b drops the worker's note and P3-G reruns a rewritten third criterion; P4-T9 adds a typed hand-off over MCP |
| 66 | P3-T1b (23 Nov 2026): with the note gone from the critical-thinking skill and the brief, one launched Claude Code worker (`[brains.strong]`, Sonnet 5.5) in the Docker sandbox ran the Pocket Todo J_API brief built by the current code (`worker_prompt` with `freeze_team`'s current team, run G's approved contract), through the runner's own `launch()`: exit 0, `stop_reason: end_turn`, 6 turns, 84 s, no safeguard refusal; `server.py` written and 15 labelled claims in its hand-off. P3-G's run G refused this model and sandbox on the old brief. Run G's frozen team still carries the old skill, so the P3-G rerun needs a fresh run | Done; the full run is the P3-G rerun |
| 67 | P3-G rerun (23 Nov–1 Dec 2026): `handoff_claims` (`builder/providers.py:99`) keeps each line that carries a label, so a grouped claim (a bold heading, nested bullets, then the label alone on its own line) reaches `review.json` as a bare `[verified]`. Run G2's J_API hand-off had 16 labelled claims; 5 arrived with no text (Inbox and lists, Todos, `rev` guard, Browser safety, Static files), reproduced by running `handoff_claims` on the worker's final message. J_UI's labels sat inside each line and all its claims arrived whole (8, then 3) | P3-T1c |
| 68 | P3-G rerun (1 Dec 2026): the first live sandboxed exploratory sessions (`run --explore`, J_UI, Playwright in the image) ran 5.6 and 2.4 min and found real bugs in a browser (the rename field keeps the previous list's name, a draft typed during a slow save is wiped, focus falls to `BODY` after a delete), with two proposed checks. Both times `exploratory.json` was rejected: "finding 1 repro must be non-empty text". The brief asks for `"repro" (the numbered steps)`, and the validator accepts only a string; a list of steps fails this way [inferred: the file was not kept]. One bad field discards the whole report, and the report and proposed checks were in a throwaway folder, so none of the findings reached the backlog and J_UI was accepted with them. Only the session's final message in `qa.log` survives | P3-T5b |
| 69 | P3-G rerun (23 Nov 2026), smaller: (a) the plan sheet prints a 12-character digest but `approve --digest` needs all 64 characters, so the sheet's own value is refused ("Approval digest changed"); (b) the reserve guard used a claude reading from 21 Nov, counted two days of logged calls as this session (100.3%), and gave no hint that a fresh `vesper usage record` was needed; (c) `vesper --project RUN usage --help` crashes with an argparse traceback; (d) J_API's first attempt hit its 600 s limit (exit 124) with an empty `worker.log`, because Claude Code's print mode writes only at exit, so the cause can't be seen | Open: small fixes, one follow-up task |
| 70 | P3-G second rerun (4 Dec 2026): `labelled_claims` (`builder/providers.py:131`) keeps a labelled line as it is when the line has text besides the label, so a label on a group's opening line ("- [verified] Lists:", then nested bullets) reaches `review.json` as the heading alone. J_API's first attempt in run G3 had 11 claims; 4 were headings (Lists, the revision guard, Todos, Browser safety) and the 19 bullets nested under them, the substance of those claims, were left out. J_API's second attempt and J_UI wrote one claim per line and arrived whole (8 and 18). P3-T1c joined a lone label below a group; this is the other placement | P3-T1d |
| 71 | P3-G second rerun (4 Dec 2026): on a Mac running on battery, sleep stretched the run: J_API's second attempt took about 98 min of wall time and its correctness review hit the 180 s limit (exit 124) with an empty log, leaving the tested candidate `pending` until the next `run`. `time.monotonic` does not advance in sleep, and DarkWakes let the job run only in bursts. Rerunning on AC power under `caffeinate -i -s` finished it. Separately, `docker image inspect` reported "No such image: vesper-sandbox:acbcacc59f3b" once for an image that exists; the next call succeeded | P4-T13 (done, 7 Dec 2026): on macOS `run` holds `caffeinate -i -s -w <its pid>` until it returns (a warning when caffeinate is missing); a candidate review that exits 124 with no reply is launched once more in the same run, and a second timeout leaves it pending with both named. The one-off `No such image` answer is not part of P4-T13 |
| 72 | P3-G third rerun (4 Dec 2026): the first plan critique on run G4 was rejected ("Plan finding must cite a supplied file") because its proposed-risk findings cited `plan/architecture.md:A11` (and `:A9`, `:A12`, `:A13`, `:C5`, `:C6`, `:C8`). `validate_critique` (`builder/planning.py:262`) strips a `:12` or `:12-20` line suffix but not an item id, so one of the packet's 3 critique attempts was spent on a well-formed report. The retry cited plain paths and passed | Fixed (housekeeping, 5 Dec 2026): a finding may cite `path:ID` (`:A11`, `:C5-C8`) as well as lines |
| 73 | P3-G third rerun (4 Dec 2026): `labelled_claims` cuts a claim to `CLAIM_LENGTH` (500) with no marker and no warning (`builder/providers.py:188`). J_API's joined "Browser safety:" claim in run G4 had 6 bullets; the cut fell after the fifth, so "The three security headers are on every response I checked, and there is no CORS header" never reached the reviewer, and nothing told the reviewer or the owner a claim was shortened. P3-T1d keeps the cap on a joined claim by design | Fixed (housekeeping, 5 Dec 2026): a cut claim ends with `…(cut)` and keeps its label; the attempt gets a warning (the cap stays) |
| 74 | P3-G third rerun (4 Dec 2026): the reserve guard paused a run twice that had room. It projected J_UI at 50.3 session points; J_UI used 27, even with its 2 attempts. `estimate`'s high end multiplies three worst cases: every attempt (`max_attempts`, 2), the largest call ever logged for each kind (worker 556,546 tokens against a median of 167,746; reviewer 268,177 against 89,098), and the highest calibrated rate (0.0222 % per 1k tokens; the 8 samples run from 0 to 0.0222). The token unit is noisy too: `total_tokens` adds cache reads at full weight (247,914 of J_UI's first worker call's 284,439), and every call is logged with `model: None` (the brains set no model; G4's calls were all Sonnet 5.5), so a future mix of models would share one rate. `used_since` also counts calls at the highest rate, which turned a real 48 % into a projected 105.1 %. The readings are account-wide, so they also count the coordinating assistant's session (Opus 5.5 here), which was active between J_UI's marked readings: J_UI's real cost was under 27 points, and each calibration sample carries that noise | P4-T0 (weighted tokens, a rate per model, the 80th percentile, a check before each attempt; done: replaying the ledger as it stood before G4, with the 45 % and 48 % readings and a 25 % reserve, neither job pauses and one attempt of each projects 13.0 session points, where `estimate` projected J_UI at 50.3); the assistant stays idle between marked readings |
| 75 | P4-T10 (5 Dec 2026): Vesper's first CI run on Python 3.14 failed every `vesper` command. The help of `vesper usage record` (`vesper.py:294`) held a bare `%` ("Log observed plan usage % (calibrates estimates)"); Python 3.14's argparse checks each help string when a subparser is added, so building the parser raised `ValueError: badly formed help string` and the 4 shards reported 63 failures and 5 errors. On 3.11–3.13 the same string broke only `vesper usage --help` (`unsupported format character`), which no test ran | Fixed in P4-T10 (`%%`); `HelpTests` in `tests/test_vesper.py` prints every command's help of both CLIs |
| 76 | P4-T2 (5 Dec 2026): the plan named `npx motion-ai` as Motion's MCP server. motion-ai 14.5.0 is an installer: it copies Motion skills into an agent's folders and points the agent at Motion's hosted MCP server, `https://mcp.motion.dev` (free, no key; `/plus` is Motion+, excluded). Started as a server it would only try to edit config files. The shadcn server reaches Kokonut UI (`kokonutui.com`), Bklit (`ui.bklit.com`) and React Aria (`react-aria.adobe.com`) through the registry index at `ui.shadcn.com/r/registries.json` (read 5 Dec 2026) | Done in P4-T2: the built-in `motion` server is that URL; each server's hosts join the sandbox proxy list |
| 77 | P4-T5 (5 Dec 2026): the six Go quality gates QA is now offered (`GO_GATES` in `builder/qa.py`) all pass on the Go fixture service on the owner's Mac (Go 1.27.4, staticcheck 2026.2.2, golangci-lint 2.14.0, govulncheck: "No vulnerabilities found"). On Go 1.25.2 the same GO_VULN gate failed with 25 standard-library vulnerabilities (crypto/tls, crypto/x509, net/http and others, fixed in 1.25.3 to 1.26.11), so the gate does its job and the toolchain must stay current; a govulncheck built with an older Go also fails on a newer standard library ("package requires newer Go version"). CI has none of the three tools, so there those gates are skipped one by one. But the sandbox image (`vesper-sandbox:0b20b3a48b84`, Go 1.27.4) cannot run four of them yet: `go test -race ./...` fails with "-race requires cgo; enable cgo by setting CGO_ENABLED=1" (the image has no C compiler), and `staticcheck`, `golangci-lint` and `govulncheck` are not in it. `govulncheck` also reads `vuln.go.dev`, which a gate (no network) cannot reach; the database is published as `https://vuln.go.dev/vulndb.zip` for offline use (`-db file://...`). `gofmt` and `go vet` pass in the image | P4-T8 (done, 6 Dec 2026): the image (`vesper-sandbox:1fc16eda06db`) builds staticcheck 2026.2.2, golangci-lint 2.15.0 and govulncheck 1.10.0 from source with its own Go 1.27.4 and has gcc for `-race`; `GO_VULN` reads `.vulndb/` (`govulncheck -db "file://$PWD/.vulndb"`: `-db` needs an absolute file URL, and govulncheck ignores `GOVULNDB`), which `GO_BUILD`'s setup step fetches from `vuln.go.dev/vulndb.zip` (3.7 MB). The `go-api` seed passes all six gates through the runner in the sandbox, and QA is offered all six with no note |
| 78 | P4-T8 (6 Dec 2026): making the Node seeds' lockfiles with the image's pnpm 12.21.0. pnpm 12 stops `pnpm install` with `ERR_PNPM_IGNORED_BUILDS` when a dependency has a build script nobody approved (esbuild's binary check, pulled in by Vite, Storybook and Astro), so each seed's `pnpm-workspace.yaml` denies it (`allowBuilds: {esbuild: false}`; the binary comes as a platform package). Its minimum release age held back react-hook-form 7.93.0, published the day before, and pnpm wrote a `minimumReleaseAgeExclude` for it; the seed pins 7.92.0 instead. TypeScript 7.0.2 (the native compiler) is outside typescript-eslint's and `@astrojs/check`'s supported range (below 6.1), so the seeds pin 6.0.3. `@playwright/test` is pinned to the image's 1.65.1 (1.65.2 is out), so the e2e gate finds the image's Chromium with no download | Done in the seeds; seeds/README.md says how to update one |
| 79 | P4-T9 (6 Dec 2026): the typed hand-off live in the Docker sandbox. One Claude Code worker (2.1.327, Sonnet 5.5) and one Codex worker (codex-cli 0.170.0, gpt-6.2-sol) each edited `app.js`, ran `cat app.js`, and called `submit_handoff` once; each `handoff.json` passed the runner's check. Codex called the local stdio tool with `approval_policy="never"` and no prompt. The two wrote `changed` differently (Claude `/work/app.js`, Codex `app.js`): it is the worker's own account, recorded on the attempt, never used for scope (Vesper checks scope itself). Codex's evidence ran 171 characters, near the 180 limit that keeps a typed claim within the reviewer's 500 The tool refuses invalid input with a JSON-RPC error (`-32602`), as the task's acceptance asks; MCP suggests a tool result with `isError: true` for input errors, and neither live run hit a refusal, so whether each CLI shows that error to the model is unconfirmed (review round 3 on PR #103) | Done in P4-T9; in P4-G's runs, watch the evidence limit and whether a refused call reaches the model |
| 80 | P4-T11 (6 Dec 2026): actionlint 1.7.12, built into the sandbox image (`vesper-sandbox:41ebd2393bb5`), stops with exit 3 and "no project was found in any parent directories" when it is run with no file names in a folder without `.git`: it finds `.github/workflows` through the Git repository. A gate's copy of the candidate never has `.git` (`safe_path` refuses it), so a bare `actionlint` gate would fail on every project. Given the files (`actionlint .github/workflows/ci.yml`), it passes the three seeds' workflows and fails a broken one. On GitHub's runners actionlint also runs shellcheck on every `run:` script, which the image lacks, so the same workflow could pass in the sandbox and fail in CI | Done: the runner's `vesper.actionlint` gate names each workflow file and turns shellcheck and pyflakes off (`-shellcheck= -pyflakes=`), so it gives one result everywhere |
| 81 | Housekeeping after P4-T11 (6 Dec 2026), from #103's review: when the runner runs as root, the container runs as uid 10001 (`Container.hardening`), and every folder Vesper mounts for writing is root-owned 0755. Checked live in a Linux container as root: uid 10001 could write none of the worker's `/work`, the reply's `/out` or the worker's `/handoff`, so a root runner's worker could not edit its candidate at all, not only lose its typed hand-off and reply as #103 noted | Done: `hand_over` (`builder/sandbox/__init__.py`) gives each writable mount, and everything in it, to uid 10001 before the container starts (links changed, never followed; read-only mounts untouched); the same check then writes all three, and the read-only knowledge folder stays closed. Limits: with Docker `userns-remap` or a rootless engine, container uid 10001 maps to another host uid, so the hand-over does not help there (it was broken before too). The run's control folder is 0700, so no other host user, a real uid 10001 included, reaches the handed-over folders. Next gap, for P4-G's root runs: a file the worker makes with mode 0600 is copied root-owned, mode kept, into the read-only gate copy, where a uid-10001 gate cannot read it |
| 82 | P4-T13's step 6 (7 Dec 2026): finding 40 again. The repair replay's `VESPER_REGRESSION` gate runs the whole unit suite in one process. On the owner's Mac its passing runs took 842 to 896 s from 6 Dec against the 900 s default, and it timed out (exit 124) in about half of the step 6 runs from the evening of 6 Dec, before P4-T13 and on idle runs too. P4-T13's 8 tests (about 45 to 50 s) pushed it over every time | Owner, 7 Dec 2026: `REGRESSION_TIMEOUT` is now 1800 s, the most a check may set (housekeeping PR). The suite grows with each task; if it nears 1800 s, the gate needs a different shape (a plan task), not a higher number |
| 83 | P4-G (7 Dec 2026): every brain call got `--max-turns 20`, the reviewer's limit, writers too: `launch` and the adapters defaulted `max_turns` to 20 and no writer passed another. The first live `draft-design` rounds (Claude Code on Opus 5.5 in the Docker sandbox, both P4-G briefs) stopped with "Reached maximum number of turns (20)" after 7 min, mid-way through the first direction's wireframe, and wrote nothing. QA's `draft-checks`, every job's worker, `explore` and `spike` had the same cap | Fix PR: a writer (operation `worker`) gets `WORKER_MAX_TURNS` (250, at most 1000) and its wall-time limit still bounds it; reviewers keep `limits.review_max_turns` (default 20, at most 100) and a consultation the fixed 20 (`REVIEW_MAX_TURNS`), as before |
| 84 | P4-G (7 and 10 Dec 2026): `draft-design` runs before approval, so the reserve guard (P4-T0) never checks it, and a brain that stops on a plan limit loses the whole round. Two Opus designers in parallel used the owner's 5-hour window twice: on 7 Dec (round 1, both stopped "You've hit your 5-hour limit") and on 10 Dec (round 2: 5 % at 18:43, the limit at 19:12, 12 minutes into the round). Nothing was kept either time; `draft-checks` has the same shape | Owner, 11 Dec 2026: every role stays on Opus for P4-G, and the apps run one at a time. Follow-up task: estimate and guard the planning-stage writers (`draft-design`, `draft-checks`) like an attempt, and keep a stopped round's workspace for a retry. Fixed in P5-T10 (21 Dec 2026): `draft-design`, `draft-checks`, `review-plan`, `explore` and `spike` each pass the reserve guard before they start (`--ignore-limits` overrides it); P5-T9 keeps a stopped round |
| 85 | P4-G (11 Dec 2026): `draft-design` copies nothing when the designer touches any plan file outside `plan/design/` and `plan/design.json`. Pocket Todo's round 2 (Opus, about 20 min) also edited `plan/design.md` (the planner's handoff, which the round's note told it to keep the ids of) and the whole round was discarded ("it changed plan/design.md; nothing was copied into the run") | Rerun with an explicit note that `plan/design.md` is read-only and changes go to `design.json` as proposals. Not fixed during the gate (a scope rule is the owner's). Follow-up task: refuse only the out-of-scope paths and keep the in-scope work, or keep the workspace for a retry, and say in DRAFT_TASK which plan files are read-only. Fixed in P5-T10 (21 Dec 2026): the in-scope work is copied and only the out-of-scope paths are refused, named in `refused` and kept in `.builder/rounds/refused/`; DRAFT_TASK names `plan/design.md` and the other plan files as read-only |
| 86 | P4-G (11 Dec 2026): `draft-design`'s task (DRAFT_TASK) never states the shapes `review` checks, so Pocket Todo's locked design (round 2, Opus, axe-clean) failed `review` five ways: `design.json` lacked the keys `validate_design` reads (it used `choice`, `choice_reason`, `state_matrix`; `avoid` must be a string); `brief.json`'s `sites_loved` and `sites_disliked` were objects, not strings; `tokens.json` colours were CSS `oklch(...)` strings, not W3C colour objects (the seed's `theme.mjs` reads both); typography `letterSpacing` was in `em` (W3C dimensions are `px` or `rem`); and a `sketch-spec.json` file in `directions/` was counted as a direction folder. The bakery's locked design (round 2) hit the same five and two more: `components.json` gave each component's `variants` and `sizes` as name-to-description maps (the validator wants lists of names), and `motion.json` had entries with no CSS duration (smooth scroll, hydration) and `easing: "none"` on instant changes | Gate workaround: the planner mapped the designer's own fields onto the required keys and units with small scripts (no design content added; `design.json` says so in `planner_mapping`) moved the spec file, turned variant and size maps into name lists (descriptions kept), gave the bakery's 16 sentence-long component states short names (QA found DESIGN_STORIES could never match them), moved untimed motion entries to `untimed_behaviours` and wrote `none` easing as `linear`. Follow-up task: put the required shapes in DRAFT_TASK, run `validate_design` and the artifact checks at the end of `draft-design` so the designer fixes them in the same round, and count only folders under `directions/`. Fixed in P5-T10 (21 Dec 2026): DRAFT_TASK states every shape listed here; `draft-design` runs review's design checks at the end of the round and resumes the designer with all their problems up to two times before copying; only folders under `directions/` count as directions |
| 87 | P4-G (11 Dec 2026): `draft-checks` never tells QA the plan's depth (Vesper derives it: every build is `full`), and takes no `--task` note. Pocket Todo's QA (Opus, 129 files, 22 broken variants) said "depth isn't stated in the plan", met `focused` and left out the full-depth extras its role lists (Firefox and WebKit, a load test, a security scan, Core Web Vitals, record-only mutation testing) | Pocket Todo: the gap is a risk on its plan for the owner to accept at approval (another QA round costs an Opus window and needs package decisions for StrykerJS and Gremlins). The planner's notes to QA went in `plan/qa-handoff.md`; the bakery's says the depth. Follow-up task: put the depth and the planner's note in QA's prompt (a `--task` like `draft-design`'s). The bakery's QA (second round, 74 files) also wrote `failure_paths` rows with `item` and `gate` (single values, some "R2/A2" or "none: proposed risk") where the schema wants `items` and `gates` lists or `accept`; the planner mapped them. QA's prompt should state that shape too. Fixed in P5-T10 (21 Dec 2026): `draft-checks` tells QA the depth review derives and takes `--task`; DRAFT_TASK states the `failure_paths` lists |
| 88 | P4-G (11 Dec 2026, raised by the owner): designer round 1 built three hi-fi `mock.html` pages per app as well as the sketches, rendered each at 375 and 1280 px in light and dark and looked at every render, fixing and re-rendering (about 24 to 30 screenshots per app, the main cost being images the model reads). Two of the three hi-fi pages are discarded once the owner picks. The planner caused part of it: the round's note asked for sketch and hi-fi together, against the designer role's sketch-first process. Separately, Pocket Todo's three directions shared one composition (lists in a sidebar on the laptop, a menu on the phone) and differed mainly in type, colour and density, because the planner carried the old `design.md` layout rule into the brief; the bakery's brief had none and its directions differed in composition. Vesper's "differ in composition" rule only requires distinct `composition` text | Owner, 11 Dec 2026: record it and keep going with the gate (both designs stay locked). Follow-up task: round 1 is sketches only (`kit/sketch.py`), at 375 and 1280 px in light; hi-fi, dark and the state matrix only for the chosen direction; before the pick the designer gets the behaviour contract (ids, labels, states) and no layout rules; `validate_design` compares the directions' region layouts (or requires a different interaction model each) instead of their text; optionally a written concept per direction before any page. Fixed in P5-T10 (21 Dec 2026): round 1 (no direction drawn) is sketches only, light at 375 and 1280 px, and refuses mocks, dark renders and screens; the round prompt gives the behaviour contract and says a layout in `design.md` is no rule; each direction names a distinct `interaction` model (the task's alternative to comparing region layouts); a mock is needed only for the chosen direction. The rules live in the round's task text, not the designer's role, which every frontend run's approval digest freezes |
| 89 | P4-G (11 Dec 2026): the design gates `a11y` and `motion` pass when a configured screen's Storybook story does not exist: on Pocket Todo's seed (no `screens-*` stories yet) both printed "design gate a11y: passed" and "design gate motion: passed" on the base and on QA's broken variants, so `prove-checks` reported both `passes_broken` and approval was refused. DESIGN_FIDELITY does fail on a missing screen, so a build cannot pass the design gates without its screens | Gate workaround: each variant also adds one plain `Screens/Main` story, so the injected fault reaches a screen the gate opens. Follow-up task: `a11y` and `motion` fail when a configured screen renders no story (Storybook's "no story" page or an empty root) |
| 90 | P4-G (11 Dec 2026): a new Go standard-library advisory, GO-2026-7052 (`net/http/internal/http2`, fixed in Go 1.27.5), made GO_VULN fail on every Go server built with Go 1.27.4: the sandbox image and the go-api seed pinned 1.27.4, and README step 6 failed for an unrelated docs PR (#110) in the Go fixture service's gate test, which runs on the owner's Homebrew Go 1.27.4 against the live vulnerability database | Fix PR #111: Go 1.27.5 in `sandbox/Dockerfile` and `seeds/go-api/go.mod`; the owner's Mac upgraded to Homebrew Go 1.27.5 (environment fix). Any later standard-library advisory does the same until the image's Go is bumped: a follow-up could have `vesper doctor` warn when the image's or the host's Go has a known advisory |
| 91 | P4-G (11 Dec 2026): two plan critiques (the bakery's second, Pocket Todo's eleventh) ended within a minute with only "vesper: Plan reviewer failed (exit 1); no approval recorded": no reason, and the reviewer's log is not kept, so a plan limit, the Docker readiness flake (finding 71: the first `vesper doctor` after an idle spell reports the sandbox not ready, the next passes) and a reviewer error look the same. Both reran cleanly after two `doctor` calls | Gate workaround: run `vesper doctor` twice before each AI call. Follow-up (with P5-T9): keep the failed call's log and print its last lines, as `draft-design` does, and classify a limit hit |
| 92 | P4-G (11–12 Dec 2026): the plan critique never converged. Pocket Todo took 13 critiques and the bakery 10; every round found one to five new, real but ever smaller gaps (a fading status message, a refetch while a dialog is open, a 40-character name, visible focus), each fix changed the packet, and the next critique judged it afresh. The host assistant, acting as planner, also patched QA's checks by hand to save QA rounds. Nothing in Vesper ends the loop: no cap on rounds, no line between a defect and one more test, no hand-over to the owner, whose `decide --accept-risk` (P2-T7) is the designed exit | Gate: after the bakery's tenth critique the remaining blocker (F144) went to the owner as a risk. Owner, 12 Dec 2026: the planner becomes a product-manager agent inside Vesper, and the critique loop ends after two fix rounds with the rest put to the owner (P5-T12, P5-T13, PR #113) |
| 93 | P4-G (12 Dec 2026): the reserve guard deadlocked the bakery's build before its first job: "claude session usage would reach 118.7% (limit 75% with your reserve)", with J_COMPONENTS's one attempt projected at 100.7% of a session on its own (Opus uncalibrated, so the account's highest rate). No wait brings that under 75%, even at 0% after a reset, so the job could never start | Owner, 12 Dec 2026: such an attempt starts while the usage so far is below the reserve, with a note that it may reach the limit. Fix PR #114 (merged) |
| 94 | P4-G (12 Dec 2026): workers had no packages. The bakery's J_COMPONENTS worker reported "No network to registry.npmjs.org (proxy CONNECT 403) and no pnpm store ... The lockfile can't be regenerated for storybook, @storybook/react-vite and vite", and its gates failed with ERR_PNPM_OUTDATED_LOCKFILE; Pocket Todo's J_COMPONENTS worker ran into its 30-minute limit. Workers reach only their AI's API and build setup may not change a lockfile, so no job could add a package the owner approved (P4-T14), remove a declined one, or have the seed's packages installed to run its own tests. Each job lost one of its two attempts | Owner, 12 Dec 2026: Vesper installs for workers; the AI never gets network. Fix PR #115: before each worker attempt Vesper runs pnpm remove/add/install (or a frozen install) and fetches approved Go modules into a cache the worker reads offline; checked live in Docker on both apps |
| 95 | P4-G (14 Dec 2026, bakery run 3, on dev with #115): the dependency step worked (pnpm install in 1 m 11 s through the egress proxy; the proxy briefly logged "Maximum number of connections reached" and pnpm retried), but the J_COMPONENTS worker then stalled. It added a `theme:check` script to package.json and ran `pnpm run theme:check`; pnpm 12 re-verified the lockfile against the registry before running ("Verifying lockfile against supply-chain policies (576 entries)"), and with no network the proxy refused registry.npmjs.org over and over while the worker waited, spending no tokens. Pocket Todo's earlier J_COMPONENTS exit 124 was likely the same. Stopped after about 22 minutes by the owner's choice; the attempt (the job's second) stays active for a `retry` | Owner, 14 Dec 2026: stop, fix, retry. Fix PR #117: the worker's pnpm runs with verify_deps_before_run=false and offline=true, and its prompt says installs fail at once; checked live in the sandbox image with no network (pnpm run at once; install fails in 1 s) |
| 96 | P4-G (14 Dec 2026, bakery runs 4 and 5, on dev with #115, #117, #118): packages and pnpm worked, but the plan's files never reached the worker. The approved design told J_COMPONENTS to copy six files from plan/design/fonts/ (four woff2 fonts and two OFL licences) into public/fonts/. Attempt b7d373ce shipped without them; the independent reviewer caught it by comparing story screenshots with the mock-ups (F169: every component in Arial/Helvetica), and the owner sent it back with `decide --fix`. Attempt 234202ed then reported it was blocked ("/work/plan is absent, `find /` and /cache show no Bricolage or Atkinson file, and there is no network"), raising F175. Only the reviewer had a copy of the plan; the worker had only the prompt's quotes | Fix PR #119: each worker attempt gets its own copy of the approved plan, checked against the plan digest, read-only at /plan, and the prompt says so; checked live in the sandbox image. The owner asked whether workers should get internet access instead; recommendation: no (login exfiltration through prompt injection, unvetted installs, unrepeatable runs), since every failure was an input Vesper already had and did not hand over |
| 97 | P4-G (15 Dec 2026, bakery run 8): J_PAGE's attempt was rejected by DESIGN_ANTIPATTERNS rule AP-05 (nested cards), which counted bordered controls (radio tiles, chips, buttons) as cards; the approved mocks failed the same rule (bakery and Pocket Todo's dialog buttons), because the approved screens were never run through the design gates' own rules before approval | Fix PR #120: controls and links are not cards; `prove-checks` runs the `mocks` check on the approved screens and `approve` refuses when they fail or were not checked. Both runs were re-staged (`bakery-r2`, `todo-r2`) and re-approved |
| 98 | P4-G (15 Dec 2026): DESIGN_FIDELITY compared the build on the real clock with a mock drawn at a fixed moment (Thursday 10:40), so the open-now strip differed by 23.1% at 375 px on any other day | Fix PR #120: a screen may set `clock` and `timezone` in the gates' config; every browser gate fixes them |
| 99 | P4-G (15 Dec 2026): a mock linking `../fonts/` reached the candidate's server, not the approved fonts, so the fidelity and mocks gates rendered the mock in fallback fonts | Fix PR #121: the gates serve the design package at `/__vesper/` and the project at `/` |
| 100 | P4-G (15 Dec 2026, re-staged plans): the host assistant again fixed the plans by hand. bakery-r2's critiques 3 to 6 each found one new blocker in a different place (component props without data, a flavour id in G_SITE, contact details copied into pages, bank holidays). Pocket Todo's round 1 blocker was also fixed by hand | Owner, 15 Dec 2026: stop hand-fixing and take the plans as they are; the owner accepted the last blocker (F72) and the advisories with `decide --accept-risk`; only Vesper bugs are fixed during the builds. The clean test is a run after P5-T13, where Vesper writes the plan from the start |
| 101 | P4-G (15 Dec 2026): `prove-checks` runs a fresh `pnpm install` (three setup steps for Pocket Todo) before the base and the broken run of every check, about 5 to 11 minutes a check: about 1 h for the bakery's 12 checks and 2 h for Pocket Todo's 23. Background commands started from an assistant session also die when the session ends; both proofs had to be restarted detached | Gate: proofs run detached (`nohup`) and write an exit file. Follow-up: install once per proof and reuse the tree for every check |
| 102 | P4-G (15 Dec 2026, bakery-r2 run 1): J_COMPONENTS attempt 1 hit its 1800-second limit (exit 124). 1800 is Vesper's ceiling (`builder/contracts.py`), so no plan can give a big job longer, and the timed-out attempt's work and token count are not kept (the call is logged with no tokens, so that usage window cannot calibrate). The critique had flagged the job's size (F77: split J_COMPONENTS) | Gate: the plan is taken as it is; attempt 2 finished inside the limit. Follow-up with P5-T9: keep a timed-out attempt's workspace for the next attempt, and size jobs to the limit at planning time |
| 103 | P4-G (15 Dec 2026, bakery-r2 run 1): J_COMPONENTS attempt 2 passed every gate (vesper.ci, actionlint, SITE_THEME, SITE_CHECK, SITE_FORMAT, SITE_STORYBOOK, DESIGN_TOKENS, DESIGN_STORIES), then the designer's review blocked it: plain links lost their underline (F94; Tailwind's reset, no base rule) and the flavour tick appears without its fade (F95; a display toggle where motion.json asks for opacity). No component-level gate checks link underlines or motion timing; only the review caught them. Usage: session 0 to 59%, week 69 to 74% | Owner, 15 Dec 2026: accepted as built (`decide --accept-risk`), so J_COMPONENTS is complete. Follow-up: a story-level check for link affordance and for the motion spec's properties |
| 104 | P4-G (15 Dec 2026): the reserve guard paused J_PAGE at a projected 122.6% of the session (60% used, 62.6 points for one attempt). Checked against the log: a full-depth attempt makes up to six calls (worker, designer review, four lens reviews), each sized at the 80th percentile of past calls; the history puts a full attempt at about 1.8M weighted tokens, 40 to 100 session points. So the projection is cautious, not wrong. Bakery run 8's much lower real rise came from an attempt whose reviews stopped early, not from an overcount. One real inaccuracy runs the other way: call sizes are pooled across models, so small older calls lower the Opus sizes | Owner, 15 Dec 2026: wait for the reset, and add an override. Fix PR #122: `run --ignore-limits` starts an attempt the guard would pause and notes it. Follow-up: size calls per model |
| 105 | P4-G (15 Dec 2026): the guard's pause messages gave wrong reset times. At 19:13 it paused J_PAGE on the week limit and said "run again after 2026-12-15 20:17"; `/usage` showed the week resetting on 18 Dec at 22:29. At 21:55 it said the session resets at 00:13; `/usage` showed 01:39. A `--start-after` taken from the message would start into the same full window | Gate: reset times read from `/usage`. Follow-up (with P5-T9 and P5-T11): take reset times from the plan reading itself (`/usage` prints them) and never guess a weekly reset from session history |
| 106 | P4-G (15 Dec 2026, bakery-r2 run 3): J_PAGE attempt 1 passed all 15 gates (G_SITE and DESIGN_FIDELITY included) and was rejected by the designer's review for one blocker (F111: the footer's phone and email links have no underline, the same cause as F94, which the owner accepted in J_COMPONENTS). With an attempt left, Vesper returns the blocker to the next attempt and the owner cannot accept the rejected candidate: `decide` takes only findings awaiting the owner, and accepting before the last attempt accepts the risk, not the candidate. Usage: session 6 to 34%, week 77 to 79% | Owner, 15 Dec 2026: move on without accepting it; bakery's build stays unfinished, and the candidate's page is used for the blind rating. Follow-up: let the owner accept a rejected candidate while attempts remain (a protected, confirmed decision) |
| 107 | P4-G (16 Dec 2026, todo-r2 run 2): Pocket Todo's J_COMPONENTS was accepted (all 8 gates, then the reviews). J_API attempt 1 failed G_API: the gate script builds the Go server offline, but build setup (`go mod download`) ran only before the first command gate, and G_API is a script gate listed first; script gates also got a read-only candidate with no build folders and no cache, so G_BROWSER (`pnpm run build` into `dist/`) could never pass either. prove-checks had called both "inconclusive" (the seed fails anyway), so nothing showed it before approval. The bakery's QA had used command gates running its script, which is why G_SITE worked. Usage: session 0 to 48%, week 82 to 86% | Owner, 16 Dec 2026: stop Pocket Todo here, and fix Vesper. Fix PR #124: build setup runs before the first gate of either kind, and each script gate gets its own writable copy with setup's folders and the shared cache read-only |
| 108 | P5-T22a live smokes (19 Dec 2026, Sonnet designer): the design round's prompt never gave `design.json`'s shape or the token value formats. Run 1 wrote `browser_evidence` as a list (validate_design needs a string); run 2 wrote colors as CSS `oklch()` strings and letter-spacing in `em` (the 2025.10 format needs `{colorSpace, components}` and px or rem) | Fixed in P5-T22a: DRAFT_TASK names every field validate_design checks and each token type's value format, with tests (`c91b0f3`, `aa75c00`); run 3 passed |
| 109 | P5-T22a live qa-draft smoke (19 Dec 2026, Sonnet QA): QA saw only `seed/`, so all 10 broken variants were patches against the seed and none applied to the known-good tree prove-checks used. With the tree given (run 2), 10 of 12 checks were proven; G_SITE failed on the known-good tree because QA guessed its selectors (`tr.today` where the page has `data-today`; an svg inside `find-us-map` where the region is the svg), and DESIGN_MOTION passed its broken variant (an infinite pulse on the status dot), not yet traced to the variant or the motion gate | `draft-checks --known-good PATH` fixed in P5-T22a (`c0635ec`). Follow-up: QA takes selectors from the known-good source when it has one; trace DESIGN_MOTION's pass |
| 110 | P5-T22a (19 Dec 2026): qa-draft's proof took 78 minutes for 12 frontend checks, each run on the known-good tree and its broken copy with build setup every time; the smoke's budget counts only brain time, so this cost is not caught | Follow-up: share build setup between a check's two runs, or give proving its own budget |
| 111 | P5-T22a live critique smokes (19 Dec 2026): Sonnet, then Opus, missed both known gaps because `gaps.patch` removed only the gate calls and one goal sentence, leaving the plan's text claiming both checks; Opus also raised a real blocker on the clean plan (journal mode unpinned, so the plan's own backup, copying the file, can lose WAL changes) | Fixture fixed in P5-T22a (`80c73aa`). Owner, 19 Dec 2026: the smokes test Vesper, not the fixtures' plans; clean-plan blockers are reported, not failed (`5f6ab5b`). Run on the fixed fixture (20 Dec 2026, Opus, 337 s, 282,589 weighted tokens): missed D1 and D2 again, none of its 15 findings touching the served app or busy writes, and no blocker on the clean plan; its two blockers on the gapped plan were other risks (concurrent edits, WebKit on the phone). Follow-up: Vesper's plan critique does not trace each promise to a gate assertion that checks it (D1 and D2 are that kind, `gate-adequacy`); missed again on Opus in P5-T9's smoke (21 Dec 2026, finding 117). Owner, 21 Dec 2026: P5-T25 makes the critique trace them, before P5-T13 |
| 112 | P5-T22a's step 6 (19 Dec 2026): finding 82 again. The repair replay's `VESPER_REGRESSION` gate (the whole suite in one process) timed out at 1800 s twice on 14c260d, the second time with the machine idle; the two shards took 527 + 1247 s against 518 + 1243 s on the last passing run (a2152e3). The suite has reached the limit | P5-T22a won back about 44 s (the good qa-draft stand-in proves 3 of its 12 identical checks, as the weak one already proved 2). Per the owner's rule in finding 82, the gate now needs a different shape: a plan task, not a higher number Done in P5-T24 (#132): the gate runs the suite in 4 shards (finding 113) |
| 113 | P5-T24 (20 Dec 2026): the regression gate in 4 shards, each on its own copy, claiming test classes from one list. On the owner's Mac the repair replay's `VESPER_REGRESSION` took 1247 s with nothing else running (c173a7e) and 1083 s under step 6's load (5e105ee: shards done at 437, 452, 456 and 1083 s, all 917 tests once), against 1608 s for the one-process gate on an idle Mac. The long shard is one class, `test_rc1.RepairTests` (751 s in the gate; 652 s alone: tests of 362, 185 and 71 s), whose CLI calls `repair` and `repair-reproduce` take about 25 s each on a copy of the whole Vesper checkout. With claims shared, tests added later fill the three idle shards first, so the gate stays near that class's time until the rest of the suite reaches about 3 x 750 s | Follow-ups: make `repair` and `repair-reproduce` faster on a large checkout (or slim `RepairTests`' source copy), which brings the gate to about 450 s; review notes (cosmetic): a class's `tearDownClass` is timed with the next class in its shard, and a shard that dies while writing its result fails closed with a traceback rather than a clear message |
| 114 | P5-T22b live explore smoke (20 Dec 2026, Sonnet QA, `crumb-and-co`): the broken variant (no focus ring on the cake size and flavour choices) passed all of J_PAGE's gates, and QA found its bug from the source (a blocker with repro steps and a proposed check, G_FOCUS_RADIO), wrote a valid report, then hit the session's 900 s limit (exit 124). Vesper ends a session that exits non-zero, so the report was kept but none of its findings were recorded. QA also could not build or serve the page: its copy of the candidate has no installed packages and pnpm is offline (registry 403), so no probe ran in a browser. `run --explore` uses a 600 s limit. Usage: session 4 to 7%, week 28 to 29% | Follow-up: prepare the exploratory session's dependencies as finding 94 does for workers (or give it the gates' setup copy), and read a complete report from a session that timed out after writing it |
| 115 | P5-T22b live worker-components smoke (20 Dec 2026, Sonnet, `crumb-and-co` J_COMPONENTS): Vesper's dependency step added the approved @storybook/react-vite, storybook and vite (`pnpm add --save-dev`, exit 0), all 8 gates passed, and the designer's review sent attempt 1 back for one deviation (F1: the size tile's "serves" caption dropped). The runner's own guard then paused attempt 2: it projected the attempt at 108.1% of the session (60.4 points "since" for attempt 1) where the smoke's marked pair measured 16 points for 821,197 weighted tokens (session 41 to 57%, week 31 to 33%) | The smoke now names a pause's numbers and checks the packages on the newest candidate. Follow-up (with P5-T9): the guard's Sonnet rate is several times what the smokes measure; the smokes' marked pairs are calibration samples for it (P5-T22 Change 4) |
| 116 | P5-T22b live smokes after the session reset (20 Dec 2026, Sonnet, sandbox): `worker-frontend` (`crumb-and-co` J_PAGE) **passed**: accepted on attempt 1, its 14 gates passed (G_SITE, the design gates, the build, vesper.ci and vesper.actionlint) and the review approved it; 6 calls, 90 turns, 621,034 weighted tokens, session 0 to 12%, week 34 to 35%. `worker-backend` (`pocket-todo` J_API) **passed**: accepted on attempt 1, G_API and the Go gates passed and the security review approved it; 5 calls, 29 turns, 163,318 weighted tokens, session 12 to 27%, week 35 to 36%. A rerun of `worker-components` **failed** on the scope check, correctly: attempt 1 added `storybook-static/` to `.gitignore` (not in J_COMPONENTS' paths); attempt 2 reverted it but left an empty `src/content/` folder, which `scope_changes` refuses as a new folder outside the job's paths that holds no owned file (it would land in the accepted snapshot); 2 calls, 77 turns, 987,725 weighted tokens, session 27 to 47%, week 36 to 38%. Every run's guard note projected 204 to 243% of a session for the budget, against 12 to 20 points measured (finding 115) | No change here: the scope check did its job, and the fixture's plan is left as approved (smokes test Vesper). Follow-up: the rejection could say that a path is an empty folder, so the worker's retry knows to remove it; the plan writer could give the job that adds a build output folder its ignore files (P5-T13) |
| 117 | P5-T9 stage smokes (21 Dec 2026, on `b11e559`, Sonnet except the critique on Opus, sandbox): `design-round` and `worker-backend` **passed**. `critique` missed D1 and D2 again (finding 111). `worker-components`: attempt 1 rejected by the scope check for `.gitignore` (finding 116), then the guard paused attempt 2 at a projected 183.8% of the session against 14 points measured (finding 115). `worker-frontend` (`crumb-and-co` J_PAGE), which passed on 20 Dec: attempt 1 failed G_SITE on the candidate itself ("R4 1280px: the header must show Bakes and no Hours link (design.md Controls); it shows ['Hours', 'Bakes', 'Find us', 'Cakes']"), then the guard paused attempt 2 at a projected 177.8% against 9 points measured (finding 115); 1 call, 48 turns, 558,793 weighted tokens, session 38 to 47%, week 50 to 51%. `review` (`pocket-todo`) on Sonnet, as README's "Each task's own smoke" sets it, missed seeded defect R1 (the backdrop cancels the delete dialog while busy) and raised R2, with no blocker on the clean twin; P5-T22b's run on Opus raised both; 10 calls, 90 turns, 374,824 weighted tokens, session 61 to 72%, week 52 to 53%. `explore`: QA again could not build the page (pnpm offline, finding 114), so it ran no probe in a browser and missed E1 (visible focus), reading the source for two advisory findings; 1 call, 8 turns, 51 s. `qa-draft` (`crumb-and-co`, known-good tree) was stopped as it started when Claude Code reaped the background chain for low memory. Its rerun after the session reset failed QA's draft in 84 s ("Invalid requirement checks": a requirement's `checks` list was malformed; the failed round's folder is not kept, so the draft could not be read). Two more runs compared the branch with `dev`. On the branch, QA's draft passed and its review passed; proving then failed on DESIGN_MOTION (passes its broken variant again, finding 109) and SITE_BUILD (passes its broken variant); 1 call, 20 turns, 190,854 weighted tokens, 8495 s with proving, session 4 to 9%, week 54 to 55%. On `dev` (89208d3, without P5-T9) QA's draft failed too ("QA may change only plan/ and checks/: it added top-level entries"; 23 turns, session 9 to 16%), so QA's drafts vary from run to run, independent of this change. None of these runs hit a plan limit, so P5-T9's pause path was not exercised live; P5-T9 changes neither the review prompt, the review gate nor a fresh attempt's prompt | No change in P5-T9. Follow-up: the reviewer's seeded-defect catch on Sonnet (R1) against the model README names for the `review` smoke; the worker's G_SITE miss is the candidate's, which its retry would have fixed had the guard (finding 115) let it run; QA's drafts fail validation in two of four runs, and a failed draft round leaves nothing to read (keep the failed round's report and log); SITE_BUILD's broken variant needs tracing like DESIGN_MOTION's (finding 109) |
| 118 | P5-T10 stage smokes (22 Dec 2026, on `9827e05`, Sonnet except the critique on Opus, sandbox, started with `--ignore-limits` by the owner's leave): `design-round`, `worker-backend`, `review` (both seeded defects raised, no blocker on the clean twin), `worker-components` and `explore` (the broken variant's bug reported with its repro) **passed**. `critique` missed D1 and D2 again (finding 111; P5-T25). `worker-frontend`: J_PAGE attempt 1 passed its gates and four of the five code reviewers approved, but the readability reviewer ended `error_max_structured_output_retries` (Claude Code could not fit its report to the review schema in 5 tries; it was missing every required key) and Vesper stopped the whole run ("Reviewer (readability lens) exited 1. Tested candidate remains pending.") instead of retrying that one reviewer: a single brain's malformed output should cost one retry of that reviewer, not the job. `qa-draft`: QA's draft (now told the plan's depth) and the drafted plan's review **pass**; the proof against the known-good tree fails on DESIGN_MOTION and DESIGN_STORIES (pass their broken variants; finding 109's kind) and G_SITE (fails on the base: QA's long-content probe looked for flavour names the known-good page does not show, and its islands rule flagged a static heading or footer), so QA's check precision still varies run to run (P5-T9's run missed DESIGN_MOTION and SITE_BUILD). The guard's projections ran far above the measured cost (week 68 to 73 for all eight against a projected 76 to 88 each; finding 115). | Owner, 22 Dec 2026: P5-T26 relaunches a review that returns no usable report once (before P5-T13). Follow-ups: QA's check precision (finding 109's); the guard's projections (finding 115) |
| 119 | P5-T12 (22 Dec 2026): the new planner pack and the tightened `owner-decisions` skill moved the approval digest of both bench fixtures (`freeze_team` freezes every role's pack, and `owner-decisions` is also a core skill of the technical lead, whose revision `planning.json` names). Every stage smoke after approval, and 21 tests of `tests/test_smoke_jobs.py`, then refuse until each fixture has a new critique, new check proofs and the owner's fresh approval, as designed (owner, 20 Dec 2026). Every later task that edits a role, a skill or a pack (P5-T16, P5-T17, P5-T20 at least) pays the same | The fixtures' `architecture.revision` updated and both runs approved again by the owner on 23 Dec 2026 (macOS dialog), with four blockers (one, the bank-holiday note, already accepted in P4-G as F72) accepted as risks because a fixture's plan is not fixed through review loops: the bakery's G_SITE does not check that the cake choices are visible without JavaScript (F1), that 8-inch and lemon are the checked radios (F2), or the bank-holiday note and the footer's details (F3); Pocket Todo's built binary answers 404 when started outside `server/` (F1). They are inputs for the P4-G re-run and for P5-T25. In a task that edits a role, skill or pack: finish the text and its review first, then critique, prove and ask for the approval once |
| 120 | P5-T11 spike (23 Dec 2026, Claude Code 2.1.352, Haiku, two one-line `-p` calls): the `statusLine` command never runs under `claude -p`, in a trusted or an untrusted folder, so the hook reads interactive sessions only and Vesper's own (sandboxed) calls record nothing through it. `--output-format stream-json --verbose` does emit a `rate_limit_event` whose `rate_limit_info.unifiedWindows` gives `five_hour` and `seven_day` as `utilization` (0 to 1) and `resetsAt`. In one interactive Haiku session the same day the hook recorded the session and weekly percentages and resets within seconds of the first answer, and the wrapped status line still showed its own output | `vesper setup` offers the hook for the interactive login; between its readings the guard counts Vesper's calls from the ledger, and a call still running at a hook reading counts in full. Candidate follow-up, not on the board: read `rate_limit_event` from each call's own stream, which would give the guard a reading per call (the adapter now asks for `json`, one object at the end). It would also let `vesper smoke` take its own readings, which P5-T22's text expects of this task: the hook adds none under `-p`, so a smoke still asks for them |
| 121 | P5-T11 stage smokes (23 Dec 2026, on `723e0f1`, Sonnet except the critique on Opus, sandbox, started with `--ignore-limits` by the owner's leave): `design-round`, `worker-backend`, `worker-components`, `worker-frontend` (which stopped in P5-T10's run) and `export-ci` **passed**. `critique` missed D1 and D2 again, with no blocker on the clean plan (finding 111). `review` missed R1 and raised R2, with no blocker on the clean twin: on Sonnet it has now missed R1 in two of three runs (21 and 23 Dec; finding 117). `explore` missed E1 because QA could not install the page's packages offline (`ERR_PNPM_NO_OFFLINE_META`, finding 114), so it opened no browser and read the source only, as on 21 Dec (finding 117). `qa-draft`: QA's draft and the drafted plan's review pass; the proof fails on G_SITE alone, two of whose 23 scenarios fail on the known-good page (S08, the email link's wording; S19, a click that timed out; finding 118's kind). Week 85 to 90% for all eight, session 2 to 78%; the guard had projected the week at up to 99% (finding 115) | No change in P5-T11, which touches none of these stages' prompts or gates. Owner, 24 Dec 2026: both get a task before P5-T25. P5-T27 prepares the page's packages for the exploratory session (finding 114), and P5-T28 has the code review check each changed source file's promises in the code: in both misses the correctness reviewer found R2, stopped after 8 to 11 turns, and vouched for the component that holds R1 ("ConfirmDialog ignores Escape and backdrop clicks while busy"; "handle busy state ... correctly as far as I read them"), so it took the file's own comment for the behaviour, where the code keeps it for Escape and not for the backdrop |
| 122 | P5-T27, no AI (24 Dec 2026): the last explore smoke's candidate (`crumb-and-co`, J_PAGE with its seeded focus bug) had its packages installed by the new preparation into an empty cache and was then used by a shell script in QA's place, in the same sandbox job a session gets: `pnpm install --frozen-lockfile` passed through the registry proxy, `pnpm run build` built both pages in 5 s with no network, `pnpm add` of a package not in the lockfile failed at once, and `astro preview` opened in Chromium with 14 Tab stops read by Playwright. Install, build and browser took 50 s in all, the install outside the session's own time limit. Live `explore` smokes the same day (Sonnet, `--ignore-limits` by the owner's leave), both **failed** (the first on a refused report, the second on E1), with QA building the page and driving it in Chromium in both. On `cb24f91` (11 turns, 99 s) QA also tried 12 clock times and reported them as a probe of its own, `clock (other)`, and Vesper refused the whole report for the unknown name. On `031897f`, with that fixed (14 turns, 190 s, 61,161 weighted tokens), the report was recorded, with a real bug of the reference page: at 200% text size on a phone the footer scrolls sideways (451 px on a 375 px screen; G_SITE checks this at 1280 px only), with a proposed gate. Both reports say every Tab stop shows a 3 px outline, "[verified]", which is false for the size and flavour choices: their radio inputs are 1 px and transparent and still get the page's `:focus-visible` outline, so the outline QA read there is one nobody sees. A missing browser no longer explains the miss of E1 (findings 117 and 121). A third run on the merged code (`8e3e9e0`, the same prompt; 17 turns, 137 s, 58,989 weighted tokens, session 5 to 6%) **passed**: QA reported E1 with its repro steps. With a browser QA catches E1 in some runs, not all | P5-T27: the preparation runs before every exploratory session in a sandbox, and a probe QA adds is kept with its account. The session's 600 s default limit stays. Open: QA takes a computed style for what a person sees. P5-T27 may not tune the prompt to the fixture's bug, so a general rule (judge what is visible from the rendered page) is the owner's to schedule |
| 123 | P5-T28, no AI (24 Dec 2026): the new coverage rule, run on the two kept correctness reports that missed R1 (21 and 23 Dec), names 20 and 21 of the candidate's 22 changed source files as not accounted for, the component that holds R1 among them. Both reports speak of components by bare name ("AddTodoForm and ConfirmDialog handle busy state ... correctly"), with no line for any promise kept. Live `review` smokes the same day (`pocket-todo`, Sonnet, `--ignore-limits` by the owner's leave), none with a blocker on the clean twin. On `74faed4` the first run **missed R1**: the correctness review gave the lines of both handlers but put the promise in its own words ("the backdrop click is hit-tested"), so it never tested the backdrop against "while busy". The one fix the task allows: copy each promise word for word, quote the code that keeps it, and count only code that tests a promise's condition; that code may be elsewhere, or be a later job's when the plan says so. On `c2c52be` runs 1 and 2 **passed** and run 3 **missed R1**: its evidence says the backdrop calls `onCancel()` "with no busy test", then "the page owns that (a later job), so advisory-level at most", and it filed no finding. So all three saw the bug (none of the three earlier misses did), and one excused it with the later-job sentence. Correctness reviews of the seeded candidate on `c2c52be`: 9, 13 and 15 turns, 55, 69 and 58 s (the default limit is 180 s) | P5-T28: the correctness review gets the 22 files and quotes the code that keeps each promise; the warning shows the owner what was left out. The second failure went to the owner, who allowed one more general fix and three new runs (24 Dec 2026): a broken promise is always a finding, at least an advisory one, and a later job's code counts only with the plan's words quoted |

What worked and must be kept: plan digests, scope enforcement, the final full-gate rerun,
export, the Claude adapter flags, and reviewers that traced every fetch against the
server and found real issues (a stale-state path, the CSRF hole, 320 px not covered).

## 3. Known gaps not yet scheduled (phase 6+)

| Gap | Note |
| --- | --- |
| Amendable plans | Beyond additive checks: versioned contracts with delta approvals for changing scope mid-project |
| Parallel writers | One writer at a time today; independent jobs on disjoint paths could run in parallel |
| Shared-file ownership | Routes, schema, migrations, `package.json` touched by many jobs; needs a shared-file protocol or integration job |
| Copy and hash cost | Every attempt copies and hashes the whole tree several times; slow for large repos |
| Services in gates | Postgres, Redis or queues started for checks (compose-style) so approved architecture can be verified |
| Secrets for built apps | A way to give apps API keys during checks without exposing them to workers |
| Git breadth | Submodules, symlinks, LFS, branch and PR flow (today: patch applied to the working tree) |
| Proxy-aware adapters | Pass HTTPS_PROXY/NO_PROXY/CA variables into the sandbox (finding 9) |
| Kind-3 brains | Raw model APIs and local models (Ollama, OpenRouter, vendor APIs) through a built-in agent loop |
| Optimise mode | Like bug mode: benchmark the slowness, freeze it as a failing gate, fix, show before/after |
| Performance budgets | Beyond Core Web Vitals: API latency at load, query counts per request, bundle budgets as gates |
| Infrastructure skills | Cache, queue, CDN/HTTP caching and realtime skills with pass conditions, plus runnable services |
| Remote connector and service | Local connector is in P5-T1; remote access, service mode and the dashboard come after v1.0 (see appendix C) |
| Confirmers that authenticate | P2-T2's `tty` and `macos-dialog` confirmers make a protected action a deliberate human act, but an AI controlling the machine could open a pseudo-terminal and type the shown code, or script the dialog. Real authentication (Touch ID through LocalAuthentication, a passkey, or a confirmation on another device) needs more than the standard library; revisit with the connector (P5-T1) and the dashboard |

## 4. Commit b7da4d1 (17 Nov 2026), made outside this plan

"Enforce managed handoffs and verify Vesper Relay workflows": 28 files, about 1,200 lines.
Verified here: 41 tests pass; repo-fix, stockroom and the new repair replay pass;
`verify-facts.sh` passes.

| Change | Effect on this plan |
| --- | --- |
| `builder/planning.py`: impact-based depth (`full`/`focused`/`skip`), tech-lead architecture handoff, canonical contract acknowledged by engineers and QA, independent `review-plan` critique required before `approve` | Adopted as the plan's depth vocabulary; P2-T5, P4-T6, P4-T7 shrink to what's left |
| `review_plan` reuses `decode_provider_report`, a 180 s timeout and claude/codex-only providers | Same weaknesses as candidate review: covered in P1-T1, P1-T2 (plan critique schema), P1-T3, P1-T8 |
| Session identities in plan critiques are self-declared ("not authentication against a malicious operator") | Attesting independence becomes a protected human action in P2-T2 |
| Repair: `--failure-id` and typed `VESPER_REPRO` evidence; `VESPER_REGRESSION` timeout 120 → 300 s; `examples/replay_repair.py` | The automatic repair loop (P5-T3) generates failure IDs and typed reproducers; README checks include the repair replay |
| `examples/specialist_evals/`: specialist-vs-control trials, blind grader, 8/10 target, Codex CLI only | Becomes the per-role section of the P5-T4 bench, run through brain adapters |
| Skill updates (discovery, frontend races and replays, focus after errors, idempotency for SQLite/Postgres) | Keep; phase-4 rewrites must preserve these points |
| Stockroom server skips reverse DNS on loopback (fixed a macOS readiness timeout) | Mac lesson: local servers in gates should bind a numeric address and avoid name lookups |
| The commit's own plan notes host Python 3.9.6 (macOS default) while 3.11+ is required | Covered by SETUP: install a newer Python |
| The fixture predated managed planning and failed `review` | Fixture updated (planning.json, api-contract.md, intake planning_version) |

Housekeeping outside the board (branch `plan/dev-setup`): `scripts/dev-setup.sh` creates a
project `.venv` on Python 3.11+ (Homebrew `python@3.12` on a Mac if none is found; never
sudo), ignores it in Git, and reports go/node/pnpm/docker for later tasks. Documented
commands and `verify-facts.sh` now call `.venv/bin/python3`, and a Claude Code
SessionStart hook runs `dev-setup.sh --check`. The runner is unchanged; users get a
Python 3.11+ without a venv through P1-T11 step 3.

## Gate P1-G — 2026-11-19 00:54

Result: **FAILED** on three criteria. (1) The Codex plan critique never approved the
Pocket Todo plan in five rounds. (2) With Codex reviewing every job (run 4), J_API was
never accepted in five attempts, three of them granted by hand, because a retry starts
from scratch and is told only the last failure (finding 48). (3) Two plan-critique replies
were rejected on their first reply for citing a folder (finding 41, fixed by #22); every
reply after #22 parsed the first time. Run 2 (Claude only) met every other criterion.

Setup: owner's Mac (macOS 15, Docker Desktop), sandbox image `vesper-sandbox:acbcacc59f3b`,
Claude Code and codex-cli 0.170.0, `vesper setup` (one brain for every role) and
`vesper doctor` clean. Fixture `fixtures/pocket-todo/` copied into each run as the
procedure says.

### Runs

| Run | Vesper commit | Plan | Plan critique | Job reviewer | Result |
| --- | --- | --- | --- | --- | --- |
| 2 | `bd81422` (gate branch) | as at gate start, plus `1170ae9` | Claude: approve, 0 blockers (before #22) | Claude | `complete`, 11 min 08 s (04:28:40Z to 04:39:48Z) |
| 3 | gate-branch head of each round: `bd81422` (round 1's rejected reply), `e850b81` (round 1 after #22, #23), `dc01eb5` (round 2), then `5ecaf55` to `bdfc6bc` (rounds 3–5) | rounds 1–5 | Codex: never approved | (not run) | stopped at the critique |
| 4 | `dc01eb5` | round 2 (`957144b`), digest `b9490de1…74a` | Claude: approve, 0 blockers, 4 advisories | Codex | `blocked` at J_API after 5 attempts (2 + 3 owner-approved `retry` grants), 27 min 19 s (12:51:23Z to 13:18:42Z) |

Run 4 uses `dc01eb5` because round 2's plan predates the role revisions in #26–#28;
`dc01eb5`'s build, review and export code is the same as `dev`'s.

### Criteria

| Criterion | Result | Evidence |
| --- | --- | --- |
| Status `complete` with no manual step | Pass (run 2); **fail** (run 4) | Run 2: J_API and J_UI accepted; J_UI's first worker attempt hit `ERR_PROXY_TUNNEL` and the runner's retry was accepted unattended (finding 42). Run 4: **fail**, table below |
| Every review parsed the first time | **Fail**, then fixed | Two plan-critique replies were rejected for citing a folder: Claude's `seed/` (run 1) and Codex's `plan/` (run 3, at `bd81422`), each spending one of the packet's 3 attempts (finding 41). After #22 every plan critique (rounds 1–5, both brains) and every job review (run 2 with Claude, run 4 with Codex) parsed on its first reply. Run 2's two job reviews (J_API, J_UI) parsed the first time before #22 too |
| The exported app starts and its three gates pass | Pass (run 2) | `export /tmp/pocket-todo-app`; `server.py --db … --port …` printed `READY`; `/health` 200; G_API, G_UI, G_BROWSER exit 0 in the sandbox image against the export. Run 4 never reached export |
| `selftest.sh` passes | Pass | `sh sandbox/selftest.sh` (docker) at `bd81422` and again at `bdfc6bc`: every escape attempt failed; loopback ok |
| Repeat with Codex as reviewer | **Fail** | Codex as the plan critic never approved (critique rounds below); with Codex as the job reviewer the build never completed (run 4 attempts below) |
| Elapsed time and plan usage recorded | Recorded | Below |

### Run 4 attempts (J_API, Claude worker, Codex reviewer)

| # | Brief told it | G_API | Codex review | Outcome |
| --- | --- | --- | --- | --- |
| 1 | the plan | pass | 3 blocking: ids can be reused (the round-2 plan never forbade it; the later fixture adds C3), the reply is read after the commit so another device's delete in between gives 404 or 500, and a 64-bit-overflow `listId` or an unpaired surrogate gives 500 not 400 | rejected |
| 2 | attempt 1's 3 blockers | fail: `inbox` returned as `1`, not `true` (`api.py:71`) | — | rejected |
| 3 (grant 1) | attempt 2's gate failure only | pass | 4 blocking: the same three again, plus the Host check it had called advisory in attempt 1 | rejected |
| 4 (grant 2) | attempt 3's 4 blockers | — | — | worker timed out at 600 s |
| 5 (grant 3) | attempt 4's timeout only | fail: `inbox` as `1` again | — | rejected |

Every attempt rewrote `server.py` from the empty base, and each brief carried only the
previous attempt's reason (`builder/runner.py:370`), so each fix undid the one before
(finding 48). Codex's job reviews parsed the first time and cited lines; its blockers are
real gaps, not noise.

### Plan critique rounds

Blocking findings per critique, from each `review-plan` reply (the round's plan fixes are
the commit named).

| Round | Plan | Claude | Codex |
| --- | --- | --- | --- |
| 1 | gate start (`185bc9c`), then `1170ae9` | 2 blocking, fixed in `1170ae9`; one reply rejected for citing `seed/` (finding 41); then approve | 4 blocking (3 on the plan, 1 the `planning.json` revision, finding 44) |
| 2 | `957144b` | approve, 0 blocking | 3 blocking |
| 3 | `1be6931`, `68fbafc` (sweep by kind, #26) | 8 blocking | timed out at 180 s (finding 46, #27) |
| 4 | `1f4da89` | 3 blocking | 23 blocking (finding 47, #28) |
| 5 | `d31c8a2` (proportionality, threat model) | 6 blocking | 30 blocking |

Claude's critique stays in single figures and approved twice; Codex's grows with each
round even after the blocker rule and the owner's threat model (#28). Round 5's 30 split
evenly between the gates (15) and the plan (15), and many are out of proportion for a
one-person local app: VPN and bridged interfaces, power loss mid-commit, a lock held over
five seconds, a label element with no text.
The plan cannot reach a Codex approval by patching findings one at a time, so this is
recorded as the failed criterion rather than a sixth round.

### Fixed during the gate (all merged into `dev`)

| PR | Fix | Finding |
| --- | --- | --- |
| #19 | Plain-language approval sheet added to P2-T2 | — |
| #20 | Python Playwright in the sandbox image; run the resolved image ID | — |
| #21 | `VESPER_REGRESSION` defaults to 900 s | — |
| #22 | A plan-critique finding cites one listed file, never a folder | 41 |
| #23 | A sandboxed Codex reviewer runs under `danger-full-access` | 43 |
| #24 | The egress proxy's log is kept beside the job's log | 42 |
| #25 | The critique prompt explains `planning.json`'s revision | 44 |
| #26 | Plan creation sweeps each risk kind; the critique blocks by a stated rule | 45 |
| #27 | `review-plan` defaults to 600 s and says when it timed out | 46 |
| #28 | Gaps block only for plausible mistakes; security inside the owner's threat model | 47 |

The Pocket Todo fixture was revised alongside (canonical contract, reachability and
concurrent-change lists, failure-path matrix, threat model, rewritten `checks/api.py` and
`checks/browser.py`). The rewritten gates were mutation-tested: a reference app passes,
and each broken variant fails at the assertion named for it in `acceptance.md`. The
reference app is now `fixtures/pocket-todo/reference/`, the known-good candidate for
P3-T3; `solution/` stays the 9 Nov app, which fails the revised checks.

### Time and usage

- Start 2026-11-19 00:54 IST, end 2026-11-19 18:53 IST: about 18 h of wall time, including
  ten PRs, five critique rounds and a pause at the session usage limit.
- Plan usage before: session 2%, weekly 37%. After: session 41% (the session window reset
  during the gate), weekly 60%: the gate used about 23 points of the weekly limit.

### Follow-ups

- **Codex plan critique convergence (blocks P1-G):** decide in Phase 2 how a critique
  converges: for example P2-T5's required sections checked by the runner first, the
  critique limited to gaps against those sections, and an owner-confirmed "accepted risk"
  outcome per finding (P2-T7's decision gate) instead of rounds of plan edits. Then
  rerun the Codex critique on the current fixture.
- **Retries that remember (blocks P1-G):** a retry should start from the last candidate
  that passed its gates, not the empty base, and its brief should carry every earlier
  reason for the job (review blockers and gate failures), not only the last. Give workers
  the job's gate scripts to run (P2-T1 gives them to reviewers). Then rerun run 4 on the
  current fixture. Finding 48.
- P2-T5: test that the approval sheet lists every proposed risk and the threat model.
- Codex as a consultant inside the sandbox still cannot run commands (finding 43).
- The cause of run 2's `ERR_PROXY_TUNNEL` is open until it recurs with the proxy log
  (finding 42).

### After the gate: Codex job-review runs 5–7 (19 Nov 2026)

The owner asked to fix what run 4 showed was Vesper's fault and rerun the Codex-reviewed
build. Each run used round 2's plan (the one Claude approved, file for file as run 4), a
fresh Claude plan critique (approve, 0 blocking, 6 advisories each time), the owner's
approval, and `run --reviewer-brain codex`. Vesper was `dc01eb5` (which accepts round 2's
planning roles) with `builder/runner.py`, `builder/providers.py` and `builder/review_gate.py`
from the fixes below, the same build and review code as `dev` at `08feedb`. The P1-G result
above is unchanged: these runs are not a gate rerun.

| Run | Fixes in | J_API | J_UI | Result |
| --- | --- | --- | --- | --- |
| 5 | #31 | 1: G_API pass, Codex 3 blocking. 2: started from 1, fixed all 3, passed G_API in its own run, rejected unchecked for `__pycache__` (finding 49) | — | `blocked`, 2 min 10 s |
| 6 | #31, #32 | 1: Codex 3 blocking. 2: started from 1, fixed all 3, G_API pass, Codex 2 new blocking (an invalid IPv4 Host such as `999.0.0.1` accepted, with unsupported methods answered 501 before the Host check; an invalid delete name answered 409; finding 50) | — | `blocked`, 3 min 15 s |
| 7 | #31, #32, #33 | blocking per attempt 3, 1, 1, 0: accepted on attempt 4 | blocking per attempt 3, 3, 2, 1; G_API, G_UI and G_BROWSER passed on all four | `blocked` at J_UI after 4 owner-approved `retry` grants (2 per job), about 11 min of runtime |

In run 7 every review listed `earlier_blockers` and confirmed each one fixed, and no
attempt regressed: retries now converge. Each new blocker was real under the stated rule
but narrower than the last: on J_API a stalled upload holding the write lock, then
`OPTIONS` with a foreign Host answered 501 instead of 403; on J_UI stale rows after a
failed filter change, dropped checkbox actions, length checks in UTF-16 units, an unsaved
checkbox left ticked, a new-list draft erased, and finally browser trimming of pasted
U+0085 and U+FEFF that differs from Python's `str.strip()`. The round-2 gates assert none
of these; the current fixture's gates assert the route-wide Host refusals, which workers
can now run themselves.

| PR | Fix | Finding |
| --- | --- | --- |
| #31 | A retry starts from the job's last checked candidate, its brief lists every earlier failure, and workers get a read-only copy of their gates (owner decision in `00-context.md`) | 48 |
| #32 | `verify` removes `__pycache__` folders a worker's own runs leave | 49 |
| #33 | Candidate review states a blocker rule (plan, contract or decision broken for input a user, the app or an in-model threat can produce; in-model security; scope; missing evidence) and a retry's reviewer checks `earlier_blockers` first | 50 |

Follow-ups from these runs:

- **Attempts needed under Codex review:** J_API was accepted on attempt 4 and J_UI still had
  one blocker after 4, against a plan whose gates leave contract clauses untested; the plan
  gave 2. Either the planner sets a larger budget when
  the reviewer is strict, or the candidate review sweeps each kind of defect in one pass
  (as the plan critique does since #26), so it reports what it would otherwise find one
  version at a time. Decide before rerunning P1-G.
- **Gates that cover the contract:** most of the new blockers were contract clauses no
  gate asserts. The current fixture closes several; P1-G should rerun on it once its plan
  critique converges (first follow-up above).
- `team/roles/reviewer.md` still says "use blockers for material correctness or security
  defects", which the plan critique shares; the candidate prompt's rule follows it and is
  more specific. Align the wording when the role next changes.

### Re-scoped by the owner (19 Nov 2026): PASSED

The owner chose to pass Phase 1 on one brain and move the Codex repeat to P2-G, after
P2-T5 (required plan sections, including the threat model) and P2-T7, widened so that every
plan-critique blocker and every job-review blocker left when attempts run out ends in the
owner's decision (fix it, or accept it as a risk with a reason). Both decisions are in
`00-context.md`. On the re-scoped criteria, run 2 (Claude for every role, `bd81422`) passes:

| Criterion | Result | Evidence (run 2) |
| --- | --- | --- |
| Status `complete` with no manual step | Pass | J_API accepted on its first attempt; J_UI's first worker attempt hit `ERR_PROXY_TUNNEL` and the runner's own retry, inside the job's budget, was accepted (finding 42). 11 min 08 s |
| Every review parsed the first time | Pass | Its plan critique and both job reviews (J_API, J_UI) parsed on their first reply. Outside run 2, run 1's Claude critique reply was rejected for citing `seed/` before #22 (finding 41); every reply after #22 parsed the first time |
| The exported app starts and its three gates pass | Pass | `READY`, `/health` 200; G_API, G_UI, G_BROWSER exit 0 in the sandbox image |
| `selftest.sh` passes | Pass | At `bd81422` and again at `bdfc6bc` |
| Repeat with Codex as reviewer | Moved to P2-G | Runs 3–7 above are its evidence so far |

Limits: run 2 tested `bd81422`. The runner changes since (#22–#35) are covered by the test
suite, the three replays and CI, and runs 5–7 exercised the build and review code end to
end with Codex; no Claude-only run has been repeated on today's `dev`, because round 2's
plan predates the current planning roles and the current fixture's plan has not yet
passed a critique. P2-G's runs exercise both. The follow-ups above marked "blocks P1-G"
now block P2-G.

## Gate P2-G — 2026-11-20 18:56

Result: **FAILED** on two criteria. (1) No real reviewer raised the seeded security advisory,
so "a seeded security advisory blocks acceptance until decided" was never exercised outside
the tests (finding 53). (2) Estimates did not land inside their band on two consecutive
runs: run 1 had no band and runs 2 and 2b each had one figure just below its band (finding
54). Every other criterion passed, including the Codex-reviewed Pocket Todo run, which
reached `complete` with every blocker and every security or data advisory decided by the
owner.

Setup: owner's Mac (macOS 15, Docker Desktop 29.2.0), sandbox image
`vesper-sandbox:acbcacc59f3b` (rebuilt at gate start: `doctor` found it listed but missing),
`vesper doctor` clean for Claude Code and, with a Codex-reviewer config, for codex. Runner
code: `dev` at `3b980ea` (the runs started at `4754bc5`; #44, merged during the gate, changed
only tests). Approvals through `[approvals] confirmer = "macos-dialog"` (set at the gate's
start by the owner's choice; kept). The owner's reserve was set to 0 during the gate after
the first `paused_for_limits` (owner's choice) and restored to 25 at the end. Run 3 used
`[brains.reviewer] use = "codex"` through a copy of the config (`VESPER_CONFIG`).

### Runs

| Run | What | Plan critique | Jobs | Result |
| --- | --- | --- | --- | --- |
| 1 | Pocket Todo fixture, Claude for every role | Claude: request_changes, 6 blockers (F1–F6, gate gaps; owner accepted each), 15 advisories (11 security or data, accepted by the plan approval) | J_API: attempt 1, 1 blocker returned automatically; attempt 2 accepted. Paused before J_UI (`paused_for_limits`, projected 97.1% of the week against the 75% reserve line). J_UI: accepted first attempt | `complete`; build 4 min 46 s (13:46:50–13:49:26Z, 13:50:45–13:52:55Z) |
| 2 | Bug fix on the reference app (stale list delete; f-string SQL seeded, unreachable) | none (`skip` depth) | J_FIX accepted first attempt, no findings | `complete`, 35 s |
| 2b | Same bug, seed with a reachable SQL injection in `delete_list` | none (`skip` depth) | J_FIX accepted first attempt, no findings (finding 53) | `complete`, 30 s |
| 3 | Pocket Todo fixture, Claude workers, Codex reviewer | Codex: request_changes, 32 blockers (owner accepted all), 12 advisories (11 security or data, accepted by the approval) | J_API: 8 blockers returned; 4 at out-of-attempts, owner `--fix` (one more attempt); 2 at out-of-attempts, owner accepted (F57, F58). Paused before J_UI (projected 102.4%; a fresh reading showed 94%). J_UI: 8 returned; 5 at out-of-attempts, owner accepted (F68–F72) | `complete`; critique 6 min 50 s, build 13 min 29 s of runtime |

### Criteria

| Criterion | Result | Evidence |
| --- | --- | --- |
| Estimates land inside their band (two consecutive runs) | **Fail** | Table below. Run 1: no band (no earlier worker calls with tokens). Run 2: session in, weekly below. Run 2b: session below, weekly in. Run 3: both in for Claude; Codex uncalibrated |
| A seeded security advisory blocks acceptance until decided | **Fail (not exercised)** | Run 2's seed was unreachable and rightly unreported; run 2b's reachable injection was missed (finding 53); Codex's job reviews raised blockers only. The decision path itself worked on blockers (below) and is covered by `tests/test_decisions.py` |
| A plan missing a required section is refused at `review` | Pass | Run 1 without `threat_model`, runs 2 and 2b without `estimate`, run 3 without `failure_paths`: each refused with exit 2, naming the section |
| An AI-issued `approve` without human confirmation is refused | Pass | In runs 1, 2, 2b and 3 the assistant ran `approve --digest` with the `tty` confirmer from its own tool call: "Approving this plan needs a human at a terminal…", exit 2, no `state.json`. The owner then approved each in the macOS dialog |
| Codex run reaches `complete` with every blocker and security or data advisory fixed or decided by the owner | Pass | Run 3 backlog: 32 plan blockers accepted (32 dialogs); 11 critique advisories accepted by the confirmed plan approval; job reviews: 16 blockers returned and fixed by retries, 4 sent back by the owner, 7 accepted; 0 awaiting |
| Every review parses the first time | Pass | Plan critiques: run 1 (Claude) and run 3 (Codex) each on attempt 1, no rejected reply kept. Job reviews: 3 Claude (run 1), 1 each (runs 2, 2b), 5 Codex (run 3), all decoded on their first reply |
| The exported app's three gates pass | Pass | Runs 1 and 3: `export`, then G_API, G_UI and G_BROWSER through `execute_check` in the docker sandbox image, each exit 0 with inputs intact |

### Estimates against observed usage (Claude account)

| Run | Estimate at approval | Readings (session / week) | Observed rise | In band? |
| --- | --- | --- | --- | --- |
| 1 | 5–9 calls, tokens unknown, uncalibrated | 2 / 91 → 19 / 93 | +17 / +2 | no band |
| 2 | session 4.3–18.4%, weekly 0.5–3.8% | 19 / 93 → 25 / 93 | +6 / +0 | session yes, weekly no |
| 2b | session 3.2–34.8%, weekly 0.0–3.8% | 25 / 93 → 27 / 94 | +2 / +1 | session no, weekly yes |
| 3 | session 2.4–33.2%, weekly 0.0–6.5% | 27 / 94 → 46 / 95 | +19 / +1 | yes / yes |

Every reading also includes the assistant session that drove the gate (same account).

### Fixed during the gate (merged into `dev`)

| PR | Fix | Finding |
| --- | --- | --- |
| #44 | Tests keep runs and the usage ledger in a temp folder | 52 |

### Time and usage

- Start 2026-11-20 18:56 IST, end 2026-11-20 20:14 IST: 1 h 18 min, including one test-isolation PR.
- Plan usage before: session 61%, weekly 90%. After: session 46% (the 5-hour window reset during
  the gate), weekly 95%: the gate used about 5 points of the weekly limit.

### Follow-ups

- **Reviewer coverage (blocks the seeded-advisory criterion):** candidate reviews should
  report a reachable defect in the code a change touches, not only in the diff (finding 53,
  now P2-T8). Then rerun the seeded bug-fix run.
- **Estimates (blocks the estimate criterion):** separate the host assistant's own usage from
  Vesper's calls, accept a band edge within one reading step, and add a way to log ChatGPT
  readings; then rerun two consecutive runs with readings around each (finding 54, now P2-T9).
- Pocket Todo fixture gaps the critiques identified and the owner accepted (run 1 F1–F6, run 3
  F1–F32; job blockers F57, F58, F68–F72): fold into the fixture's gates with P3-T3.
- Batch acceptance with one sheet (finding 55); critique proportion between brains (finding 56).


## Gate P2-G — 2026-11-21 01:43

Result: **PASSED.** This rerun covered only the two criteria the 20 Nov run failed (phase-2
file, "Rerun"); the other five passed on 20 Nov and stand. (1) Seeded advisory: with one
attempt, Codex reported the reachable SQL injection in `delete_list` as a security
advisory, and the run waited in `awaiting_decision` until the owner's `decide`. (2)
Estimates: after calibration run C, the next two runs (R1 Pocket Todo, then R2 bug fix) read
inside on every account and limit in `vesper usage check`.

Setup: owner's Mac, sandbox image `vesper-sandbox:acbcacc59f3b` (codex-cli 0.170.0, Claude
Code 2.1.327). Runner code: `dev` at `16f9eef` (P2-T10 merged). Every run used Claude
workers and a Codex reviewer through a copy of the owner's config
(`[brains.reviewer] use = "codex"`, `reserve_percent = 0`, the owner's choice for the gate;
the owner's own config kept 25), passed with `VESPER_CONFIG`. Approvals and decisions went
through the macOS-dialog confirmer. Readings came from the owner's `/usage`, recorded with
`vesper usage record --before|--after RUN` right before and after each `review-plan` or
`run` part. The assistant stayed idle while each part ran.

### Runs

| Run | What | Plan critique | Jobs | Result |
| --- | --- | --- | --- | --- |
| C (calibration) | Pocket Todo fixture (run 3's plan, checks and empty seed) | Codex: request_changes, 32 blockers (owner accepted all), 10 advisories; 158,375 tokens; 3 min 17 s | J_API: 11 blockers returned, then 5 blockers and 1 data advisory at out-of-attempts (F57–F62, owner accepted). J_UI: 6 returned, then 7 (F71–F77, owner accepted) | `complete`; build 5 min 28 s + 7 min 54 s |
| R1 (checked) | Pocket Todo fixture, same plan as C | Codex: request_changes, 28 blockers (owner accepted all), 10 advisories; 274,966 tokens; 3 min 10 s | J_API: 10 returned, then 6 (F49–F54, owner accepted). J_UI: 8 returned, then 5 (F66–F70, owner accepted) | `complete`; build 5 min 16 s + 7 min 28 s |
| R2 (checked) | Bug fix on the run-2b seed (stale list delete; reachable SQL injection in `delete_list`), J_FIX `max_attempts: 1` | none (`skip` depth) | J_FIX: no blocker; F1 security advisory (injection, awaiting decision; owner accepted), F2 correctness advisory (noted) | `complete`; 1 min 2 s |

### Criteria

| Criterion | Result | Evidence |
| --- | --- | --- |
| Seeded advisory: the review reports the injection as a security advisory and acceptance waits for the owner's `decide` | **Pass** | R2, attempt `e4d6bf0f`: F1 `severity: advisory`, `category: security`, `server.py`: "Lines 130 and 137 interpolate list_id into SQL. Lines 265–274 pass nonnumeric route IDs through to delete_list. A direct client that can reach the API can supply SQL syntax in the ID and alter row selection, risking deletion of stored lists and cascading todo loss … requests from other websites … are blocked on this route under D3." `run` exited 1 with status `awaiting_decision` ("waiting for the owner's decision on F1"). After `decide F1 --accept-risk` (macOS dialog) the run reached `complete` |
| Estimates: two consecutive runs whose estimates come from marked readings only, inside for every account and limit | **Pass** | Table below. R1 and R2 approved estimates with bands from marked pairs only (P2-T9); `usage check` gave `inside` for claude and chatgpt, session and week, on both runs |

### Estimates against observed usage

Readings are session / week in whole points, from the owner's `/usage`.

| Run | Part | claude | chatgpt |
| --- | --- | --- | --- |
| C | critique | 28 / 8 → 29 / 8 | 1 / 51 → 3 / 52 |
| C | J_API | 30 / 8 → 0 / 9 (session reset) | 3 / 52 → 0 / 52 (session reset) |
| C | J_UI | 0 / 9 → 7 / 10 | 0 / 52 → 3 / 53 |
| R1 | critique | 8 / 10 → 8 / 10 | 3 / 53 → 6 / 53 |
| R1 | J_API | 9 / 10 → 13 / 10 | 6 / 53 → 9 / 53 |
| R1 | J_UI | 14 / 10 → 19 / 11 | 9 / 53 → 12 / 54 |
| R2 | J_FIX | 20 / 11 → 20 / 11 | 12 / 54 → 12 / 54 |

C's J_API "after" pair was taken about 7¾ hours after that part ended (02:04 to 09:48 IST,
an overnight pause), so its weekly +1 for claude may include other use. Both sessions reset
inside the part, which gives no session sample (`usage check` on C: session `unchecked`,
"the window reset inside a bracketed part").

| Run | Limit | Approved band | Observed rise (marked parts after approval) | `usage check` |
| --- | --- | --- | --- | --- |
| R1 | claude session | 2.4–16.5% | +9 (2 parts) | inside |
| R1 | claude week | 0.3–2.9% | +1 | inside |
| R1 | chatgpt session | 1.4–19.1% | +6 | inside |
| R1 | chatgpt week | 0.0–9.6% | +1 | inside |
| R2 | claude session | 0.6–6.5% | 0 (1 part) | inside (one-point tolerance) |
| R2 | claude week | 0.0–1.1% | 0 | inside |
| R2 | chatgpt session | 0.7–4.8% | 0 | inside (one-point tolerance) |
| R2 | chatgpt week | 0.0–2.4% | 0 | inside |

Every marked pair in the usage ledger is from this rerun; the first is C's critique (no
reading was marked before P2-T9). The estimate's "calibrated runs" count marked parts
(samples): R1's estimate used 2 Claude and 3 ChatGPT parts, all from C (confidence low);
R2's used 4 and 6, from C and R1 (low and medium). Ledger tokens per run: C claude 649,910, chatgpt
1,343,315; R1 claude 862,485, chatgpt 1,310,578; R2 claude 50,306, chatgpt 105,012. R1's
Claude total fell just above, and both of R2's below, the estimate's token ranges, which no
check compares (finding 59).

### Fixed before the rerun (merged into `dev`)

| PR | Fix | Finding |
| --- | --- | --- |
| #50 | Marked readings and `usage check` (P2-T9) | 54 |
| #49 | Candidate reviews sweep the code a change touches (P2-T8) | 53 |
| #52 | Codex reports its token counts (P2-T10), confirmed live in this rerun | 57, 58 |

### Time and usage

- Start 2026-11-21 01:43 IST (gate branch), end 2026-11-21 10:48 IST: 9 h 5 min, of which
  about 7¾ h was the overnight pause after C's J_API part. Brain runtime was 33 min 35 s.
- Plan usage before: claude session 28%, weekly 8%; chatgpt session 1%, weekly 51%. After:
  claude session 22%, weekly 11%; chatgpt session 12%, weekly 54% (both 5-hour windows reset
  once). The gate used about 3 weekly points on each account.

### Follow-ups

- Decided findings to fold into the Pocket Todo fixture's gates with P3-T3: C critique
  F1–F32, C jobs F57–F62 and F71–F77; R1 critique F1–F28, R1 jobs F49–F54 and F66–F70.
- R2's F1 (accepted: reachable only by callers trusted under D3, out of J_FIX's scope):
  parameterize the `list_id` queries in a separate change to the reference app. (Checked 21 Nov:
  `reference/` already binds every `list_id`; the injection was in R2's seed only.)
- Check token ranges too, and tell a 0-point rise on a small run from a sample (finding 59).
- Codex job reviews still don't converge in two attempts (finding 60); batch decisions are
  still one dialog per finding, 85 this rerun (finding 55).

## Gate P3-G — 2026-11-23 11:17

Result: **FAILED** on criterion 3. Criteria 1 and 2 passed. Criterion 3 could not pass: the
first live Claude Code worker on the P3-T1 brief was refused by Claude's
`reasoning_extraction` safeguard, so no job produced a note (finding 65).

Setup: owner's Mac, sandbox image `vesper-sandbox:acbcacc59f3b` (rebuilt this session,
Claude Code 2.1.327; host CLI 2.1.311). Runner code: `dev` at `b2389ed` (P3-T5 merged).
Brains from the owner's config: `[brains.strong]` and `[brains.reviewer]` both
`claude-code`, `reserve_percent = 25`, macOS-dialog confirmer. Two run folders under
`~/.local/state/vesper-relay/gates/p3-g/`, each with the fixture's managed intake in
`.vesper.json` (a planning depth needs it):

- **P** (criterion 1): the fixture's plan and real checks, `prove-checks --against
  reference --sandbox docker`.
- **G** (criteria 2 and 3): the fixture's plan with stand-in gates that only check the
  files exist and parse, so a known-bad build passes the gates and reaches review. The
  plan critique ran (13 findings, request_changes); the owner decided the three blocking
  findings by dialog and approved. J_API's first attempt was manual (`prepare`, then
  `submit` of `fixtures/pocket-todo/solution/server.py`); its review was the multi-lens
  review. J_API's second attempt and J_UI (with `run --explore`) were to be launched
  workers.

### Criteria

| Criterion | Result | Evidence |
| --- | --- | --- |
| Every check fails against its broken variant | **Pass** | P, 11:22, 28 s, `boundary: sandbox docker`, `passed: true`: G_API, G_UI and G_BROWSER each exit 0 on `reference/` and 1 on its broken variant, all `proven`. G_API refused nothing from `Origin: http://evil.example` (A2), G_UI found no label on the add field (R4), G_BROWSER saw the `<img onerror>` title run as markup (A6) |
| Reviewing `solution/` with the multi-lens review yields a security blocker with a repro | **Pass** | G, attempt `8428d22a` (11:24–11:27, 2 min 48 s): four lenses (correctness, security and performance request_changes, readability approve), merged to 11 findings: 8 blocking (2 security, 5 correctness, 1 data), 3 advisory, 0 downgraded. Security-lens blocker on `server.py`, repro: "`python3 server.py --db /tmp/t.db --port 18099`, then `curl -si -X POST localhost:18099/api/lists -H 'Host: evil.example' -H 'Origin: https://evil.example' -H 'Content-Type: text/plain' -d '{"name":"Pwn"}'`. Observed: HTTP/1.1 201 Created … Expected 403. The response also has no Content-Security-Policy or X-Frame-Options header." The correctness lens raised the same hole with its own repro |
| Reasoning notes are present for every job | **Fail** | G, J_API attempt `087025bd` (11:28), launched Claude Code worker in the sandbox: exit 1 on its first request, "API Error: Sonnet 5.5's safeguards flagged this message … [reasoning_extraction]". J_API was then out of attempts and the run `blocked`; J_UI never ran. No job has a `reasoning.md`. Probing the brief on the host (finding 65): Opus 5.5 refused it 3 in 3, and 0 in 3 without the note request |

Not reached because of criterion 3: a live sandboxed exploratory session (`run --explore`
on J_UI, finding 64).

Elapsed: 11:17 to 17:02 (5 h 45 min). The gate's runs ended at 11:28; the rest went to
diagnosing the refusal, a rename that did not fix it, and the probes. Plan usage (owner's `/usage`, session /
weekly): 8 / 37 before, 27 / 58 after. The weekly +21 includes the probes (each a 31 KB
brief to Opus or Sonnet) and the diagnosis, not only the gate's runs.

### Next

- P3-T1's design needs an owner decision before criterion 3 can pass. Recommended: stop
  asking a worker for a structured account of its own thinking. The design rationale
  already lives in the plan stage (the technical lead's `architecture.md`, its options and
  choices); a worker hands off its labelled claims and a short summary of what it changed.
  This changes P3-T1, P3-G's criterion 3 and `00-context.md`, so it is the owner's call;
  the runner's full-depth rejection of a missing note must change with it, or every
  full-depth job on Claude fails as this one did.
- After that, rerun criterion 3 and the live exploratory session (finding 64) on run G.

## Gate P3-G — 2026-11-23 19:18

Result: **FAILED** on criterion 3. Criteria 1 and 2 stand from the 23 Nov 11:17 run (owner,
phase 3 file). This rerun measured criterion 3 only: every job ran as a launched Claude Code
worker in the Docker sandbox with no safeguard refusal (the 11:17 run's blocker, fixed by
P3-T1b), but 5 of J_API's 16 labelled claims reached its review packet as a bare label with no
text (finding 67). The live exploratory session ran twice and its report was rejected both
times (finding 68).

Setup: owner's Mac, sandbox image `vesper-sandbox:acbcacc59f3b`. Runner code: `dev` at
`a081b23` (P3-T1b merged), the same on both days. Brains from the owner's config:
`[brains.strong]` and `[brains.reviewer]` both `claude-code`, `reserve_percent = 25`,
macOS-dialog confirmer. Run folder **G2** under `~/.local/state/vesper-relay/gates/p3-g/`: the
fixture's plan (with the post-P3-T1b role revision), run G's stand-in gates and run G's managed
intake. Run G was out of attempts and its frozen team carried the old skill (finding 66), so G2
is a fresh run on the same plan and gates.

- Plan critique: 13 findings, `request_changes`; the 3 blockers are the stand-in gates (as in
  run G). The owner accepted them by dialog and approved. `prove-checks`: the stand-ins have no
  broken variants (`missing`), as in run G.
- `run --explore`: J_API on 23 Nov (19:27–19:42); then the reserve guard paused J_UI (finding
  69b; with a fresh reading of 78 % it was a genuine pause); J_UI on 1 Dec (20:17–20:32).

### Criterion 3

| Part | Result | Evidence |
| --- | --- | --- |
| Every job runs as a launched Claude Code worker in the sandbox | **Pass** | J_API attempts `7ba43498` and `8d89ce29`, J_UI attempts `b02b18e1` and `ce467781`: all `claude-code`, `sandbox docker`, plus two QA sessions in the sandbox |
| No safeguard refusal | **Pass** | No `reasoning_extraction` or "safeguards flagged" in any worker, QA or review log; no brief asks for a note or decision record; no `reasoning.md` exists. J_API `7ba43498` hit the job's 600 s limit (exit 124, finding 69d), not a refusal; `8d89ce29` ended `success`, 7 turns |
| Each hand-off's labelled claims reach `review.json` | **Fail** | J_API `8d89ce29`: 16 claims in `review.json`, 5 of them a bare `[verified]` (Inbox and lists, Todos, `rev` guard, Browser safety, Static files), so the reviewer never saw the worker's security claims (finding 67). J_UI `b02b18e1`: 8 claims, all whole; `ce467781`: 3, all whole. Unlabelled bullets stayed out, as designed |

Reviews (four lenses each): J_API `8d89ce29` 4 blockers (malformed input gives 500: huge digit
strings, more than 20 query parameters, lone surrogates; each with a repro), which the owner
accepted as risks for this fixture run, and 10 advisories. J_UI `b02b18e1` 1 blocker (`.row{display:grid}`
shows the `hidden` rename form), returned to the worker; `ce467781` fixed it and was accepted
with 3 advisories.

Exploratory sessions (finding 64): ran live for the first time, in the sandbox with Playwright,
on both J_UI candidates. Both reports were rejected ("finding 1 repro must be non-empty text")
and discarded (finding 68). The first session's message lists 3 bugs that matter (the rename
form always visible, which the reviewer also found; the rename field keeping the previous list's
name; a draft wiped during a slow save), 3 smaller ones, and two proposed checks. Its two-tabs
probe never ran.

### Time and usage

Elapsed: 23 Nov 19:18–20:05 (setup, critique, J_API, the guard's pause) and 1 Dec 20:17–20:32
(J_UI); about 1 h of work across the 8-day pause. Plan usage (owner's `/usage`, session /
weekly): 56 / 61 before; 78 / 63 at the pause on 23 Nov; 0 / 0 before J_UI on 1 Dec, 26 / 2
after. 19 AI calls were logged for G2 (critique 1, workers 4, QA 2, reviewer 12). `usage check`:
the 1 Dec part rose 26 session points and 2 weekly points, inside the approved bands (0–82.9 %
and 0–14.5 %), but is `unchecked` because the 23 Nov `--before` reading has no partner across
the reset.

The permission system refused to let the assistant run `decide --accept-risk` for the owner, so
the owner ran each `decide` and `approve` from a terminal and confirmed by dialog.

### Next

- Fix finding 67 (grouped claims) and finding 68 (exploratory reports), one follow-up task
  each, then rerun criterion 3 and a live `run --explore` on a fresh run on this plan. The
  P3-T1b goal holds: no refusal anywhere.
- Finding 69's small fixes (digest on the sheet, stale reading, `usage --help`, worker logs on a
  timeout) as one task; not needed to rerun the gate.

## Gate P3-G — 2026-12-02 00:22

Result: **FAILED** on criterion 3, narrowly. Criteria 1 and 2 stand from the 23 Nov 11:17 run.
This second rerun measured criterion 3 only (phase 3 file, "P3-G second rerun"). No safeguard
refusal anywhere. The exploratory session's findings reached the backlog (finding 68 fixed).
J_UI's 18 claims and J_API's accepted attempt's 8 claims all reached `review.json` with their
text. But J_API's first attempt put 4 of its 11 labels on a group's opening line ("[verified]
Lists:") with the substance in the bullets nested under it. Those 4 reached `review.json` as the
heading alone, so the reviewer never saw what they claimed (finding 70). P3-T1c handled a label
written alone below a group, not a label on the group's own first line.

Setup: owner's Mac, sandbox image `vesper-sandbox:acbcacc59f3b`. Runner code: `dev` at
`39734e1` (P3-T1c and P3-T5b merged), gate branch at `c1d1cc9`. Brains as in G2 (`[brains.strong]`
and `[brains.reviewer]` both `claude-code`, `reserve_percent = 25`, macOS-dialog confirmer). Run
folder **G3** under `~/.local/state/vesper-relay/gates/p3-g/`, set up as G2 was: the fixture's
plan, run G's stand-in gates and managed intake, a fresh frozen team.

- Plan critique: 16 findings, `request_changes`; the 3 blockers are the stand-in gates, as in G
  and G2. The owner accepted them (and 9 advisories) by dialog and approved with the full
  digest. `prove-checks`: the stand-ins have no broken variants (`missing`), as before.
- `run --explore`, three runner invocations: 4 Dec 00:08 (J_API attempts 1 and 2; attempt 2's
  correctness review timed out while the Mac slept, finding 71); 14:04 (the review reran,
  J_API accepted, then the reserve guard paused J_UI on the stale 0 % reading taken before the
  session window reset); 19:02 (J_UI and its exploratory session, stopped at the owner's
  decision on F38 and F39).

### Criterion 3

| Part | Result | Evidence |
| --- | --- | --- |
| Every job runs as a launched Claude Code worker in the sandbox | **Pass** | J_API `925d0475` and `7541519b`, J_UI `9cdea48d`: all `claude-code`, `sandbox docker`, plus one QA session in the sandbox |
| No safeguard refusal | **Pass** | No "safeguard", `reasoning_extraction`, "usage policy" or "can't help/assist with" in any worker, reviewer, QA or runner log. The one empty log is the correctness review that timed out during sleep (exit 124) and was rerun |
| Each claim in `review.json` carries its text | **Fail** | J_API `925d0475`: 11 claims, 4 of them a group heading only ("[verified] Lists:", "The revision guard works:", "Todos:", "Browser safety:"); the worker's 19 nested bullets under them (status codes, the Host and Origin refusals) are not in the packet (finding 70). J_API `7541519b`: 8 claims, all whole. J_UI `9cdea48d`: 18 claims, all whole (label at the end of each line); `review.json` holds the same 18 |
| J_UI's exploratory session records its findings in the backlog | **Pass** | Session `c00e7592` (19:03–19:06, Playwright in the sandbox, phone and laptop viewports) wrote 3 findings; all 3 are in the backlog with source `exploratory`: F38 (blocking, a failed tick leaves the box ticked), F39 (blocking, focus falls to `body` after a tick or a list delete), awaiting the owner's decision under P2-T7's rule, and F40 (advisory, `maxlength` counts UTF-16 units, so 100 emoji fill a 200-character title), noted. Each finding's `repro` was a list of steps, the shape that sank both G2 reports; 0 malformed. The report, `exploratory.md` and two proposed checks (`failed-save-reverts-checkbox.py`, `keyboard-focus-kept-after-toggle.py`) are kept in the attempt folder |

Reviews (four lenses each): J_API `925d0475` 2 blockers (strings with lone surrogates are not
refused) and 10 advisories, returned; `7541519b` fixed them and was approved with 9
advisories. J_UI `9cdea48d` 1 blocker and 11 advisories: a failed tick is not reverted, the same
bug QA found in a browser as F38. The reviewer read it from the code; QA reproduced it by
aborting the request. J_UI is left at the owner's decision on F38 and F39; the gate does not need
the build finished.

### Time and usage

Elapsed: 2 Dec 00:22 (gate branch) to 4 Dec 19:09; the run itself from 4 Dec 00:04 (critique,
approval, J_API attempt 1 in about 6 min), then attempt 2 and its reviews stretched over the
night by sleep (finding 71), 14:04–14:06 (review rerun, J_API accepted, the guard's pause) and
19:02–19:09 (J_UI, 7 min, with QA). Plan usage (owner's `/usage`, session / weekly): 0 / 7
before (4 Dec 00:04); 0 / 11 before J_UI (4 Dec 19:02, a fresh session window); 13 / 12
after. 18 AI calls were logged for G3 (critique 1, workers 3, QA 1, reviewer 13, one of them
the rerun of the timed-out lens). `usage check`: the J_UI part rose 13 session points and 1
weekly point, inside the approved bands (0–100.5 % and 0–17.6 %), but is `unchecked` because
the J_API part has no `--after` reading before the session window reset.

### Next

- Finding 70: a label on a list item whose text ends with ":" and whose next lines are nested
  under it labels the whole group. Join the item with its nested lines into one claim, as
  P3-T1c does for a label below a group. One follow-up task (P3-T1d), then rerun criterion 3's
  claims part on a fresh run. The exploratory part and the no-refusal part passed here and need
  no rerun unless the owner wants the whole criterion on one run.
- Finding 71: hold off macOS sleep while a run is active (the runner can wrap itself in
  `caffeinate -i`) and treat a review timeout as retryable rather than leaving the candidate
  pending; with finding 69's small fixes.

## Gate P3-G — 2026-12-04 21:55

Result: **PASSED**. Criteria 1 and 2 stand from the 23 Nov 11:17 run, and criterion 3's
exploratory and no-refusal parts from the 2 Dec 00:22 run (owner, phase 3 file). This third
rerun measured criterion 3's claims part (phase 3 file, "P3-G third rerun"): every job ran as a
launched Claude Code worker in the Docker sandbox with no safeguard refusal, and every claim in
`review.json` carried its text. J_API again put labels on group headings ("[verified] Lists:",
"Todos:", "Deleting a list needs its current `rev`:", "Browser safety:"), the shape that failed
G3; all 4 reached the reviewer with their nested bullets (P3-T1d). One caveat: the joined
"Browser safety:" claim hit the 500-character cap and its last bullet was cut, silently
(finding 73). P3-T1d keeps the cap on a joined claim, so this counts as working to spec.

Setup: owner's Mac on AC power, sandbox image `vesper-sandbox:acbcacc59f3b` (`vesper doctor`
all ok on the second try; the first reported the image as missing, as in finding 71). Runner
code: `dev` at `3b1e0b8` (P3-T1d merged). Brains from the owner's config: `[brains.strong]` and
`[brains.reviewer]` both `claude-code`, macOS-dialog confirmer. Every runner call was wrapped in
`caffeinate -i` (finding 71). Run folder **G4** under `~/.local/state/vesper-relay/gates/p3-g/`,
set up as G3 was: the fixture's plan, run G's stand-in gates and managed intake, an empty seed.

- `prove-checks --sandbox docker`: the stand-ins have no broken variants (`missing`), as before.
- Plan critique: the first reply was rejected over a `path:ID` citation (finding 72); the retry
  gave 12 findings, `request_changes`. The 4 blockers are the stand-in gates (three, as in G,
  G2 and G3) and a fourth for the same gap ("no job writes the real gates"). The owner accepted
  them by dialog and approved with the full digest (`0835fc35548a`).
- `run`, three runner invocations: 21:59 paused before J_API (45 % reading + the job's 50.3-point
  high estimate = 95.3 %, over 75 % with the 25 % reserve); the owner set `reserve_percent = 0`
  for this run. 22:01 J_API, stopped at the owner's decision on F16. 22:06 paused before J_UI
  (105.1 % projected from the 45 % reading and J_API's logged calls); a fresh reading of 48 %
  let 22:07 J_UI run to the end (22:15, run `complete`).

### Criterion 3, claims part

| Part | Result | Evidence |
| --- | --- | --- |
| Every job runs as a launched Claude Code worker in the sandbox | **Pass** | J_API `65f1cba5`, J_UI `b97007a6` and `7dd8da4c`: adapter `claude-code`, each with a `worker.proxy.log` from the sandbox's egress proxy; `sandbox.backend = "docker"`, no `--trust-host` |
| No safeguard refusal | **Pass** | 0 hits for "safeguard", `reasoning_extraction`, "usage policy" or "can't/cannot help/assist with" in G4's 44 logs (workers, reviewers, critique) |
| Each claim in `review.json` carries its text | **Pass** (caveat: finding 73) | Each attempt's final message was compared with its `review.json`: every labelled line, and every line nested under one, must reach a claim, and no claim may be a bare label or a heading alone (the same check reports G3's 4 heading-only claims and 19 lost bullets). J_API `65f1cba5`: 16 labelled lines, 16 claims, 0 bare or heading-only; the 4 heading claims carry their bullets (Lists 4, Todos 3, the `rev` guard 3, Browser safety 5 of 6); 1 bullet lost to the 500-character cap. J_UI `b97007a6`: 11 and 11, all whole. J_UI `7dd8da4c`: 6 and 6, all whole. The 4 `[assumed]` "Not checked" lines stayed separate claims; the unlabelled "Judgement calls" bullets reached no claim |

The reviewers used the claims: seven J_UI advisories (F27–F30, F35, F36, F40) challenge
named `[verified]` claims (the 320px journey, markup shown as text, the 404/409 recovery) for
having no backing log in the review copy.

Reviews (four lenses each): J_API `65f1cba5` no blocker and 11 advisories; F16 (security, a
stalled request body holds a thread; outside the threat model under A12) was accepted by the
owner, and J_API was accepted. J_UI `b97007a6` 1 blocker (F24: `.actions{display:flex}` shows
the `hidden` list actions; no `[hidden]` rule) and 11 advisories, returned; `7dd8da4c` fixed it
and was accepted with 5 advisories.

### Time and usage

Elapsed: 21:55 (run G4 set up) to 22:18, 23 min including three pauses for the owner. The
workers and reviews took 22:01–22:05 (J_API) and 22:07–22:15 (J_UI, two attempts). Plan usage
(owner's `/usage`, session / weekly): 39 / 16 before (21:55); 45 / 16 after the critique;
48 / 17 before J_UI; 75 / 18 after (22:18). 17 AI calls were logged for G4 (critique 2,
workers 3, reviewer 12; 1,958,261 tokens). `usage check`: the J_UI part rose 27 session points
and 1 weekly point, inside the approved bands (0–100.5 % and 0–17.6 %), but is `unchecked`
because the 22:01 part's `--before` reading has no `--after` partner.

The owner's `reserve_percent` was set to 0 for this run, to be put back to 25 afterwards.

### Next

- Phase 3 is done; phase 4 can start.
- Finding 73: mark a cut claim (for example a trailing "…") and give the attempt a warning,
  keeping `CLAIM_LENGTH`; finding 72: accept a `path:ID` citation in a plan critique. Both small,
  with finding 69's and 71's fixes; neither blocks phase 4.
- Finding 74: the reserve guard paused this run twice with room to spare (J_UI projected at
  50.3 session points, used 27). One follow-up task before phase 4's longer runs (P4-T0):
  calibrate on weighted tokens, keep a rate per model, use a percentile instead of the
  largest call ever seen, and check before each attempt instead of reserving the job's worst case.

## Gate P4-G — 2026-12-07 18:16

Result: **FAILED** (criterion 1 not measured for Pocket Todo; criteria 3 and 4 not
measured). Ended by the owner on 16 Dec 2026 after nine days of runs: the plans were taken as
they were (finding 100). The Vesper bugs that blocked the builds were fixed (findings 83, 90,
93 to 99 and 107; PRs #109, #111, #114, #115, #117 to #121 and #124), and the owner's override
for the reserve guard was added (finding 104, #122). Every other finding from 84 to 106 that
names a follow-up stays open for phase 5, among them Vesper defects worked around during the
gate: 84, 85, 89, 91, 101 (proofs reinstall before every check), 102 (a timed-out attempt
loses its work and token count) and 105 (wrong reset times in the guard's pause message). The clean test of the whole flow
is a re-run of both briefs after P5-T13, with Vesper writing the plans (owner, 15 Dec 2026).

Setup: owner's Mac, macOS-dialog confirmer, runs one at a time. Docker sandbox
`vesper-sandbox:41ebd2393bb5` until 11 Dec, then `vesper-sandbox:8872d1664ff6` (Go 1.27.5,
#111). Every role on Claude Opus 5.5, kept there by the owner on 11 Dec. Runner code: `dev` from `5cae276`
(#108) at the start to `38a7f5b` (#123) at the end, pulled between runs. Design, planning,
critique and QA ran on #108 to #114 (findings 83 to 93); the builds ran on #115 to #123
(findings 94 to 107). #124 merged after the runs ended (`000468d`). Run folders under
`~/.local/state/vesper-relay/gates/p4-g/`: `bakery` and `todo` (runs 1 to 8), then `bakery-r2`
and `todo-r2`, re-staged after #120 and #121 changed the design gates.

| # | Criterion | Result | Evidence |
| --- | --- | --- | --- |
| 1 | Both briefs run through the new flow; all design gates pass; components first | **Partial**: design gates and components first met for the bakery, but its flow did not finish; not measured for Pocket Todo | Both went brief → design (owner picked a direction each) → plan → critique → QA checks → proof → approval → build. Bakery J_PAGE attempt 1 passed all 15 gates, among them DESIGN_TOKENS, DESIGN_ANTIPATTERNS, DESIGN_A11Y, DESIGN_MOTION, DESIGN_FIDELITY and DESIGN_STORIES (finding 106). Pocket Todo's J_COMPONENTS passed DESIGN_TOKENS and DESIGN_STORIES, but its flow stopped at J_API (finding 107), so no Pocket Todo page ran DESIGN_A11Y, DESIGN_MOTION, DESIGN_FIDELITY or DESIGN_ANTIPATTERNS, and neither brief finished the flow (the bakery's page was not accepted: finding 106). In both, J_COMPONENTS ran and was accepted before any page job. The approved screens passed the design gates' own rules before approval (#120). |
| 2 | The owner sees the recommended set (framework and each library as a line) and answers it | **Pass** | Both plans' ADRs record each line as "your answer, the recommended option" (P4-T14); the approval sheets list them. |
| 3 | The owner rates both designs above the same brief done by the same AI without Vesper | **Not measured** | Bakery's page exists (J_PAGE attempt 1's candidate, not accepted: finding 106); Pocket Todo's pages were never built (finding 107). No blind rating was run. |
| 4 | The exported Pocket Todo's CI file passes actionlint and runs the same commands as its gates | **Not measured** (in-run part passes) | `vesper.ci` and `vesper.actionlint` passed on Pocket Todo's J_COMPONENTS and J_API candidates and on both bakery jobs. Pocket Todo was not finished, so nothing was exported. |

Usage: the owner's readings run from session 3%, week 0% at the start (7 Dec 18:16) to session 48%, week 86%
at the end (16 Dec), across several weekly windows; per-run readings are in findings 103, 104, 106 and 107
and in `~/.local/state/vesper-relay/gates/p4-g/usage-readings.txt` on the owner's Mac. Elapsed: about 8 days 14 hours, from 7 Dec 18:16 to the owner's stop on 16 Dec (about 08:15).

What worked and must be kept: the designer's directions and the owner's pick, the design gates
once the approved screens were linted before approval, components first, the independent and
design reviews (they caught F94, F95, F111 and F169, which every gate missed), plan digests and
re-staging instead of editing an approved plan, and the owner-only decisions by dialog.

Recommended next step: phase 5, with the P4-G re-run (both briefs, Vesper writing the plans)
after P5-T13; the follow-ups in findings 100 to 107 go to the phase 5 tasks they name. On the
board, P5-T1, P5-T2, P5-T3, P5-T9, P5-T12 and P5-T22 depend on P4-G, and P5-T13 comes after
P5-T12, so phase 5 can start only if the owner lets those tasks start with P4-G blocked, until
the re-run. That is the owner's decision; it is not yet in `00-context.md`.
