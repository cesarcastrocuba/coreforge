# Add a repository

A new repository, site or book is one entry in the registry. Every check, the repository settings
and the platform's pages read it from there, so nothing else lists repositories by hand.

## 1. Add the entry

Add an object to `repos` in [`sdlc/repos.json`](../../sdlc/repos.json):

```json
{"name": "handbook-new-topic", "kind": "book", "title": "New Topic Handbook",
 "status": "pending", "site": "https://cesarcastrocuba.github.io/handbook-new-topic/",
 "checks": ["Fast checks"]}
```

Start with `"status": "pending"`: the repository gets the settings and the rulesets, but no
required checks, so its first pull request is not blocked. Every field is on
[Registry](../reference/registry.qmd) and explained in [Registry and stack](../get-started/registry-and-stack.qmd).

## 2. Copy it into the package and check

```bash
make registry      # sdlc/repos.json -> src/coreforge/registry.json
make check         # fails while the two differ
coreforge repos --registry sdlc/repos.json
```

## 3. Release CoreForge

The registry ships in the package, and a caller's checks read the registry of the release it
pins. Release CoreForge ([Release a forge](release.md)); the new repository pins that release.

## 4. Turn it on

When the repository's CI is green, switch its entry to `"status": "active"` in a pull request.
After it merges, the Owner runs `sdlc/repo-settings.sh <repository>`, which requires the checks
the registry names on `main`.
