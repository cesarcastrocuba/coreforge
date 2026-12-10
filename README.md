# CoreForge

The common base of the project's forges: **HandbookForge** (handbooks), **DocForge** (documents)
and **MediaForge** (videos, when it starts). CoreForge holds what every repository of the project
shares, so each forge keeps only its own product logic.

| Part | State | Where |
| --- | --- | --- |
| SDLC baseline: reusable workflows, caller and policy templates, repository settings | Shipped | [`sdlc/README.md`](sdlc/README.md) |
| Shared utilities for the forges (CLI base, doctor, status and release patterns, short CI reports, lock and build metadata) | Planned; nothing extracted yet | [`STATUS.md`](STATUS.md), [`docs/decisions.md`](docs/decisions.md) |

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
      enforce: false
```

Copy [`sdlc/templates/hygiene.yml`](sdlc/templates/hygiene.yml) and follow
[Adopting the baseline in a repository](sdlc/README.md#adopting-the-baseline-in-a-repository).
The Owner applies the repository settings with [`sdlc/repo-settings.sh`](sdlc/repo-settings.sh).

## Working here

Read [`AGENTS.md`](AGENTS.md) and [`CONTRIBUTING.md`](CONTRIBUTING.md). Run `make check` before
every pull request. Releases are tagged `vX.Y.Z` through the `release` workflow.

## License

Code and workflows are MIT ([`LICENSE`](LICENSE)). Documentation is CC BY-SA 4.0, like the rest of
the project.
