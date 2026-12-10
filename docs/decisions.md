# Decisions

Owner decisions for CoreForge, numbered `CF-DEC-NNN`. The SDLC baseline was approved in the
project on 2026-12-10 and first recorded in HandbookForge (`sdlc/README.md` there); this register
starts with its move.

| ID | Status | Decision | Rationale |
| --- | --- | --- | --- |
| CF-DEC-001 | Approved | Owner decision 2026-12-10: the Owner created `coreforge` (public) as the common base of the forges. It holds (1) the SDLC baseline now in HandbookForge (`sdlc/`, the reusable workflows, `sdlc/repo-settings.sh`, the conventions: `<type>/<topic>` branches, Conventional Commit titles, squash only) and (2) utilities shared by HandbookForge, DocForge and the future MediaForge. Product-specific logic stays in each forge. The eleven repositories repin their callers here; HandbookForge drops its copies. | A repository named `.github` cannot be added to the agents' project, and the baseline should not live inside one product. MediaForge starts from this base. |

## Recording a decision

1. Add the proposal in a pull request with context, alternatives and consequences.
2. Keep the status **Proposed** until the Owner confirms it.
3. Do not rewrite an approved decision; supersede it with a new row that references the old ID.
