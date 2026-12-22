# Release a forge

CoreForge and the forges release the same way: a pull request sets the version, then the release
workflow tags the merged commit and publishes it with its checksums.

## 1. The release pull request

On a branch such as `build/release-0.25.0`, set the version everywhere the repository keeps it
(for CoreForge, `pyproject.toml` and `src/coreforge/__init__.py`) and move the `Unreleased`
entries of `CHANGELOG.md` under the new version and date. The title is
`build: release 0.25.0`.

## 2. Dry run, then release

After the pull request merges, run the `release` workflow from the Actions tab or the API. It
takes the version, the commit of `main` to tag and `dry_run`, which is `true` by default:

```bash
gh workflow run release.yml -f version=0.25.0 -f sha=<merge commit> -f dry_run=true
gh workflow run release.yml -f version=0.25.0 -f sha=<merge commit> -f dry_run=false
```

The dry run checks the version files and the changelog and creates nothing. The real run creates
the tag `v0.25.0` and its GitHub release, with `SHA256SUMS`, a CycloneDX SBOM and signed build
provenance (`reusable-release.yml`). A released tag is never moved or deleted.

## 3. Repin the callers

Callers pin the commit of the tag. For CoreForge, update the registry's stack when the new
release should become the platform's version: stack-sync then opens a pull request in every
repository that pins an older one ([Update a tool version](update-a-tool.qmd)). By hand:

```bash
coreforge repin --registry <registry> --repo <name>
coreforge stack-docs --registry <registry> --repo <name> --write
coreforge stack-check --registry <registry> --repo <name>
```

Only the Owner approves a release.
