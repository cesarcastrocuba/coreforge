# Python API

The `coreforge` package needs only the standard library. A forge imports the modules it needs;
each module's documentation is on its Baseline page.

| Module | What it gives | Page |
| --- | --- | --- |
| `coreforge.result` | `Problem`, `Result`, `render_text`, `exit_code`: one result model and exit codes 0, 1 and 2 | [Results and exit codes](../baseline/package/results.qmd) |
| `coreforge.doctor` | `Requirement`, `run_doctor`: a forge's environment check | [Results and exit codes](../baseline/package/results.qmd) |
| `coreforge.buildinfo` | `build-info.json` and `SHA256SUMS` | [Build info and checksums](../baseline/package/build-info.qmd) |
| `coreforge.pins` | Pins of actions and dependencies by commit | [Releases and pins](../get-started/releases-and-pins.qmd) |
| `coreforge.conventions`, `coreforge.reproducible` | Branch and title conventions; `SOURCE_DATE_EPOCH` | [Conventions and reproducible time](../baseline/package/conventions.qmd) |
| `coreforge.prcomment` | One pull request comment per report | [Pull request reports](../baseline/package/pr-reports.qmd) |
| `coreforge.licenses` | The licences of the installed packages | [Licences](../baseline/package/licences.qmd) |
| `coreforge.site`, `coreforge.sitecheck`, `coreforge.contrast` | `llms.txt`, `robots.txt`, sitemaps, the deployed-site check, colour contrast | [Static sites](../baseline/package/sites.qmd) |
| `coreforge.quartosite`, `coreforge.projectsite`, `coreforge.sitebuild` | The common template of the forge sites: sections and `_quarto.yml`, the Project pages, the shared build steps | [Static sites](../baseline/package/sites.qmd) |
| `coreforge.currency` | Documentation currency | [Documentation currency](../baseline/package/currency.qmd) |
| `coreforge.evidence` | Screenshots and their comparison (extra `evidence`) | [Visual evidence](../baseline/package/evidence.qmd) |
| `coreforge.repos`, `coreforge.stack`, `coreforge.stacksync` | The registry, the stack checks, the alignment pull requests | [Registry and stack](../get-started/registry-and-stack.qmd) |
| `coreforge.arch`, `coreforge.coverage` | Architecture and coverage checks | [Architecture and coverage](../baseline/package/testing.qmd) |

```python
from coreforge.result import Result, render_text, exit_code
from coreforge.doctor import Requirement, run_doctor

result = run_doctor("handbookforge", [Requirement("quarto", "renders the editions", minimum="1.8")])
print(render_text(result), end="")
raise SystemExit(exit_code(result))
```
