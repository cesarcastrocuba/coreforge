# What is CoreForge

CoreForge is the common base of the forges. It holds what every repository of the project shares,
so each forge (HandbookForge, DocForge, DiagramForge, DesignForge, MediaForge) keeps only its own
product logic.

## What it gives

- **The SDLC baseline.** Reusable GitHub workflows in four tiers (hygiene, code, content, pages),
  the caller templates, the repository settings and the release workflow. Every repository calls
  them pinned to a released CoreForge commit: nothing is copied by hand
  ([Tiers and checks](tiers.qmd)).
- **The registry.** `sdlc/repos.json` lists every repository with its kind, site, layer, tiers and
  tools, and the shared stack: the Python, Quarto and uv versions and the release each forge pins
  ([Registry and stack](registry-and-stack.qmd)).
- **The `coreforge` package.** A Python package with no dependency outside the standard library:
  the result model and exit codes, build metadata and checksums, pin and stack checks, the site
  check, documentation currency, and the parts of the forge sites ([Baseline](../baseline/index.qmd)).
- **The `coreforge` command.** The checks a workflow runs without a forge installed
  ([Commands](../reference/commands.qmd)).

## Who uses it

| Caller | What it takes |
| --- | --- |
| Every repository of the project | The hygiene tier (spelling, workflow lint, secret scan, conventions, documentation checks) |
| Repositories with code | The code tier (ruff, mypy, pip-audit, licences, tests on the minimum Python, architecture and coverage) |
| Books and case sites | The content tier |
| Every site | The pages tier: a pull request builds the site as the deployment does, and the deployed site is checked |
| The forges | The `coreforge` package, pinned to a released commit |

The list, read from the registry, is on [Callers](../examples/callers.qmd).

## Tech stack

| Part | What it is |
| --- | --- |
| Language | Python, standard library only (the stack's version is on [Dependencies and versions](../reference/dependencies.qmd)) |
| Workflows | GitHub Actions reusable workflows, each action pinned by commit |
| Tools the workflows run | typos, editorconfig-checker, actionlint, gitleaks, ruff, mypy, pip-audit, CodeQL |
| Releases | `release.yml` by `workflow_dispatch`, with checksums, an SBOM and signed provenance |
| This site | Quarto, with the look of DesignForge and the template of CoreForge |
