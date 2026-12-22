# Architecture

CoreForge has three parts that change at different speeds: the workflows callers run, the
registry they read, and the package forges import. All three ship in one release, so a caller
that pins a commit gets a consistent set.

## The parts

| Part | Where | Who reads it |
| --- | --- | --- |
| Reusable workflows | `.github/workflows/reusable-*.yml` | Every repository, through `uses:` pinned to a commit |
| Caller templates and settings | `sdlc/templates/`, `sdlc/rulesets/`, `sdlc/repo-settings.sh` | A repository joining the baseline; the Owner applying settings |
| Registry | `sdlc/repos.json`, copied into the package as `registry.json` | The checks, the repository settings, the platform site |
| Package | `src/coreforge/` | The workflows (`coreforge` command) and the forges (`import coreforge`) |
| This site | `docsite/` | The Pages workflow |

## How a check reaches a repository

1. A repository's `hygiene.yml` calls `reusable-hygiene.yml` at a CoreForge commit.
2. The workflow installs `coreforge` from that same commit and runs its commands
   (`stack-check`, `docs-check`, `conventions`).
3. The commands read the registry shipped in that commit, so a repository sees the registry of
   the release it pins, never CoreForge's `main`.
4. A new release reaches the repository through Dependabot or stack-sync, as a pull request that
   only moves the pin.

## Rules the code keeps

- **Standard library only.** The package imports nothing outside the standard library at module
  level (`stdlib_only` in the registry, checked by `coreforge arch-check`); an extra imports its
  dependency inside the function that needs it.
- **Layers.** CoreForge is the base layer: it imports no forge. DesignForge is used only by this
  site's build (`site_only`).
- **One result model.** Every command reports `Problem`s in a `Result` and exits 0, 1 or 2.
- **Data, not lists.** Repositories, layers, tiers and versions are data in the registry; no
  script or page lists them by hand.
