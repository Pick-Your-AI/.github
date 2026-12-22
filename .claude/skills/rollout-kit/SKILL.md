---
name: rollout-kit
description: >-
  Ship a Pick Your AI feature as a repeatable, owner-ready rollout kit:
  check prior work and recently created organization repos, settle owner
  decisions, build in a worktree, test, run an independent review and fix
  findings, write docs, write an idempotent enable script
  (ops/enable-<feature>.mjs), open PRs in the same repo only, ship, and
  report. Use when asked to run /rollout-kit <feature> or prepare a feature
  rollout kit.
argument-hint: "<feature>"
---

# Rollout Kit

Use this 10-stage procedure to ship `<feature>` so that an owner only runs one
command (`node ops/enable-<feature>.mjs`), clicks links, approves PRs, and
pastes keys.

## Rules

- Keep changes scoped to the target repository unless an owner explicitly approves cross-repo work.
- Never commit secrets, tokens, or private repository names to public repositories.
- Never merge PRs or close issues without explicit owner authorization.
- Sign commits (`git commit -S`) and verify every check locally before pushing.

## Stages

### 1. Check for prior work, including new repos

1. Search existing issues, pull requests, branches, and documentation in the target repository and `Pick-Your-AI/.github` for prior work on `<feature>`.
2. List the organization's recently created repositories so newly created repos are not missed:
   ```sh
   gh repo list Pick-Your-AI --limit 50 --json name,createdAt,updatedAt,url \
     --jq 'sort_by(.createdAt) | reverse | .[:15]'
   ```
3. Check `docs/NAMING.md` and `governance/repository-register.json` in `Pick-Your-AI/.github` for naming constraints or existing records.

### 2. Settle the owner decisions

1. List every open decision before writing implementation code: repository placement, scope, permissions, secrets/keys, external services, and governance approvals.
2. If escalation is needed, resolve current recipients through `governance/router.py` and `governance/escalation-policy.json` in `Pick-Your-AI/.github`.
3. Present concise options with recommendations to the owner and confirm their decisions before proceeding.

### 3. Build in a worktree

1. Create an isolated git worktree or clean branch off `origin/main` (for early contributors, use `contrib/<login>/<topic>`).
2. Implement `<feature>` cleanly with minimal, reviewable commits.

### 4. Test

1. Run all applicable repository unit tests, linters, schema/policy validators, and `git diff --check`.
2. Run secret scanning before pushing:
   ```sh
   gitleaks detect --source . --no-git --exit-code 1
   ```
3. Fix all failures before moving to review.

### 5. Have the work independently reviewed, and fix what the review finds

1. Run an independent review (for example, a separate reviewer or agent, or Pullfrog review) against the diff and acceptance criteria.
2. Fix every valid finding, re-run all tests and checks from Stage 4, and verify no regressions were introduced.

### 6. Write the docs

1. Document what `<feature>` does, prerequisites, required keys/secrets or variables, verification steps, and the revert/rollback path.
2. Verify all relative links, heading anchors, and example commands match the implemented code.

### 7. Write the idempotent enable script

1. Create `ops/enable-<feature>.mjs` so an owner only runs:
   ```sh
   node ops/enable-<feature>.mjs
   ```
2. Make the script idempotent: re-running it must safely detect already-configured state and converge without duplicating resources or failing.
3. Read credentials from environment variables or prompt/print exact console links for keys to paste; never hardcode secrets or private repository names.
4. Fail closed with clear diagnostics on missing prerequisites or unexpected API responses.

### 8. Open PRs in the same repo only

1. Open pull request(s) only in the target repository for `<feature>`.
2. Reference the tracking issue (e.g., `Refs Pick-Your-AI/.github#<issue>`), summarize the changes, and include local verification output.
3. Use `gh pr create --body-file -` for non-draft PRs once ready.

### 9. Ship

1. Monitor required CI checks and address any review feedback.
2. Leave merging, PR approvals, key pasting, and running `node ops/enable-<feature>.mjs` to the owner/maintainers unless explicitly authorized.

### 10. Report

Deliver a concise final report containing:
- PR URL(s) and head commit SHA(s)
- Local test, validator, and secret-scan results
- Exact owner command (`node ops/enable-<feature>.mjs`) and any links to click, PRs to approve, or keys to paste
- Any remaining risks, open questions, or follow-up items
