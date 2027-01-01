# The forge contract

What every forge (HandbookForge, DocForge, MediaForge and any later one) does the same way, and
the `coreforge` module that does it. Decision: `CF-DEC-002`.

The rule is simple: **anything that is not about the product goes here.** A forge keeps its
product logic (book profiles and cross-references, document types and packs, video pipelines)
and its own CLI framework (argparse in HandbookForge, Typer in DocForge); it imports the shared
model and helpers from `coreforge` instead of writing its own.

## Installing

`coreforge` is a stdlib-only Python package (3.14 or later), installed from Git at a released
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
repository needs no forge installed to release; `reusable-release.yml` does both and creates the
tag and the GitHub release.

## Build metadata (`coreforge.buildinfo`)

Every build that publishes artifacts writes, next to them:

- `build-info.json` (`coreforge.build-info/v1`): `product`, `version`, `commit`,
  `source_date_epoch`, `tools` (`{name: version}`, from `doctor`), `lock` (`{file, sha256}` of the
  pin or lock file used) and `artifacts` (`[{path, sha256, bytes}]`, sorted), plus an optional
  product `extra` object;
- `SHA256SUMS` in the `sha256sum` format, so `sha256sum -c SHA256SUMS` checks a download.

No wall-clock time is written; paths are relative with `/`; keys are sorted. Two builds of the
same commit with the same tools give the same file. `verify_checksums` (and
`coreforge verify-checksums DIR`) checks a directory against its `SHA256SUMS`: a listed path that
is absolute or leaves the directory is `checksums-unsafe-path` (error), a digest that is not 64
hexadecimal characters makes the file invalid (`checksums-invalid`).

## Pins (`coreforge.pins`)

A pin names a full 40-character commit and its release tag in a comment, in any file:
`git+https://github.com/<owner>/<repo>@<sha> # vX.Y.Z` or
`uses: <owner>/<repo>/...@<sha> # vX.Y.Z`. `check_pins` (and `coreforge check-pins FILES`)
reports a pin that is not a full commit as an error and one without a tag comment as a warning.

## Conventions (`coreforge.conventions`)

One rule source for branch names (`<type>/<topic>`, at most 60 characters, `dependabot/`
exempt), pull request titles and commit subjects (Conventional Commits, at most 100
characters, lower-case scope) and release tags (`vX.Y.Z`). A repository adds types or changes
limits in `[tool.coreforge.conventions]` of its `pyproject.toml` (`extra-types`, `types`,
`branch-max`, `header-max`, `tag-prefix`, `allow-prerelease-tags`, `exempt-branches`). A branch
that starts with a tool's default prefix (`claude/`, `codex/`, `copilot/`...) gets a hint to
name the kind of change instead.

Locally, the `coreforge-commit-msg` and `coreforge-branch` hooks of
[`.pre-commit-hooks.yaml`](../.pre-commit-hooks.yaml) run the same checks; in CI,
`coreforge conventions --branch ... --title ...`. The `conventions` job of
`reusable-hygiene.yml` uses the same default types and patterns.

## Reproducible time (`coreforge.reproducible`)

`source_date_epoch()` returns `SOURCE_DATE_EPOCH` when set, else the commit's committer time;
`reproducible_env(epoch)` sets `SOURCE_DATE_EPOCH` and `TZ=UTC` for a build step and restores
them; `coreforge source-date-epoch` prints it for shell steps. The same value goes to
`build-info.json`. `zip_tree(source, output, epoch)` archives a directory reproducibly: regular
files in sorted order, every entry stamped with the epoch (no earlier than 1980, the ZIP minimum),
mode 0644, deflated; it refuses symlinks, an empty tree and an output inside the source. The same
tree and epoch always give the same bytes.

## Pull request reports (`coreforge.prcomment`)

`upsert_comment(repo, pr, key, body)` keeps one comment per report, found by the marker
`<!-- coreforge:<key> -->`, and edits it on every run instead of adding a new one
(`coreforge pr-comment --repo o/r --pr N --key ci --body-file summary.md`, with
`GITHUB_TOKEN`).

## Licenses (`coreforge.licenses`)

`check_licenses()` (and `coreforge licenses`) reads each installed distribution's
`License-Expression`, `License ::` classifiers or short `License` field. A strong copyleft
license with no alternative (GPL, AGPL) is an error; LGPL, MPL and expressions with a permissive
alternative pass; an unreadable license is a warning (`--strict`: error). Reviewed exceptions
are passed as `--allow NAME=REASON` and reported as `info`.

## Static sites (`coreforge.site`, `coreforge.sitecheck`, `coreforge.contrast`)

Decision: `CF-DEC-005`. Every site of the project (the hub portal, the book reading sites, the
DocForge site, the case sites and later MediaForge pages) writes the same files the same way. The
look of a site (tokens, styles, scripts, fonts, layouts and look templates) is not here: it lives
in DesignForge, which supports several selectable themes.

| Helper | What it does |
| --- | --- |
| `llms_txt(title, summary, sections, details=, empty=)` | An [llms.txt](https://llmstxt.org/) index: H1 title, one-line summary, H2 sections of `Link(text, url, note)`; an `Optional` section holds links a reader may skip |
| `robots_txt(site_url)` | Allow every crawler and name `sitemap.xml` |
| `stamp_sitemap(site, site_url=, lastmod=, exclude=)` | Canonical folder URLs (`docs/` instead of `docs/index.html`), every published page listed (except `exclude`: exact pages or folders ending in `/`), one `lastmod` per URL from the forge's callback (a commit date, never the build clock); idempotent |
| `add_head_metadata(markup, canonical=, og_type=, json_ld=)` | Adds the canonical link, `og:url`, `og:type` and JSON-LD a page lacks, never replacing what is there; `website_ld`, `breadcrumb_ld` and `json_ld_script` build the payloads |
| `set_head_tags(markup, tags, remove=, json_ld=)` | Replaces a page's description, Open Graph and Twitter `<meta>` tags (`HeadTag(attr, key, content)`) and, when given, its JSON-LD (`serialize_json_ld`), keeping `</head>` onward byte-identical; for forges that own those tags (book SEO, `CF-DEC-010`) |
| `hidden_site_paths(names)` | Paths a static host does not publish (a component starting with `.`) |
| `check_site(url, pages)` / `coreforge site-check URL --page P` | After a deployment, every page and every stylesheet, script and image it loads from its own origin answers 200; retries while the host catches up. Problems `site-page-missing`, `site-asset-missing`, `site-mixed-content` (an HTTPS page that loads a stylesheet, script or image over HTTP, `insecure_assets(url, html)`) |
| `contrast_ratio(fg, bg)`, `check_contrast(pairs)` | WCAG 2.2 contrast; `contrast-low` for a pair below its minimum (4.5 text, 3.0 large text and graphics) |

Redirect pages (`http-equiv="refresh"`, Quarto aliases) get no metadata and no sitemap entry.

## Documentation currency (`coreforge.currency`)

Decision: `CF-DEC-010`. A version written in prose ("the template pins toolkit `0.33.0`") must match
the file that owns it. A forge declares `Fact(name, values, source)` (read with
`read_source(root, {"file", "toml"|"json"|"regex"})`, or built by the forge for other formats) and
`Statement(fact, pattern, files, group=, mode=, stop_at_history=, message=)`; `check_currency(root,
CurrencyConfig(...))` returns `doc-currency-version` for a `match` statement whose value is not a
fact value, or a `forbid` statement whose value is one (a release only a catalog may state), and
`doc-currency-stale` for wording that describes shipped work as pending. History files and, per
statement, everything after a `## History`/`## Changelog` heading are not checked. `coreforge
doc-currency --config doc-currency.toml [--root .] [--json]` reads the same from TOML.

## Visual evidence (`coreforge.evidence`, extra `evidence`)

Decision: `CF-DEC-010`. A visual change carries the same evidence in every repository:
`serve(site)` (local HTTP), `capture(base_url, pages, out, viewports=, schemes=)` (screenshots
named `<page>.<viewport>.<scheme>.png`, desktop 1440x900 and phone 390x844, light and dark),
`compare(before, after, out)` (side-by-side PNGs and the changed-pixel ratio in `compare.json`),
`contact_sheet(frames, path)` and `pdf_to_png(pdf, out, dpi=)` (Poppler `pdftoppm`). The browser
steps need Playwright (`coreforge[evidence]` and `playwright install chromium`); the pixel work runs
in that browser. `coreforge evidence capture|compare|pdf` runs them from a workflow; `compare`
warns (`evidence-changed`) above `--threshold`, and a missing tool is `evidence-unavailable`.

### The common template of the forge sites (`coreforge.quartosite`, `coreforge.projectsite`)

Decision: `CF-DEC-017`. The forge sites move to one three-column Quarto template; DocForge's site
was the pilot. CoreForge writes the structure, DesignForge the look (`designforge.quartosite`,
DesignForge `DF-DEC-014`), and the site keeps its content.

- `quartosite.Section` holds a menu's pages in groups (`Group`, `Link`). `menu(section)` gives the
  top bar's menu (a heading per named group, a rule between groups) and `sidebar(section)` the
  sidebar's section with the same pages in the same order (a named group as a sub-section; a
  `Link` with `children` as a sidebar sub-section). `project_section()` is the Project section of
  every site: Status (Status, Roadmap), Changes (Releases, Changelog, Decisions), Contribute
  (Contributing, Onboarding, Architecture, Codebase guide) and Policies (Security, Licences).
- `quarto_config(site, sections, html=..., after=...)` returns the whole `_quarto.yml` as a
  dictionary: the sections' menus then `after` (the Forges menu, Source) in the bar, the same
  sections in the sidebar, the footer, search, social cards, and `format.html` from DesignForge
  with the template's page options. `to_yaml` writes it as JSON, which YAML reads.
- `projectsite.Project(repo, title, root, package)` names the product. `fetch_project(project,
  out)` gathers the network facts (releases, pull requests, runs on `main`, the platform's
  `roadmap.json`, the registry, the decisions of the other registers that name the product) into
  `project.json`; a source that fails is named under `missing`. `project_pages(project, out)`
  writes Status, Roadmap, Releases, Changelog, Decisions, Security, Licences and Reference >
  Dependencies and versions from the checkout and those facts; a page whose facts were not
  gathered says so. Only `STATUS.md`'s "What's next" and the decisions are written by hand.
  Since `0.26.0` (`CF-DEC-019`) the pages take the platform's look: a *Description* heading first,
  the register as rows that open with status chips (`decision_rows`), the roadmap's open work as
  cards and what is done as a table (`roadmap_board`), one *What changed* line per release
  (`release_summary`) and the workflows as health lights. The HTML uses DesignForge's Project parts
  (`DF-DEC-017`, DesignForge `0.21.0` or later). Since `0.27.0` the Forge Platform site draws its
  own Decisions and Roadmap with the same functions: `decision_rows(register, groups=..., label=...)`
  groups rows by topic, and `roadmap_board(..., headings=False)` gives raw blocks with a progress bar
  on each card whose row counts its conditions (`met`, `total`; DesignForge `0.22.0` or later).

Both modules need only the standard library.

`coreforge.sitebuild` (`CF-DEC-018`) holds what every site builder on the template does the same
way, moved from DiagramForge's builder (DiagramForge `DG-DEC-008`):

- `split_sections`, `slug`, `page_description`, `first_sentence`, `demote`, `header` and
  `html_block` read a Markdown page and write a Quarto front matter. `faq_cards` folds a FAQ's
  questions into cards under their groups, as on the platform's FAQ (`CF-DEC-019`).
- `Docs(root, repository, root_pages=, generated=, generated_pages=, internal=, special=)` says
  which repository files are pages of the site: `published(path)` gives a file's site path,
  `rewrite(text, source, here, target=)` turns the links of a page into site addresses (any other
  file becomes its GitHub address; code is left alone), and `pages()` lists the pages.
- `commands_page(parser, program, intro, instead=)` writes Reference > Commands from a program's
  own argument parser.
- `redirect_pages(site_url, table)` writes a page at each old address that sends the reader on and
  keeps the section after `#`; `check_links(out)` lists every relative link that names no page or
  file of the site.
- `chrome_script(module)` is Quarto's post-render step, `not_found_page(title)` the 404 page and
  `write_files(out, files)` writes the build.

### Documentation sites (`coreforge.docsite`)

Each forge publishes its own documentation site from the Markdown already in the repository. A
`site.toml` lists the pages (the first becomes `index.html`); `coreforge-docsite site.toml
--theme-dir THEME --out _site` renders them into one page template with a navigation bar, turns
links between listed files into page links and any other relative link into a GitHub link, turns
GitHub alerts (`> [!NOTE]`) into callouts, and writes `llms.txt`, `robots.txt`, the sitemap
(dates from each source's last commit) and the head metadata with `coreforge.site`.

The look is not here: a *site theme* is a folder with `site.css` and the files it loads (fonts,
`favicon.svg`), plus an optional `theme.json` whose `credit` goes in the footer and whose `icons`
(name to inline SVG) draw the navbar icons. DesignForge exports one per theme; without one, a plain
stylesheet is used. The template's classes (`site-header`, `site-wrap`, `site-bar`, `site-brand`,
`site-nav`, `site-menu`, `site-chevron`, `site-source`, `site-main`, `site-footer`,
`site-footer-lead`, `site-footer-links`, `site-skip`, `callout`, `callout-<kind>`, `callout-title`)
are the contract between the two. Every forge site has the same header and footer as the Quarto
sites (DesignForge `DF-DEC-003`):

- In `site.toml`, a page can name a navbar `icon` from the theme. Pages that share a `menu` go in
  one dropdown. `[[links]]` entries (title, url, optional icon) add links to other sites after the
  pages; every forge site lists the Forge Platform home there (Forge Platform `PLAT-DEC-006`). The
  repository link comes last, with the `github` icon.
- The footer has a bold `lead` line naming the site, then the `footer` licence line, the source
  link, `llms.txt` and the theme credit.
- Every page carries a title, a description, a canonical link, Open Graph tags (`og:title`,
  `og:description`, `og:url`, `og:type`, `og:site_name`), a Twitter Card and JSON-LD (`WebSite`
  on the home page, `BreadcrumbList` elsewhere). `image` names a PNG (1200x630, drawn with
  `python -m designforge.social`) that is copied into the site and becomes `og:image` (with its
  size and `image_alt`, default the title) and `twitter:image`; the card is then
  `summary_large_image`, otherwise `summary`.
- A page generated before the build has an untracked source and so no sitemap date: its
  `lastmod_from` lists the tracked files it comes from (paths or git pathspecs), and the date is the
  last commit that changed any of them.

The generator needs Python-Markdown, so it ships as the optional `site` extra (`coreforge[site]`);
the rest of the package stays stdlib-only. The forge sites themselves moved to the common Quarto
template (`coreforge.quartosite`, `coreforge.sitebuild`); `coreforge-docsite` stays for callers that
still use it. CoreForge's own site is built by `docsite/` at the repository root (`CF-DEC-018`).

## Repository registry (`coreforge.repos`)

`load_registry(path)` reads `sdlc/repos.json` (`coreforge.repos/v1`, `CF-DEC-006`) into a
`Registry` of `Repo` entries (`name`, `kind`, `title`, `status`, `site`, `checks`, `tiers`,
`codeql`, `catalog`, and for a case site `pack`, `read_branch`, `companion_of`).
`packaged_registry()` reads the copy shipped in the package; `repository(name)`, `companions(book)`
and `by_catalog(slug)` answer the questions the forges' sites ask. `required_checks(name)` gives what the `main` ruleset requires (none while
`pending`), `sites()` the active repositories with a site, `check_registry(data)` the problems
(`repos-*` codes) and `check_catalog(registry, books)` the drift between the registry and the hub
catalog (`catalog-*` codes). A portal or a site footer that links every product reads
`coreforge repos --sites` or `Registry.sites()` instead of keeping its own list. The guide is in
[`sdlc/README.md`](../sdlc/README.md#the-repository-registry).

## Technical stack (`coreforge.stack`)

`check_stack(root, registry, repo=, exact=False, docs=None)` compares a checkout with the
registry's `stack` (`CF-DEC-007`, `CF-DEC-008`; the repository's own `stack` overrides it, see
`expected_stack`). Problems: `stack-requires-python`, `stack-python`, `stack-runner`,
`stack-quarto`, `stack-quarto-unpinned`, `stack-uv`, `stack-uv-unpinned`, and for actions and forges
`stack-{action,forge}-unversioned`, `-old`, `-sha`, `-mixed` and, with `exact`, `-drift`; for
tools `stack-tool-old`, `-mixed` and, with `exact`, `-drift`;
`stack-undeclared` and `stack-unused` compare what the checkout uses with the entry's `uses`;
`stack-docs-missing` and `stack-docs-stale` check the generated block of `CONTRIBUTING.md`
(checked by default when the entry has `uses`). `data.found` holds `requires_python`, `python`,
`quarto`, `uv`, `runners`, `actions`, `forges` and `tools` (name to versions), `data.uses` what the
checkout uses and `data.expected` the stack it was checked against. An action or forge entry is
`{"version": "vX.Y.Z", "sha": "<40 hex>"}`; a bare version string is still read as a lowest version.
A `stack.tools` entry is a plain `"X.Y.Z"`; a tool is read where its version is a literal (a
`<TOOL>_VERSION:` workflow variable, `tool==X.Y.Z` or `tool@X.Y.Z` in a workflow, `pyproject.toml`
or `requirements*.txt`, a `uv.lock` package); ranges are left alone. `tool_version` reads the
numeric part (`lychee-v0.24.2` is `0.24.2`).

`render_stack_docs` and `write_stack_docs` produce the block; `audit_stack(registry, checkouts,
latest=)` checks many checkouts exactly (`data.repos`, problems prefixed with the repository) and
reports `stack-registry-behind` when `latest` names a newer forge tag; `audit_markdown` renders its
table. CLI: `coreforge stack-check --repo NAME [--registry sdlc/repos.json] [--root .] [--exact]
[--json] [--github]`, `coreforge stack-docs --repo NAME [--write]` and `coreforge stack-audit
[--repo NAME ...] [--summary FILE] [--no-tags] [--json]`.

`repin_stack(root, registry, repo=)` moves every action and forge pin that differs from the
registry forward to it (commit and `# vX.Y.Z`, also on a comment line right above a pin) and
returns the changes; a pin newer than the registry stays, and a `docforge.lock` gets its `ref`,
`version` and tag comment. A job that calls DocForge's `reusable-cases-release.yml` also gets
`attestations: write` after its `id-token: write` when it lacks it (DocForge 0.17.0 seals every
case-site download). `coreforge.stacksync` (`CF-DEC-016`):
`latest_forges`, `bump_registry`, `write_registry` (both registry files and CoreForge's own pins),
`sync_checkout` (pins, blocks, `uv lock --upgrade-package`; stale blocks alone are a change named
`generated blocks`), `describe_failure` (an error with git's stderr, the token masked),
`open_pull_request` and `enable_auto_merge`. CLI: `coreforge repin --repo NAME [--root .]` and
`coreforge stack-sync [--repo NAME ...] [--bump-registry] [--push] [--automerge] [--summary FILE]
[--json]` (token from `STACK_SYNC_TOKEN` or `GITHUB_TOKEN`).

## Testing: architecture and coverage

`coreforge.arch.check_architecture(root, registry, repo, paths=None)` reads the imports of the
checkout (`src` and `scripts` by default) and returns a result with the codes
`arch-undeclared-import`, `arch-upward-import`, `arch-stdlib-only`, `arch-rule-missing`,
`arch-syntax` and `arch-registry`; `data` holds `repo`, `layer`, `files`, `imports` (the forges
imported), `allowed` and `rules` (from `[tool.coreforge.arch]`). `Registry.layer_rank`,
`Registry.forges`, `Registry.tests` and `Repo.code_uses` read the registry's layers and testing
table. `coreforge.coverage.check_coverage(report, product=, floor=)` reads a coverage.py JSON
report: `coverage-below-floor` (error), `coverage-no-floor` and `coverage-floor-low` (info);
`data` holds `percent`, `floor` and `suggested_floor`. CLI: `coreforge arch-check --repo NAME
[--root .] [--registry FILE] [--path P ...] [--json] [--github]`, `coreforge coverage REPORT
--repo NAME [--registry FILE] [--floor N] [--json]` and `coreforge testing [--repo NAME] [--json]`;
without `--registry` they read `sdlc/repos.json` if present, else the packaged registry.

`coreforge.scorecard.check_scorecard(reports, minimum=5)` reads OpenSSF Scorecard JSON results
(`scorecard --format=json`), one per repository: `scorecard-check-low` (warning) for a check below
`minimum`, `scorecard-report` (error) for a file it cannot read; `data` holds `minimum` and `repos`
(`repo`, `score`, `checks`). `summary_table(result)` is the job-summary table. CLI: `coreforge
scorecard FILE... [--minimum N] [--summary FILE] [--json]`; it never fails on a score.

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
4. HandbookForge (`portal_seo`, `book_seo`, `portal.llms_text`, `site_check`) and DocForge
   (`design/portal.llms_txt`, `robots_txt`, the token contrast check) replace their own copies
   with `coreforge.site`, `coreforge.sitecheck` and `coreforge.contrast`; the deploy workflows
   call `coreforge site-check`.
5. The release workflows of every repository move to a reusable `reusable-release.yml` in
   CoreForge that runs `release-check`, `build-info` and the tag.
