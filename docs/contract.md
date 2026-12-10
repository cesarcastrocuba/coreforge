# The forge contract

What every forge (HandbookForge, DocForge, MediaForge and any later one) does the same way, and
the `coreforge` module that does it. Decision: `CF-DEC-002`.

The rule is simple: **anything that is not about the product goes here.** A forge keeps its
product logic (book profiles and cross-references, document types and packs, video pipelines)
and its own CLI framework (argparse in HandbookForge, Typer in DocForge); it imports the shared
model and helpers from `coreforge` instead of writing its own.

## Installing

`coreforge` is a stdlib-only Python package (3.11 or later), installed from Git at a released
commit, like the forges themselves:

```text
coreforge @ git+https://github.com/cesarcastrocuba/coreforge@<40-hex commit> # v0.2.0
```

A forge declares it in its `pyproject.toml` dependencies; Dependabot or the forge's own
`upgrade` command moves the pin.

## Results, output and exit codes (`coreforge.result`)

Every command builds one `Result` (`command`, `product`, `problems`, `data`, `artifacts`). A
`Problem` has a stable `code`, a `severity` (`error`, `warning`, `info`), a `message` and,
when it applies, `file`, `line` and `ids`. A result is ok when it has no `error`.

| Output | How | Shape |
| --- | --- | --- |
| Text (default) | `render_text(result)` | One line per problem, sorted: `file:line: severity[code]: message`, then `product command: OK/FAILED (n error(s), n warning(s))`. `info` lines only with `--verbose` |
| JSON (`--json`) | `result.to_json()` | One `coreforge.result/v1` document, keys sorted, nothing else on stdout |
| CI | `github_annotations(result)`, `coreforge.ci.report` | One `::error`/`::warning`/`::notice` per problem and a short table in the job summary |

Exit codes: `0` no error, `1` a check found an error, `2` the command could not run (bad
arguments, unreadable input). A forge may keep richer tables for people, but `--json`, the
problem lines and the exit codes are the same everywhere.

Adapters for code that exists today: HandbookForge's `Issue(location, message)` is a
`Problem(code=<check label>, message, file=location)`; DocForge's pydantic `Problem` and
`Result` have the same fields and map one to one.

## The common commands

Each forge's CLI offers these, with `--json`:

| Command | What it answers | Shared part |
| --- | --- | --- |
| `doctor` | Can this machine build? Which tool versions are installed? | `coreforge.doctor`: the forge passes its `Requirement` list (binaries, Python modules, fonts, minimum versions); missing required = error, missing optional = warning; versions in `data.tools` |
| `status` | Which version is pinned here, which is installed, is a newer release out, are the builds current? | `coreforge.pins.find_pins`, `latest_tag`; the forge adds its product rows (books, documents, videos) under `data` |
| `release` | Is this commit ready to tag `vX.Y.Z`, and what are its notes? | `coreforge.release.release_check` (semantic version, version files agree, changelog section, tag not taken) |
| `upgrade` | Move a repository to a newer forge release | `find_pins`, `resolve_tag`/`latest_tag`; the forge rewrites the pin line to the new commit with its `# vX.Y.Z` comment and runs its checks, in a pull request |

Release workflows call `coreforge release-check` and `coreforge build-info` directly, so a
repository needs no forge installed to release.

## Build metadata (`coreforge.buildinfo`)

Every build that publishes artifacts writes, next to them:

- `build-info.json` (`coreforge.build-info/v1`): `product`, `version`, `commit`,
  `source_date_epoch`, `tools` (`{name: version}`, from `doctor`), `lock` (`{file, sha256}` of the
  pin or lock file used) and `artifacts` (`[{path, sha256, bytes}]`, sorted), plus an optional
  product `extra` object;
- `SHA256SUMS` in the `sha256sum` format, so `sha256sum -c SHA256SUMS` checks a download.

No wall-clock time is written; paths are relative with `/`; keys are sorted. Two builds of the
same commit with the same tools give the same file. `verify_checksums` (and
`coreforge verify-checksums DIR`) checks a directory against its `SHA256SUMS`.

## Pins (`coreforge.pins`)

A pin names a full 40-character commit and its release tag in a comment, in any file:
`git+https://github.com/<owner>/<repo>@<sha> # vX.Y.Z` or
`uses: <owner>/<repo>/...@<sha> # vX.Y.Z`. `check_pins` (and `coreforge check-pins FILES`)
reports a pin that is not a full commit as an error and one without a tag comment as a warning.

## Versioning

The result and build-info schemas carry their own version (`/v1`); a breaking change to either
is a new schema version, and readers keep accepting the old one for one minor release. Before
1.0.0, a minor release of `coreforge` may change Python signatures; the changelog says how to
adapt.

## Adoption

1. HandbookForge builds its `doctor`, `status`, `release` and `upgrade` on these modules and
   moves `Issue`/`CheckResult` to `Problem`/`Result` behind a thin adapter.
2. DocForge maps its `Problem`/`Result` and its `doctor`, `status` and lock helpers onto these
   modules, keeping its tables and pydantic models where its MCP API needs them.
3. MediaForge starts on them.
4. The release workflows of every repository move to a reusable `reusable-release.yml` in
   CoreForge that runs `release-check`, `build-info` and the tag.
