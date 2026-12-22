# Quickstart

Put a new repository on the baseline in five steps: register it, call the hygiene tier, check it
locally, open the pull request and require the checks.

## 1. Register the repository

Add the repository to [`sdlc/repos.json`](../../sdlc/repos.json) with its kind, title, status,
site, tiers and the tools it uses, then copy the file into the package:

```bash
make registry
make check
```

The registry is what every check reads ([Add a repository](../guides/add-a-repository.md)).

## 2. Call the hygiene tier

Copy [`sdlc/templates/hygiene.yml`](../../sdlc/templates/hygiene.yml) to
`.github/workflows/hygiene.yml` and set the commit of the CoreForge release it pins. Copy the
Dependabot, `SECURITY.md` and `_typos.toml` templates beside it.

```yaml
uses: cesarcastrocuba/coreforge/.github/workflows/reusable-hygiene.yml@<commit> # vX.Y.Z
with:
  enforce: false   # report only, until the first run is clean
```

## 3. Check it locally

```bash
coreforge stack-check --registry sdlc/repos.json --repo <name>   # the pins match the registry
coreforge docs-blocks --registry sdlc/repos.json --repo <name> --write
coreforge docs-check --registry sdlc/repos.json --repo <name>    # generated blocks are current
```

## 4. Open the pull request

The branch is `<type>/<topic>` and the title a Conventional Commit, such as
`ci: adopt the CoreForge baseline`. Read the job summary of the first run: each tool reports
what it found.

## 5. Make it blocking

When the summary is clean, set `enforce: true` in its own pull request; the Owner then runs
`sdlc/repo-settings.sh <repository>` so the `main` ruleset requires the checks
([From report-only to blocking](../guides/blocking.qmd)). A code repository adds the code tier the
same way ([Adopt the baseline](../guides/adopt.qmd)).
