# CoreForge

The common base of the project's forges: **HandbookForge** (handbooks), **DocForge** (documents)
and **MediaForge** (videos, when it starts). CoreForge holds what every repository of the project
shares, so each forge keeps only its own product logic. Documentation site:
<https://cesarcastrocuba.github.io/coreforge/>.

| Part | State | Where |
| --- | --- | --- |
| SDLC baseline: reusable workflows, caller and policy templates, repository settings | Shipped | [`sdlc/README.md`](sdlc/README.md) |
| The forge contract and the `coreforge` Python package: result model and exit codes, `doctor` probes, `build-info.json` and `SHA256SUMS`, short CI reports, release and pin checks, static-site helpers and the docs-site generator | 0.7.0 | [`docs/contract.md`](docs/contract.md) |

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
`coreforge site-check` and `coreforge source-date-epoch`, and `coreforge-docsite` (with the `site`
extra) for the documentation sites (most with `--json`). See [`docs/contract.md`](docs/contract.md).
The convention checks also run as [pre-commit](https://pre-commit.com) hooks
([`.pre-commit-hooks.yaml`](.pre-commit-hooks.yaml)).

## Working here

Read [`AGENTS.md`](AGENTS.md) and [`CONTRIBUTING.md`](CONTRIBUTING.md). Run `make check` before
every pull request. Releases are tagged `vX.Y.Z` through the `release` workflow.

## License

Code and workflows are MIT ([`LICENSE`](LICENSE)). Documentation is CC BY-SA 4.0, like the rest of
the project.
