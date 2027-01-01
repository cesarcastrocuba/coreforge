# Changelog

All notable changes to CoreForge are recorded here. The format follows Keep a Changelog; versions
use semantic versioning.

## [Unreleased]

### Fixed

- `coreforge repin` (and so stack-sync) adds `attestations: write` to a case site's release job
  that calls DocForge's `reusable-cases-release.yml`: from DocForge `0.17.0` that workflow seals
  every download, and a repin without the permission made the next case-site release fail.

## [0.27.0] - 2026-12-30

### Added

- The Forge Platform site draws its Decisions and Roadmap with CoreForge's functions instead of its
  own copy (`CF-DEC-019`): `projectsite.decision_rows(register, groups=..., label=...)` groups the
  rows by the platform's topics, and `projectsite.roadmap_board(..., headings=False,
  state_label=...)` returns raw blocks for a page with its own heading. A card whose row counts its
  conditions (`met` of `total`, in the platform's `roadmap.json`) shows a progress bar, on every
  forge's Roadmap page too (DesignForge `0.22.0`).

## [0.26.0] - 2026-12-30

### Changed

- The generated Project pages look like the platform's (`CF-DEC-019`): each opens with a
  *Description* heading over its lead; Decisions shows the product's register as rows that open
  (id, date, status, first sentence; the whole decision and why inside), newest first, with status
  chips that filter them; Roadmap shows the open work as cards and what is done as a table, newest
  first; Releases has a *What changed* column with the first item of the notes, never their raw
  headings; Status shows the workflows on `main` as health lights. The HTML uses DesignForge
  `0.21.0`'s Project parts (`DF-DEC-017`).

### Added

- `sitebuild.faq_cards`: a FAQ's questions as folding cards, grouped under their `##` headings, as on
  the platform's FAQ.
- `projectsite.release_summary`, `decision_rows`, `roadmap_board`, `inline` and `described`.
- Registry: the cloud and infrastructure series. `handbook-enterprise-cloud-strategy` is active
  (released as `v1.0.0`); its case repository and the books and case repositories of
  `cloud-network-architecture` and `infrastructure-engineering` are pending.
- Registry: `handbook-cloud-network-architecture` is active (released as `v1.0.0`).
- Registry: `handbook-infrastructure-engineering` is active (released as `v1.0.0`).
- Registry: the three data books (`handbook-data-governance`, `handbook-data-architecture`,
  `handbook-data-engineering`) and their case repositories (`docforge-data-governance`,
  `docforge-data-architecture`, `docforge-data-engineering`), released as `v1.0.0` on 2026-12-27.

## [0.25.3] - 2026-12-26

### Added

- Registry: the three AI books (`handbook-enterprise-ai-governance`, `handbook-ai-systems-architecture`,
  `handbook-ai-software-engineering`), released as `v1.0.0` on 2026-12-24, and their case
  repositories as `pending` until their sites are released.
- Registry: `docforge-enterprise-ai-governance` is active: its site was released as `v1.0.0` on
  2026-12-24.
- Registry: `docforge-ai-systems-architecture` and `docforge-ai-software-engineering` are active:
  their sites were released as `v1.0.0` on 2026-12-25.
- Registry: `assistforge`, the common AI engine of the forges, in the base layer and `pending`
  until its CI is green with a release that carries this entry.

### Fixed

- `stack-sync --bump-registry`: the registry pull request also writes the packaged copy
  (`src/coreforge/registry.json`) and moves CoreForge's own pins with `write_registry`. It wrote
  `sdlc/repos.json` alone, so CoreForge's own checks failed and the pull request never merged
  (open since 2026-12-20); the stack and documentation audits stayed red behind it.
- `stack-sync`: a repository whose pins match but whose generated blocks are stale gets a pull
  request with the refreshed blocks (the documentation audit reported eight such repositories).
- `stack-sync`: a failed repository is reported with git's error output, the token masked; it said
  only "returned non-zero exit status".
- Registry: the stack follows the latest forge releases (CoreForge `v0.25.2`, DesignForge `v0.20.0`,
  DiagramForge `v0.9.0`, DocForge `v0.13.0`, HandbookForge `v0.50.0`), and CoreForge's site uses
  DesignForge `v0.20.0`.

## [0.25.2] - 2026-12-22

### Fixed

- Registry: `forge-platform` uses Quarto, now that its site moves to the common template of the forge
  sites (Forge Platform `PLAT-DEC-013`); without it the platform's stack check fails `stack-undeclared`.
- Site: DesignForge `v0.16.2`, so the feature cards on the home take the full width and a code block without a language reads in the dark scheme.
- Registry: the stack names DesignForge `v0.16.2`.

## [0.25.1] - 2026-12-22

### Changed

- CoreForge's own site moves to the common template of the forge sites (`CF-DEC-018`, site
  alignment plan F4): Quarto, built by `docsite/` with `coreforge.quartosite`,
  `coreforge.projectsite`, `coreforge.sitebuild` and DesignForge's look, in 50 pages and seven
  sections (Get started, Baseline, Guides, Examples, Reference, Project, Forges). `sdlc/README.md`
  and `docs/contract.md` stay the sources: each of their sections becomes a page of the Baseline
  section; the callers, commands, workflow inputs and registry pages are generated, and the
  Project pages follow their sources every six hours. The old addresses (`sdlc.html`,
  `contract.html` and its anchors, `decisions.html`, `status.html`, `changelog.html`,
  `security.html`) redirect to their new page. `site.toml` is retired; `coreforge-docsite` stays
  for callers that still use it.
- New pages written for it: what CoreForge is, install, quickstart, FAQ, troubleshooting, adding a
  repository, releasing, examples, the Python API, a glossary, onboarding, architecture and a
  codebase guide.
- Registry: CoreForge, DesignForge and MediaForge use Quarto (their sites move to the template in
  phase F4; DesignForge and MediaForge declare it when they pin this release).

## [0.25.0] - 2026-12-22

### Added

- `coreforge.sitebuild` (`CF-DEC-018`): the parts every docs site on the common template builds
  the same way, moved from DiagramForge's site builder: page reading, the map of repository files
  to site pages and link rewriting (`Docs`), the Commands page from a program's argument parser,
  redirect pages for old addresses, the link check, the post-render script and the 404 page.
  CoreForge, DesignForge and MediaForge build their sites with it (site alignment plan, F4).

## [0.24.2] - 2026-12-22

### Added

- `reusable-code.yml` input `audit-ignore`: reviewed advisories `pip-audit` leaves out, one
  `ID=REASON` per line, each listed in the job summary. The default is empty, so callers see no
  change. It lets a caller pass while an advisory has no fixed release (Pillow 13.0.0,
  CVE-2026-137940, for DiagramForge).

## [0.24.1] - 2026-12-22

### Changed

- Registry: the stack moves to CoreForge `v0.24.0` and DesignForge `v0.16.1`, and DiagramForge's
  entry declares `quarto` in `uses`, since its site moves to the common Quarto template
  (DiagramForge `DG-DEC-008`). A caller's `stack-check` reads the registry of the CoreForge release
  it pins, so DiagramForge needs this release.

## [0.24.0] - 2026-12-21

### Added

- `coreforge.quartosite`, the structure of a site on the common template of the forge sites
  (`CF-DEC-017`): `Section`, `Group` and `Link` give a menu (`menu`) and its sidebar section
  (`sidebar`) with the same pages in the same order, `project_section` the Project section in four
  groups, and `quarto_config` and `to_yaml` the whole `_quarto.yml`.
- `coreforge.projectsite`: a site's Project pages (Status, Roadmap, Releases, Changelog,
  Decisions, Security, Licences) and Reference > Dependencies and versions, generated from the
  checkout and from the facts `fetch_project` gathers at build time (taken from DocForge's
  `DOC-DEC-001`, now for any product).

### Fixed

- `coreforge repin` (and so `stack-sync`) also moves a case repository's `docforge.lock` (`ref`,
  `version` and the tag comment, as `docforge lock pin --tag` writes them); it was left alone, so
  the case repositories would have stayed on an old DocForge.
- `coreforge repin` moves a book's `book.yaml` `toolkit:` with its HandbookForge pin: a release
  build refuses a toolkit that differs from the installed HandbookForge.

### Changed

- Registry stack: DesignForge `v0.14.0` (`84a4e68`, posters and the viewer's section preview) and
  HandbookForge `v0.42.0` (`0281219`); this site's theme pin follows.
- Registry stack: CoreForge `v0.23.0`, DesignForge `v0.13.2`, DiagramForge `v0.7.0`, DocForge
  `v0.12.0` and HandbookForge `v0.41.0`, the releases of 2026-12-17/18; this site's theme moves to
  DesignForge `v0.13.2`.
- `repo-settings.sh` allows auto-merge in every repository (`allow_auto_merge`), so the
  alignment pull requests of `stack-sync` merge themselves once green (`CF-DEC-016`, Owner choice
  2026-12-18 "Sí, fusión automática en verde").

## [0.23.0] - 2026-12-18

### Added

- Automatic alignment with the registry (`CF-DEC-016`): `coreforge repin` moves a checkout's
  action and forge pins forward to the registry's stack (commit and version comment) and refreshes
  its stack block; `coreforge stack-sync` bumps the registry to the newest forge tags and opens or
  refreshes one alignment pull request per drifting repository (`build/stack-sync`), with
  `--automerge` to let a green one merge itself. `stack-sync.yml` runs it every six hours and on
  each registry change; it needs the secret `STACK_SYNC_TOKEN` and reports only without it.

## [0.22.0] - 2026-12-18

### Added

- Docs-site family (DesignForge `DF-DEC-009`): when the site theme's `theme.json` has `family`, every page gets its menu (Forges) before Source, and the footer gets the family line (`site-footer-family`); a `[[links]]` entry to one of those sites is left to the menu. `coreforge.docsite.read_family`.
- A page with `nav = false` stays out of the navbar; the brand already links the home page. This site's Overview uses it.

### Fixed

- `coreforge.site.is_redirect` counts only a `<meta http-equiv="refresh">` element in the `<head>`. A page that quotes the attribute in its text (this repository's `docs/contract.md`) was taken for a redirect and lost its sitemap entry and its head metadata.
- The docs-site generator keeps a page's hero band and breadcrumbs when HTML comments come before its `# title` (DesignForge's generated "do not edit" pages had neither).

### Changed

- The registry's stack names DesignForge `v0.12.1` (`8874e70`, the Forges menu, the footer family line and series rows, `DF-DEC-009`); CoreForge's own site builds with it.
- Registry: MediaForge `v0.2.0` in `stack.forges`, so the platform shows it as released.
- The site's footer names the documentation licence (CC BY-SA 4.0) beside the code licence, and the README's first paragraph no longer shows bare addresses on the site's home band.

## [0.21.0] - 2026-12-17

### Added

- `coreforge site-check --dir SITE --base /repo/`: checks a built site folder before it is deployed, served on the runner under the path the host will use; assets of other sites on the same host are counted as `outside` (`CF-DEC-015`).
- `reusable-pages.yml` runs that check on the built folder before the upload, on pull requests and deployments (inputs `local-check`, default `true`, and `base-path`, default `/<repository>/`). A caller whose built site misses a page or an asset it loads now fails at "Build the site".
- Registry field `site_check`: an active repository with a site names the pull-request check that builds the site as its deployment does; it must be one of its required checks (`repos-site-check`). New required checks once the Owner re-runs `repo-settings.sh`: `pages / Build the site` for the forges, MediaForge and Forge Platform, `Site build` for the case sites. The hub (`portal-preview`) and the books (`content / Preview build`, the sample's `Fast checks`) already required theirs; the books' preview build moves to release mode in their own pull requests.
- `sdlc/README.md`: "Sites: the pull request builds what the deployment builds"; the caller template `sdlc/templates/pages.yml` explains why `pull_request` has no `paths` filter.

### Changed

- The registry's stack lists the viewer releases (`DF-DEC-008`: the viewer only for a book's inner parts): DesignForge `v0.11.0` (`7c1cb66`, mode `pages` removed), HandbookForge `v0.39.0` (`a1177a5`, no `browse/`) and DocForge `v0.11.0` (`47a2161`, no page viewer). CoreForge's own site builds with DesignForge `v0.11.0`.
- The registry's stack lists the study-products releases: DesignForge `v0.10.0` (`53e30e4`, the document viewer, `DF-DEC-007`), DiagramForge `v0.6.0` (`590c7ec`, `mindmap` and the `infographic` pack), HandbookForge `v0.38.0` (`5351be2`, study data and pages, `browse/`, EPUB) and DocForge `v0.10.0` (`d38bd3f`, the `learning` pack and the `viewer` format). CoreForge's own site builds with DesignForge `v0.10.0`.

## [0.20.1] - 2026-12-17

### Changed

- The registry lists `diagramforge` in MediaForge's `uses`: its chapter videos draw and reveal the books' figures with DiagramForge (MediaForge `MF-DEC-014`, proposed).
- The registry lists the three security case sites (`kind: cases`, pack `security`): `docforge-security-architecture` and `docforge-secure-software-delivery` active, `docforge-detection-response` active since its v1.0.1 release; none has a read branch yet. The stack names DocForge `v0.9.2` (`4462cf3`). Which case sites are published, and at which release, is the hub catalog's (`case_sites`, hub `HUB-DEC-068`); the registry keeps each repository's technical role.
- DesignForge `v0.9.3` (`896a8ec`, `DF-DEC-006`; 0.9.3 keeps site cards visible): the site moves like the Quarto sites (theme change revealed in a circle from the toggle, page transition, scroll reveals, link underline, button lift, CSS reading progress) and a `site-diagram` figure turns to light lines in dark mode.
- The documentation site uses DesignForge `v0.9.1` (`fcd258c`): the shared hero, cards, search, dark toggle, phone menu and Copy buttons (`DF-DEC-005`). The registry's stack names DesignForge `v0.9.0`.

## [0.20.0] - 2026-12-15

### Added

- `coreforge-docsite` draws the shared site chrome (`CF-DEC-014`): a hero band with breadcrumbs
  from a page's leading `# title` and paragraph (a page's own `site-hero` is kept), an "On this
  page" row on pages with five `##` sections or more, `search.json` in Quarto's format (one record
  per page and per `##`/`###` section) and a `404.html` with `<base>` and `noindex`, left out of
  the sitemap. A site theme whose `theme.json` lists `scripts` gets them on every page, with the
  header tools (theme toggle, search, phone menu) and an early head script that sets `html.js`
  and the stored theme. Changes the HTML of every docs site; without such a theme only the hero,
  the contents row, `search.json` and `404.html` are new.

- `coreforge-docsite` writes `og:site_name` and a Twitter Card on every page, and with the new
  `site.toml` key `image` (a PNG, plus optional `image_alt`) copies the image into the site and
  names it in `og:image` (size and alt) and `twitter:image` (`summary_large_image`).
- `site.toml` pages take `lastmod_from`: the tracked files that date a page generated before the
  build, so its sitemap entry gets a `lastmod`.

### Changed

- Registry `stack.forges.coreforge` at v0.19.0; reusable workflows fall back to `COREFORGE_REF` v0.19.0.
- Registry `stack.forges.handbookforge` at v0.35.0 (`43e9173`, on CoreForge 0.19.0).

## [0.19.0] - 2026-12-15

### Added

- Security tests (`PLAT-DEC-007`, `CF-DEC-013`): the code tier runs Ruff's security rules (`S`,
  inputs `security`, `security-paths`, `security-ignore`, `security-enforce`; report-only by
  default); `scorecard-audit.yml` runs OpenSSF Scorecard 5.7.0 weekly on every active repository
  and `coreforge scorecard` summarises it (report only); `reusable-release.yml` adds a CycloneDX
  SBOM of the release (`sbom-install`, cyclonedx-bom 9.0.2) and build-provenance and SBOM
  attestations (`attest`, default on); `coreforge site-check` reports `site-mixed-content`.
- Input-safety tests with Hypothesis (`tests/test_input_safety.py`); `verify-checksums` refuses a
  listed path that leaves its folder (`checksums-unsafe-path`) and a digest that is not hexadecimal.
- Coverage job input `apt-packages`. Registry floors: HandbookForge 75, hub 95, MediaForge 90, DocForge 85 (88 % in its CI);
  stack tools `cyclonedx-bom`, `hypothesis`, `scorecard`; action `actions/attest` v4.2.2
  (provenance and SBOM; `attest-sbom` is deprecated and its SBOM check needs a `serialNumber`,
  so the SBOM is no longer written with `--output-reproducible`).

### Changed

- Breaking for callers: "Architecture" and "Coverage" block by default (`architecture-enforce`,
  `coverage-enforce` default `true`) and join the code tier's required checks; a caller's release
  job must grant `id-token: write` and `attestations: write`
  ([`sdlc/templates/release.yml`](sdlc/templates/release.yml)).
- `pr-comment` refuses an API URL that is not HTTPS.

## [0.18.1] - 2026-12-14 (not tagged; its fix ships in 0.19.0)

### Fixed

- The package built from a release tag could ship stale modules: `build/lib/`, a local build left in the repository since 0.7.0, was packaged instead of `src/` (a wheel of v0.18.0 lacks `stack-check` and `coreforge.site.HeadTag`). `build/lib/` and `.coverage` are removed and ignored.

### Changed

- Registry `stack.forges.coreforge` at v0.18.0; reusable workflows fall back to `COREFORGE_REF` v0.18.0.

## [0.18.0] - 2026-12-14

### Added

- Verified documentation (`PLAT-DEC-008`, `CF-DEC-012`, module `coreforge.docs`):
  `coreforge docs-blocks` checks or writes generated blocks (`versions`, `links`, `testing`,
  `stack`) between `<!-- coreforge:<name>:begin/end -->` markers in any Markdown file;
  `coreforge doc-commands` checks the platform commands of shell code blocks against the installed
  CLIs' `--help`; `coreforge doc-links` checks links to `github.com/<owner>/<repo>/blob|tree/main/`
  paths (other repositories through blob-less clones with `--clone`); `coreforge docs-check` runs
  them with `doc-currency.toml`, which every repository now needs; `coreforge docs-touched` asks
  for "Docs: not needed because ..." when a pull request changes code without documentation;
  `coreforge docs-audit` and the daily `docs-audit.yml` keep one issue per repository with
  findings. The common tier gains the "Documentation" job (inputs `docs`, `docs-enforce`,
  `docs-install`), report-only unless `docs-enforce: true`. New templates: `sdlc/templates/doc-currency.toml` and
  `sdlc/templates/pull_request_template.md` (with a Documentation section).

### Changed

- Registry `stack.forges.coreforge` at v0.17.0; reusable workflows fall back to `COREFORGE_REF` v0.17.0.

## [0.17.0] - 2026-12-13

### Added

- The testing strategy in the registry (`PLAT-DEC-007`, `CF-DEC-011`): `layers` and a `layer` per
  repository, `site_only`, `stdlib_only`, `coverage.floor` (CoreForge 85, DesignForge 90,
  DiagramForge 65) and `testing` (twelve test types, required or recommended by kind).
  `coreforge repos` rejects a `uses` that points to a higher layer or goes round in a circle.
- `coreforge arch-check`: the imports of a checkout against the registry's layers and `uses`
  (`arch-undeclared-import`, `arch-upward-import`, `arch-stdlib-only`, `arch-rule-missing`).
- `coreforge coverage`: a coverage.py JSON report against the repository's floor.
- `coreforge testing`: the test types, layer and floor of each active repository, as text or JSON.
- Code tier: "Architecture" and "Coverage" jobs (`architecture`, `architecture-enforce`,
  `test-command`, `coverage-source`, `coverage-enforce`), report-only by default; registry
  `stack.tools` gains `pytest-cov` 7.1.0. CoreForge runs both in blocking mode.

- Registry `stack.tools`: the quality and build tools by version (actionlint-py, editorconfig-checker, gitleaks, lychee, markdownlint-cli2, mypy, pip-audit, Playwright, pytest, ruff, shellcheck-py, typos, zizmor). `coreforge stack-check` reads every literal tool version (a `<TOOL>_VERSION:` workflow variable, `tool==X.Y.Z` or `tool@X.Y.Z` in workflows, `pyproject.toml` and `requirements*.txt`, `uv.lock` packages) and reports `stack-tool-old`, `stack-tool-mixed` and, with `--exact` and in `stack-audit`, `stack-tool-drift`; `data.found.tools` lists them for the platform's versions page. The registry check rejects a tool without a plain `X.Y.Z`.

### Changed

- Registry `stack.forges` at the wave 3 releases (CoreForge v0.16.0, DesignForge v0.8.0, HandbookForge v0.34.0); reusable workflows fall back to `COREFORGE_REF` v0.16.0; the docs site builds with DesignForge v0.8.0.

## [0.16.0] - 2026-12-12

### Added

- `coreforge.currency` and `coreforge doc-currency`: documentation currency as facts (TOML, JSON or
  regex sources) and statements (`match` or `forbid`), with stale phrases and history files
  (`CF-DEC-010`).
- `coreforge.site.set_head_tags`, `HeadTag` and `serialize_json_ld`: replace a page's description,
  Open Graph and Twitter tags and its JSON-LD, keeping `</head>` onward byte-identical.
  `stamp_sitemap(exclude=)` leaves pages or folders out; added URLs are percent-encoded.
- `coreforge.evidence` (extra `evidence`) and `coreforge evidence capture|compare|pdf`: page
  screenshots at fixed viewports and schemes, before/after side-by-side PNGs with changed-pixel
  ratios, contact sheets and PDF pages as PNG.

### Changed

- Registry `stack.forges` at the wave 2 releases (CoreForge v0.15.0, DesignForge v0.7.0, DiagramForge v0.3.0, DocForge v0.8.0, HandbookForge v0.33.0); reusable workflows fall back to `COREFORGE_REF` v0.15.0; the docs site builds with DesignForge v0.7.0.

## [0.15.0] - 2026-12-12

### Added

- Registry fields for case sites: `pack`, `read_branch` and `companion_of` (the book whose sections
  the cases develop), checked by `coreforge repos` (`repos-cases-field`, `repos-companion`).
  `Registry.repository(name)`, `companions(book)` and `by_catalog(slug)`.
- The registry ships in the package: `coreforge.repos.packaged_registry()` reads
  `coreforge/registry.json`, a copy of `sdlc/repos.json` (`make registry`; `make check` fails
  while they differ). DocForge's `design/sites.yaml` and the hub's `companions` list stop repeating
  the sites' addresses (Forge Platform extraction plan, wave 2).

### Changed

- Registry `stack.forges`: CoreForge v0.14.0, DesignForge v0.6.0, DocForge v0.7.0 (wave 1 of the 2026-12-12 extraction plan); reusable workflows fall back to CoreForge v0.14.0 (`COREFORGE_REF`); the docs site uses DesignForge v0.6.0.

## [0.14.0] - 2026-12-12

### Added

- `reusable-pages.yml`: the documentation-site step every forge copied (build, upload, Pages
  deployment, `coreforge site-check` of the deployed pages). Inputs `build-command`, `site-dir`,
  `deploy`, `check-pages`, `product`, `quarto-version`, `uv-version`, `apt-packages`,
  `pip-requirements`, `expose-token`; caller template `sdlc/templates/pages.yml`. The check installs
  the CoreForge commit the caller pins for this workflow. CoreForge's own site uses it.
- `coreforge.reproducible.zip_tree`: reproducible ZIP of a directory (sorted entries, one time
  stamp, mode 0644), byte-identical to HandbookForge's `archive_tree`, which it replaces.

### Changed

- The registry's HandbookForge release moves to v0.30.0 (`971f562`: `handbookforge diagrams` on
  DiagramForge 0.2.0); the hub, the sample and the architecture books pin it.
- The registry's CoreForge release moves to v0.13.1 (`8b214ad`); the reusable workflows' fallback
  `COREFORGE_REF` follows.

## [0.13.1] - 2026-12-11

### Changed

- The registry's DiagramForge release moves to v0.2.0 (`1cbc147`, the books' Graphviz renderer,
  DiagramForge `DG-DEC-002`), and HandbookForge's entry `uses` DiagramForge: `handbookforge
  diagrams` depends on it.
- The registry's forge releases move to CoreForge v0.13.0 and DesignForge v0.5.0 (which no longer
  pins a CoreForge commit, DesignForge `DF-DEC-004`); the reusable workflows' fallback
  `COREFORGE_REF` and the documentation site follow.
- The registry marks `handbook-security-architecture` `active`: its CI runs on the shared stack, so
  `repo-settings.sh` requires its checks and the daily `stack-audit` covers it.

## [0.13.0] - 2026-12-11

### Added

- `coreforge-docsite`: `[[links]]` in `site.toml` add navbar links to other sites (title, url,
  optional icon), drawn after the pages and before Source. Every forge site uses it to link the
  Forge Platform home (Forge Platform `PLAT-DEC-006`, Owner choice 2026-12-11: the link goes in
  the header of every site). This site has it already.

### Changed

- The extraction clean-up table moved to the Forge Platform roadmap (`PLAT-DEC-001`,
  `PLAT-DEC-002`); `STATUS.md` links to it, and the README's introduction points to the platform
  site for the forge family.
- The registry's forge releases move to CoreForge v0.12.1, DesignForge v0.4.3 and HandbookForge
  v0.29.0, the releases every product aligned to; the reusable workflows' fallback
  `COREFORGE_REF` moves to v0.12.1 and the documentation site to DesignForge v0.4.3. Dependabot
  leaves this repository's own forge pins to the alignment pull requests.

## [0.12.1] - 2026-12-11

### Fixed

- `stack-check` reads a forge pin's version from the comment line right above it when that line
  names the pin's commit (`# HandbookForge v0.28.0 (9ec5857)`), the form the book template and
  `handbookforge upgrade` write, instead of reporting `stack-forge-unversioned`.

## [0.12.0] - 2026-12-11

### Added

- Python 3.14 (`CF-DEC-009`): the registry's `python.minimum` and `python.ci` are `3.14`; the
  `coreforge` package requires Python 3.14 or later; every reusable workflow runs 3.14 and
  `reusable-code.yml`'s `python-version` and `minimum-python` default to it. **Breaking**: callers
  move `requires-python` and their `python-version` literals to 3.14 with this release.
- Exact stack (`CF-DEC-008`): `sdlc/repos.json` pins each action and each forge release as
  `{version, sha}`, adds `uv` (`0.13.14`) and a `uses` list per repository.
- `coreforge stack-check` checks forge pins (reusable workflows, `pyproject.toml`,
  `requirements*.txt`, `docforge.lock`), `setup-uv` versions, `uses`, and the generated stack block
  of `CONTRIBUTING.md`; `--exact` refuses any version other than the registry's.
- `coreforge stack-docs [--write]` writes that block; `coreforge stack-audit` clones every active
  repository and checks it exactly, with a Markdown table (`stack-audit.yml`, daily and on each
  registry change).

### Changed

- The reusable workflows install CoreForge `0.11.0` (was `0.10.0`) for their helpers and as
  `stack-check`'s fallback.
- `reusable-hygiene.yml` runs `stack-check` with the CoreForge commit the caller pins for it (was
  always `COREFORGE_REF`), exact inside CoreForge. **Breaking for callers on `enforce: true`**:
  after moving to this release a repository needs the generated block (`coreforge stack-docs
  --write`), a `# vX.Y.Z` comment on every forge pin, one commit per forge, and `version:` on
  `setup-uv`.
- The code tier's required checks add "code / Minimum Python".
- `sdlc/templates/dependabot-actions.yml` ignores forge pins (`cesarcastrocuba/*`): they move with
  the alignment pull requests.

## [0.11.0] - 2026-12-11

### Added

- `reusable-hygiene.yml`: the "Workflow lint" job runs `coreforge stack-check` against the
  registry of the CoreForge release it pins (input `stack`, default `true`). A caller with
  `enforce: true` whose Python, Quarto, runner or action versions differ from the stack now fails
  that job: align the repository (every active repository matched on 2026-12-11) or set
  `stack: false` while it moves.

### Changed

- `reusable-code.yml` and `reusable-release.yml` install CoreForge `0.10.0` (was `0.3.0`); the
  three reusable workflows pin one `COREFORGE_REF`.

## [0.10.0] - 2026-12-11

### Added

- The technical stack in the registry (`CF-DEC-007`): `stack` in `sdlc/repos.json` names the
  minimum Python (3.11), the CI Python (3.12), Quarto 1.11.9, the runner (`ubuntu-24.04`) and the
  lowest version of each GitHub Action; a repository entry may override part of it.
  `coreforge.stack` and `coreforge stack-check` compare a checkout with it (`stack-*` problems)
  and report the versions it uses in `data.found`.
- `reusable-code.yml`: inputs `minimum-python` (default 3.11) and `minimum-python-command`; when
  the command is set, the "Minimum Python" job installs the project on that Python and runs it.
  The caller template sets it to the tests.

## [0.9.0] - 2026-12-11

### Added

- The repository registry `sdlc/repos.json` (`coreforge.repos/v1`, `CF-DEC-006`): every
  repository of the project with its kind, title, site, own CI checks, baseline tiers and status,
  including DesignForge, DiagramForge, MediaForge, Forge Platform (kind `platform`; its site reads
  the registry) and the three new security handbooks (`pending`: no required checks or CodeQL
  until their CI runs). `coreforge.repos` and `coreforge repos`
  check it, list repositories and sites, print a repository's required checks, and check the hub
  catalog against it (`--catalog`).

### Changed

- `repo-settings.sh` reads the registry instead of its own `ALL_REPOS`, `REQUIRED_CHECKS` and
  `CODE_REPOS`; downloaded on its own, it fetches `sdlc/repos.json` from `main`. The required
  checks of the fifteen existing repositories are unchanged (tested). CodeQL default setup now
  also covers DesignForge and DiagramForge, like every other forge.

## [0.8.0] - 2026-12-11

### Added

- `STATUS.md` tracks the extraction clean-up: each original copy left in a forge, where it moved
  and the pull request that deletes it.
- The CoreForge documentation site, <https://cesarcastrocuba.github.io/coreforge/>: the `pages`
  workflow builds `site.toml` with `coreforge-docsite` and the DesignForge `0.4.0` site theme
  (`requirements-site.txt`), deploys it from `main` and checks the deployed pages with
  `coreforge site-check`.
- `repo-settings.sh` knows MediaForge: it is in the default repository list, its `main` ruleset
  requires `checks`, the four `hygiene` jobs and `code / Code checks`, and it is a code repository,
  so the script turns on CodeQL default setup there.

### Fixed

- `find_pins` and `coreforge check-pins` stop a pin's commit at a quote or a comma, so a pin
  inside a TOML string (`"pkg @ git+https://...@<sha>", # vX.Y.Z` in `pyproject.toml`) is exact
  and keeps its tag comment instead of being reported as `pin-not-exact`.

### Changed

- `coreforge-docsite` draws the forges' common header and footer (DesignForge `DF-DEC-003`):
  - Header: the brand on the left; links on the right, each with an optional icon (`icon`).
    Pages that share a `menu` go in one `<details>` dropdown. The repository link comes last,
    with the GitHub icon.
  - Footer: a bold `lead` line, then the licence line, the source link, `llms.txt` and the theme
    credit.
  - The icons come from the site theme's `theme.json` (`icons`). `copy_theme` now returns them as
    a third value.
  - New classes: `site-bar`, `site-menu`, `site-chevron`, `site-footer-lead`, `site-footer-links`.
    The navigation is now a list.
- The CoreForge site uses icons, a "Project" menu and a footer lead.

## [0.7.0] - 2026-12-11

### Added

- `coreforge.site` (`CF-DEC-005`): `llms_txt`, `robots_txt`, `stamp_sitemap` (canonical folder
  URLs, every published page, `lastmod` from a callback), `add_head_metadata` with
  `website_ld`, `breadcrumb_ld` and `json_ld_script`, and `hidden_site_paths`. Stdlib only, no
  look: the theme goes to DesignForge.
- `coreforge.sitecheck` and the `coreforge site-check URL --page P` command: a deployed site
  serves every page and the stylesheets, scripts and images it loads (`site-page-missing`,
  `site-asset-missing`), with retries.
- `coreforge.contrast`: WCAG 2.2 `contrast_ratio` and `check_contrast` (`contrast-low`).
- `coreforge.docsite` and the `coreforge-docsite` command (optional `site` extra, Python-Markdown):
  a forge's documentation site from the Markdown listed in `site.toml`, with link rewriting,
  GitHub alerts as callouts, `llms.txt`, sitemap and head metadata; the look comes from a site
  theme folder (DesignForge exports one). CoreForge's own `site.toml`.
- Documentation: `CF-DEC-005`, the "Static sites" section and adoption step of
  `docs/contract.md`, `README.md` and `STATUS.md`.
- `repo-settings.sh` knows DesignForge and DiagramForge: both are in the default repository list
  and their `main` ruleset requires `checks`, the four `hygiene` jobs and `code / Code checks`.

### Fixed

- `repo-settings.sh` reports the CodeQL default setup step: it prints the state GitHub reads back
  (`configured` or not) and the API answer, and a failure there no longer stops the script before
  the rulesets; the repositories left unconfigured are listed at the end.

### Changed

- `repo-settings.sh` requires the blocking SDLC baseline jobs on `main` next to each repository's
  own CI gate: the four `hygiene` jobs everywhere, the two `content` jobs in CoreForge, the
  template, the books and the case sites, and `code / Code checks` in the code repositories.
  `REQUIRED_CHECKS` entries are now separated by `;` because these names contain spaces.
- CoreForge's own `content.yml` runs with `enforce: true`, like its hygiene and code callers.
- Documentation: `CF-DEC-004` (the baseline is blocking in every repository), the rollout in
  `sdlc/README.md` marked as done, `STATUS.md` and the README example (`enforce: true`).

## [0.6.0] - 2026-12-11

### Added

- `reusable-content.yml` input `external-links` (default `false`): both lychee steps also check
  external URLs, with retries, a timeout, HTTP 429 accepted and `.lycheeignore` honoured. The
  caller template `sdlc/templates/content.yml` runs weekly (Monday 06:17 UTC) and turns it on only
  for the scheduled run; pull requests stay offline.

## [0.5.0] - 2026-12-11

### Added

- Content tier of the SDLC baseline: `reusable-content.yml` (documentation lint with
  markdownlint-cli2 0.24.2, an offline link and anchor check with lychee 0.24.2 verified by
  SHA-256, Ruff 0.17.7 on helper scripts; an optional preview build with Quarto, system packages
  and pip requirements, an offline link check of the built HTML and the `content-preview`
  artifact), the book caller `sdlc/templates/content.yml`, and its section in `sdlc/README.md`.
  Report-only by default; a failed preview build always fails.

## [0.4.0] - 2026-12-10

### Added

- Code tier of the SDLC baseline: `reusable-code.yml` (Ruff with an explicit rule list and
  optional format check, mypy on chosen paths, pip-audit, `coreforge licenses`; report-only
  unless `enforce: true`) and the caller template `sdlc/templates/code.yml`. CoreForge runs it on
  itself in blocking mode (`code.yml`).
- `reusable-release.yml` and `sdlc/templates/release.yml`: `coreforge release-check`, optional
  release files with `build-info.json` and `SHA256SUMS`, then the tag and the GitHub release;
  dry run by default. CoreForge's own `release.yml` now calls it.
- `repo-settings.sh` turns on CodeQL default setup for the code repositories (CoreForge,
  HandbookForge, the hub, DocForge).
- `scripts/check_baseline.sh` checks the three caller templates and that the reusable workflows
  pin one CoreForge release.

## [0.3.0] - 2026-12-10

### Added

- `coreforge.conventions` and `coreforge conventions`: one rule source for branch names, pull
  request titles, commit messages and release tags, configurable in
  `[tool.coreforge.conventions]`, with a hint for tool-prefixed branch names; pre-commit hooks
  `coreforge-commit-msg` and `coreforge-branch` (`.pre-commit-hooks.yaml`).
- `coreforge.reproducible` and `coreforge source-date-epoch`: `SOURCE_DATE_EPOCH` from the
  environment or the commit, and a context manager that sets it with `TZ=UTC`.
- `coreforge.prcomment` and `coreforge pr-comment`: one marked pull request comment per report,
  updated in place.
- `coreforge.licenses` and `coreforge licenses`: copyleft-only licenses of installed packages
  fail, LGPL/MPL and permissive alternatives pass, reviewed exceptions are recorded.
- Rulesets as code: `sdlc/rulesets/main.json` and `release-tags.json`. `repo-settings.sh` reads
  them (same bodies as before, checked) and `--report` lists rulesets they do not manage.

### Fixed

- `coreforge.licenses` reads metadata with `get_all`, which the Python 3.11 metadata protocol
  types.

## [0.2.0] - 2026-12-10

### Added

- The forge contract (`docs/contract.md`, `CF-DEC-002`) and the stdlib-only Python package
  `coreforge` (Python 3.11+): `result` (`Problem`, `Result`, text, JSON
  `coreforge.result/v1` and GitHub annotations, exit codes 0/1/2), `doctor` (tool probes with
  minimum versions), `buildinfo` (`build-info.json` `coreforge.build-info/v1` and
  `SHA256SUMS`, verification), `ci` (job summary and annotations), `release` (semantic
  version, version files, changelog section, existing tag) and `pins` (exact Git pins, remote
  tags, newest release), and the `coreforge` command with `release-check`, `build-info`,
  `verify-checksums`, `check-pins` and `ci-report`.
- `make check` and the `checks` job also run Ruff, mypy (strict) and pytest on Python 3.11.

## [0.1.0] - 2026-12-10

### Added

- SDLC baseline, moved from HandbookForge (`sdlc/` and `reusable-hygiene.yml` at HandbookForge
  `cf20114`, `CF-DEC-001`): the reusable workflow `reusable-hygiene.yml` (branch name and
  Conventional Commit title, actionlint, zizmor, gitleaks, typos, editorconfig-checker;
  report-only unless `enforce: true`), the caller and policy templates under `sdlc/templates/`,
  and `sdlc/repo-settings.sh`, which now also manages `coreforge` (required check `checks`).
  Inputs and tool versions are unchanged, so a caller moves by changing its `uses:` line only.
- CoreForge's own gates: `ci` (`checks`: shellcheck, actionlint on the workflows and the caller
  template, `scripts/check_baseline.sh`) and `hygiene` in blocking mode; Dependabot for actions;
  `release` workflow for `vX.Y.Z` tags; `.editorconfig`, `SECURITY.md`, `_typos.toml`.

### Fixed

- `reusable-hygiene.yml`: the actionlint step no longer trips shellcheck SC2016 on its own Go
  template (a comment-only change; behaviour is the same).
