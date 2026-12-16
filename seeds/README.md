# Starter seeds

Working starter projects for `vesper start --mode build --seed NAME` (P4-T8). Each one is a
folder with the project and a manifest beside it, `<name>.json`:

```json
{"description": "...", "build": {"ignore": [...], "setup": [[...]]}, "checks": [command gates],
 "decisions": [{"id": "framework", "choice": "Vite + React", "packages": ["vite", "@vitejs/plugin-react"]}]}
```

`start` copies the folder into the run's `seed/` and drafts `plan/contract.json` with the
manifest's `build` step and command gates; the planner assigns the gates to jobs and QA adds
its own checks. The manifest's `decisions` are the choices the seed presumes (P4-T14): `start`
drafts each as an open owner decision in `plan/planning.json`, and the owner accepts or changes
it. The rules every seed keeps (`tests/test_seeds.py` and `tests/test_owner_choices.py` check
them):

- **Every direct dependency belongs to one decision.** The packages of the manifest's
  `decisions` are exactly the seed's direct dependencies (`package.json`'s four dependency
  fields, `go.mod`'s direct requires), so a fresh seeded candidate passes the runner's
  dependency check once those decisions are accepted.

- **Exact versions**, checked when the seed was last updated, with the lockfile committed
  (`pnpm-lock.yaml`; `go.mod` for the Go API, whose only dependency is the standard library).
  The Node seeds name the sandbox image's pnpm in `packageManager` and its Playwright in
  `@playwright/test`, and their lockfile is made with that pnpm.
- **Gates that pass out of the box, in the sandbox.** Build setup (the only gate-side step
  with network) installs the dependencies; every gate then runs with no network.
  `VESPER_SEED_GATES=1 python3 -m unittest tests.test_seeds.SeedGateTests` runs each seed's
  setup and gates through the runner in the Docker sandbox.
- **CI is not a second list.** `.github/workflows/ci.yml` follows
  `team/knowledge/technical-lead/ci.md` and runs the gate commands word for word, plus Trivy on
  the lockfiles (and on the image, for a project with a Dockerfile).
- **One theme source.** The Node seeds' `scripts/theme.mjs` (the same file in both) turns
  `tokens.json`, the designer's W3C tokens, into `src/styles/theme.css` for Tailwind v4 and
  shadcn/ui; the `theme:check` gate fails while they disagree.

| Seed | Stack | Gates |
| --- | --- | --- |
| `vite-app` | Vite, React, TypeScript strict, Tailwind v4, shadcn/ui, Redux Toolkit and RTK Query, React Router, React Hook Form and Zod, Vitest and Testing Library, Playwright, Storybook, ESLint and Prettier, pnpm | `APP_THEME`, `APP_TYPES`, `APP_LINT`, `APP_FORMAT`, `APP_TEST`, `APP_BUILD`, `APP_STORYBOOK`, `APP_E2E` |
| `astro-site` | Astro, React islands, Tailwind v4, shadcn/ui, Motion, Prettier, pnpm | `SITE_THEME`, `SITE_CHECK`, `SITE_FORMAT`, `SITE_BUILD` |
| `go-api` | Go standard library: `net/http`, `slog`, health and readiness, `api/openapi.yaml`, `migrations/` | The six Go quality gates (`GO_GATES` in `builder/qa.py`), with the build step `GO_BUILD` that fetches the vulnerability database |

## Updating a seed

Change versions in `package.json` (or the tool versions in `sandbox/Dockerfile` and the Go
seed's `ci.yml`), then remake the lockfile with the image's pnpm and run the gates in the image:

```sh
docker run --rm -v "$PWD/seeds/vite-app:/work" -w /work -u "$(id -u):$(id -g)" -e HOME=/tmp \
  vesper-sandbox:<tag> pnpm install
```

Delete the `node_modules/` this leaves before committing. pnpm's minimum release age holds back
a version published in the last day: pin the release before it rather than adding an exclusion.
pnpm also stops on any dependency build script `pnpm-workspace.yaml` does not name (`allowBuilds`).
