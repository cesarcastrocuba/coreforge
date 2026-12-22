# Install

CoreForge has two parts to install: the workflows, which a repository calls, and the `coreforge`
package, which a forge or a workflow installs.

## The workflows

A repository calls a reusable workflow at a released commit, with the version in a comment so
Dependabot can propose the next release:

```yaml
jobs:
  hygiene:
    permissions:
      contents: read
    uses: cesarcastrocuba/coreforge/.github/workflows/reusable-hygiene.yml@<commit> # vX.Y.Z
    with:
      enforce: true
```

The commit of each release is on [Releases](../project/releases.qmd). The
[Quickstart](quickstart.md) puts a new repository on the baseline step by step.

## The command, on its own

```bash
python -m pip install "coreforge @ git+https://github.com/cesarcastrocuba/coreforge@<commit>"
coreforge --version
coreforge repos --help
```

The `site` extra adds what the one-column docs-site generator needs (`coreforge[site]`); the
`evidence` extra adds Playwright for screenshots (`coreforge[evidence]`).
