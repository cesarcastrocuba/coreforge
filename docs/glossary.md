# Glossary

| Term | Meaning |
| --- | --- |
| Baseline | The shared way of working: reusable workflows, templates, settings and conventions every repository runs |
| Caller | A repository that calls CoreForge's reusable workflows or installs the package |
| Tier | A group of checks a repository runs: hygiene, code, content, pages |
| Report-only | A tier with `enforce: false`: it reports findings and passes |
| Blocking | A tier with `enforce: true`, required by the `main` ruleset |
| Pin | A dependency or workflow fixed to a released commit, with its version in a comment |
| Repin | Moving every pin of a repository to one release (`coreforge repin`) |
| Registry | `sdlc/repos.json`: every repository, its kind, site, layer, tiers and tools, and the stack |
| Stack | The versions every repository shares: Python, Quarto, uv, actions and forge releases |
| Stack-sync | The workflow that opens a pull request in each repository whose pins lag the registry |
| Layer | The platform level of a forge: base, look, products, library; a forge imports only lower layers |
| Forge | A product repository of the platform: CoreForge, AssistForge, DesignForge, DiagramForge, DocForge, MediaForge, HandbookForge |
| Result | The `coreforge.result/v1` document a command prints with `--json` |
| Site check | The check that opens a deployed site's pages after each deploy |
