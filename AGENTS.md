# ShelfTempo repository instructions

Use Brazilian Portuguese with the owner and in personal Jira. Write repository
documentation, code identifiers, comments, docstrings, and GitHub material in
English. Preserve existing owner changes, the reserved `streamlit_app.py` entry
point, and the Phase 1A artifacts in `docs/validation/neon/`.

## Start or resume a session

1. Confirm the clone and branch with `git status --short --branch` and
   `git remote -v`. The expected origin is `renahangil/shelftempo`. Review
   existing changes before editing.
2. Read the complete owner-approved plan and confirm its version against the
   Jira decision. The v0.5 approval is recorded in
   [PP-4](https://renahangil.atlassian.net/browse/PP-4). Look for the approved
   copy in the clone's existing plan location, typically
   `docs/plans/Plan_v0.5.md` or `Plan_v0.5.md` at the root, and check the
   owner-provided copy in Downloads. Ask for the Markdown through Codex if the
   approved copy is unavailable. Keep the plan and personal paths private.
3. Use the personal [Jira project PP](https://renahangil.atlassian.net/browse/PP)
   and component ShelfTempo. Match the Task key on the branch to the Jira
   issue, then read its parent, criteria, latest evidence, and dependencies.
   If the branch has no key, search by component, parent, and intended outcome
   before creating a Task. Phases 0 and 1 use
   [PP-3](https://renahangil.atlassian.net/browse/PP-3). Use
   [the Jira templates](docs/JIRA_PROMPTS_PP.md). Set Renahan Gil as Assignee
   on every card you create unless he specifies another assignee. Use the
   matching account for the Jira site and verify the saved assignment.
4. Resume from the last verified result. Check the working-tree diff and
   recorded blockers before repeating work. If Jira is unavailable, keep a
   private record of pending updates and continue independent local work.

## Keep plans out of Git

Locate the clone-local exclusion file with `git rev-parse --git-path info/exclude`.
Before saving a plan in a clone, confirm that the owner has approved the local
configuration and that the file contains `Plan_v*.md` and `Plan_v*.pdf`.
Verify the actual plan paths with `git check-ignore -v -- <plan-path>`. Check
`git ls-files -- ':(glob)**/Plan_v*.md' ':(glob)**/Plan_v*.pdf'` and
`git diff --cached --name-only` before staging or pushing work. Repeat the
exclusion check in each clone. Never force-add a plan. If a plan is tracked,
pause publication and review the exposure with the owner.

## Implement and verify

- Work on a short-lived Task branch from current `main`, using the real Jira
  key, and submit every change to `main` through a PR, including changes
  limited to the root `README.md`. The post-merge CI skips root README-only
  changes. Confirm the Streamlit deployment branch before the first push and
  follow the plan's staging and production promotion gates.
- Use the repository's documented install and test commands as they become
  available. Run the Ruff check and format check over the paths listed in
  `.github/workflows/ci.yml`, then run `python -m pytest -q tests`.
  For database tests, use the disposable `shelftempo-test` Compose project,
  temporary Parquet paths, and synthetic fixtures. Verify migrations and repeat
  loads without writing to the existing development or cloud data.
- The Phase 1A Neon checks are interactive, read-only validation artifacts.
  Their prerequisites and commands are in the local guide at
  `docs/validation/neon/README.md` when the Phase 1A artifacts are available.
  Run them only with an authorized connection. Review the original evidence
  in [PP-5](https://renahangil.atlassian.net/browse/PP-5).

## Record evidence and approvals

In Jira, record the command or procedure, expected and observed results, test
scope, blockers, and commit or PR when available. Sanitize output and keep
credentials, private plans, personal paths, and raw source data out of shared
evidence. Verify Jira writes before retrying. Keep each card in sync with the
work as it progresses. Move it to Ready to Start when prerequisites are met,
In Progress when work begins, and In Validation when the deliverable and
evidence are ready for review. Use the transitions available for the card and
verify the resulting status. Record blockers when they arise and return the
card to active work when validation finds issues. Close routine Tasks when
their criteria, evidence, and required approvals are complete. Check the final
resolution and parent. Report the Task key, verified result, and next action
at each checkpoint.

Continue authorized reversible work. Ask the owner before changing
configuration, crossing a plan approval gate, making material scope or
architecture changes, incurring new costs, exposing data, taking destructive
actions, or publishing to production. Record the decision and its conditions
in Jira before resuming the affected work.
