# Agent and contributor instructions

These rules apply to every contributor, human or AI, whatever tool or model is used. They describe
**roles, not products**. Status lives only in [`STATUS.md`](STATUS.md); decisions live only in
[`docs/decisions.md`](docs/decisions.md).

## Mission

Maintain CoreForge, the common base of the project's forges. This repository owns the SDLC
baseline (reusable workflows, templates and repository settings) and, once the Owner approves each
extraction, the utilities that HandbookForge, DocForge and MediaForge share. Product-specific
logic stays in each forge.

## Roles

| Role | Responsibility |
| --- | --- |
| **Owner** | Approves decisions marked *Owner*, releases, and any change to the baseline's blocking rules. Merges to `main`. |
| **Implementer** | Makes one scoped change in an exclusive write set, runs the checks and records evidence. |
| **Reviewer** | A *different* person or agent. Reviews the exact pull-request HEAD and posts classified findings. |

An implementer must never review or merge their own work without the Owner's explicit approval.

## Workflow

1. Read `STATUS.md`, `docs/decisions.md` and the pull request or issue that scopes the change.
2. Create a short-lived branch from `main` named `<type>/<topic>` (see
   [`sdlc/README.md`](sdlc/README.md#branches-commits-and-pull-requests)); the pull request title is
   a Conventional Commit.
3. Run `make check` and record the commands and results in the pull request.
4. The Owner merges (squash only) and approves releases.

## Rules

- Every caller pins this repository by a released commit; never ask a caller to use a branch.
- A change to `reusable-hygiene.yml` inputs or defaults is a breaking change for callers when it
  makes a passing caller fail; release it as a new minor version (major from 1.0.0) and note it in
  `CHANGELOG.md`.
- Released tags are never moved or deleted.
- Extract shared code here only after an Owner decision names what moves; the forges then depend
  on a released CoreForge version, never on a checkout.
- Never invent build results or validation claims. Report the commands actually run.
- No secrets, personal data or unlicensed third-party assets.
- Repository documentation is written in English.
