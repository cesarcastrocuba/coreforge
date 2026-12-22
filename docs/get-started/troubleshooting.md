# Troubleshooting

The checks name each problem with a code. The common ones, what they mean and the fix:

| Code | Meaning | Fix |
| --- | --- | --- |
| `stack-undeclared` | The repository uses a tool (Quarto, uv) that its registry entry does not list in `uses` | Add it to `uses` in the registry; it reaches the repository with the next CoreForge release |
| `stack-unused` | The registry entry lists a tool the repository does not use | Remove it from `uses`, or land it with the change that starts using the tool |
| `stack-forge-mixed` | The workflows pin different CoreForge commits | `coreforge repin --registry <file> --repo <name>` pins every workflow to one release |
| `stack-docs-stale` | The stack block in `CONTRIBUTING.md` no longer matches the pins | `coreforge stack-docs --registry <file> --repo <name> --write` |
| `docs-block-stale` | A generated block in `README.md` or `STATUS.md` differs from the registry | `coreforge docs-blocks --registry <file> --repo <name> --write` |
| `evidence-unavailable` | Playwright or its browser is missing | Install the `evidence` extra and `playwright install chromium` |

## The check reads an old registry

`stack-check` and `docs-check` in a workflow read the registry of the CoreForge commit the
repository pins. A fix merged to CoreForge's `main` takes effect after a release and a repin.
Locally, pass `--registry` and `--repo` so the command does not guess.

## pip-audit fails on a dependency with no fixed release

The code tier fails on a known vulnerability. When no fixed release exists yet and the package
never calls the affected code, the Owner can approve a reviewed exception in the caller's
`code.yml` (`audit-ignore`, one `ID=REASON` per line), removed once the fix ships.

## The site check fails after a deploy

`coreforge site-check` opens the pages named in `check-pages` on the deployed site. A missing page
usually means its address changed: add a redirect for the old address, or update `check-pages`.
