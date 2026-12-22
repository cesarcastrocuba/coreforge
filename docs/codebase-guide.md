# Codebase guide

Where things are in the repository, and where a change goes.

| Folder or file | What it holds |
| --- | --- |
| `.github/workflows/reusable-*.yml` | The reusable workflows: hygiene, code, content, pages, release |
| `.github/workflows/*.yml` | CoreForge's own CI, which calls its own reusable workflows (the copy under test) |
| `sdlc/README.md` | The SDLC baseline, cut into the Baseline pages of this site |
| `sdlc/repos.json` | The registry; `make registry` copies it to `src/coreforge/registry.json` |
| `sdlc/templates/` | What a caller copies: workflows, Dependabot, `SECURITY.md`, `_typos.toml` |
| `sdlc/rulesets/`, `sdlc/repo-settings.sh` | The repository settings the Owner applies |
| `docs/contract.md` | The forge contract and the package reference, cut into pages of this site |
| `docs/decisions.md` | The `CF-DEC` register |
| `src/coreforge/cli.py` | The `coreforge` command: one sub-command per check |
| `src/coreforge/result.py`, `doctor.py` | The result model and the environment check |
| `src/coreforge/repos.py`, `stack.py`, `stacksync.py` | The registry, the stack checks, the alignment pull requests |
| `src/coreforge/docs.py`, `currency.py` | The documentation checks and generated blocks |
| `src/coreforge/site.py`, `sitecheck.py`, `contrast.py` | Site files and the deployed-site check |
| `src/coreforge/quartosite.py`, `projectsite.py`, `sitebuild.py` | The common template of the forge sites |
| `src/coreforge/docsite.py` | The older one-column docs-site generator (the platform until phase F6) |
| `docsite/` | This site's build (`python -m docsite build`) |
| `tests/` | One test file per module; `test_input_safety.py` holds the hostile-input tests |
| `scripts/check_baseline.sh` | Checks the baseline files are consistent |

## Where a change goes

| Change | Files |
| --- | --- |
| A new check | `src/coreforge/<module>.py`, a sub-command in `cli.py`, its test, the module's section of `docs/contract.md` |
| A workflow input | `reusable-*.yml`, the template in `sdlc/templates/`, `sdlc/README.md`, `CHANGELOG.md` |
| A repository | `sdlc/repos.json`, then `make registry` |
| A page of this site | `docs/` for a page of its own; `sdlc/README.md` or `docs/contract.md` for a Baseline page; `docsite/build.py` for where it goes |
