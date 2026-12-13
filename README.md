# CoreForge

The common base of the forges (the whole family: <https://cesarcastrocuba.github.io/forge-platform/>).
CoreForge holds what every repository shares, so each forge keeps only its own product logic.
Documentation site: <https://cesarcastrocuba.github.io/coreforge/>.

| Part | State | Where |
| --- | --- | --- |
| SDLC baseline: reusable workflows, caller and policy templates, repository settings | Shipped | [`sdlc/README.md`](sdlc/README.md) |
| The forge contract and the `coreforge` Python package: result model and exit codes, `doctor` probes, `build-info.json`, `SHA256SUMS` and reproducible archives, short CI reports, release, pin and stack checks, static-site helpers and the deployed-site check, documentation currency, visual evidence (extra `evidence`) and the docs-site generator | Shipped (see [`CHANGELOG.md`](CHANGELOG.md) for the release) | [`docs/contract.md`](docs/contract.md) |
| The repository registry: every repository's kind, site, checks and state, and the shared stack (Python, Quarto, uv, actions, forge releases), shipped in the package | Shipped | [`sdlc/repos.json`](sdlc/repos.json) |

Product logic stays in each forge: book cross-references and profiles in HandbookForge, document
types in DocForge, video pipelines in MediaForge.

## Using the SDLC baseline

A repository calls the reusable workflow pinned by a released commit:

```yaml
jobs:
  hygiene:
    permissions:
      contents: read
    uses: cesarcastrocuba/coreforge/.github/workflows/reusable-hygiene.yml@<commit> # vX.Y.Z
    with:
      enforce: true
```

Copy [`sdlc/templates/hygiene.yml`](sdlc/templates/hygiene.yml) and follow
[Adopting the baseline in a repository](sdlc/README.md#adopting-the-baseline-in-a-repository).
The Owner applies the repository settings with [`sdlc/repo-settings.sh`](sdlc/repo-settings.sh).

## Using the shared package

```text
coreforge @ git+https://github.com/cesarcastrocuba/coreforge@<commit> # vX.Y.Z
```

```python
from coreforge.result import Result, render_text, exit_code
from coreforge.doctor import Requirement, run_doctor

result = run_doctor("handbookforge", [Requirement("quarto", "renders the editions", minimum="1.8")])
print(render_text(result), end="")
raise SystemExit(exit_code(result))
```

Workflows can use the commands without a forge installed: `coreforge release-check`,
`coreforge build-info`, `coreforge verify-checksums`, `coreforge check-pins` and
`coreforge ci-report`, `coreforge conventions`, `coreforge licenses`, `coreforge pr-comment`,
`coreforge site-check` and `coreforge source-date-epoch`, the registry and stack commands
`coreforge repos`, `coreforge stack-check`, `coreforge stack-docs` and `coreforge stack-audit`,
the testing commands `coreforge testing`, `coreforge arch-check` and `coreforge coverage`,
`coreforge doc-currency`, `coreforge evidence capture|compare|pdf` (with the `evidence` extra), and
`coreforge-docsite` (with the `site` extra) for the documentation sites (most with `--json`). See [`docs/contract.md`](docs/contract.md).
The convention checks also run as [pre-commit](https://pre-commit.com) hooks
([`.pre-commit-hooks.yaml`](.pre-commit-hooks.yaml)).

## Working here

Read [`AGENTS.md`](AGENTS.md) and [`CONTRIBUTING.md`](CONTRIBUTING.md). Run `make check` before
every pull request. Releases are tagged `vX.Y.Z` through the `release` workflow.

## License

Code and workflows are MIT ([`LICENSE`](LICENSE)). Documentation is CC BY-SA 4.0, like the rest of
the project.
