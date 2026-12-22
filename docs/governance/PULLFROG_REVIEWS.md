# Shared Pullfrog Review Workflows

Pullfrog routine and final merge reviews are served from shared reusable workflows in `Pick-Your-AI/.github`:

- [`.github/workflows/pullfrog-routine-reusable.yml`](../../.github/workflows/pullfrog-routine-reusable.yml)
- [`.github/workflows/pullfrog-final-reusable.yml`](../../.github/workflows/pullfrog-final-reusable.yml)

Caller repositories do not store copies of `.github/scripts/pullfrog_*.py`.

## Pin Rule

- **Pullfrog action (`pullfrog/pullfrog`)**:
  - In the shared reusable workflows, `pullfrog/pullfrog` is pinned to the verified commit SHA (`4aeccc0c8870c753276f7abe6a646b3cec818780` / `v0.1.193`).
  - Manual dispatch workflows (`.github/workflows/pullfrog.yml`) keep `pullfrog/pullfrog@v0` untouched per org policy.
- **GitHub-owned actions**: `actions/checkout`, `actions/upload-artifact`, and `actions/download-artifact` are pinned to verified commit SHAs matching `Pick-Your-AI/.github` `main`.
- **Caller references**: Every caller repository must reference the reusable workflows by full 40-character commit SHA and pass `controller-ref` equal to that exact SHA so the controller scripts match the workflow revision.

## Caller Workflow Templates

Keep the caller workflow filenames and triggers unchanged:

- `pullfrog_context.py` accepts incremental baselines only from `.github/workflows/pullfrog-routine.yml`.
- `pullfrog_final.py` looks up earlier final reviews only from `.github/workflows/pullfrog-final.yml`.

### Routine Review Caller (`.github/workflows/pullfrog-routine.yml`)

```yaml
name: Pullfrog targeted review
on:
  pull_request_target:
    types: [opened, reopened, ready_for_review, synchronize]
  workflow_dispatch:
    inputs:
      pull_request:
        description: Open pull request number
        type: number
        required: true
      specialists:
        description: Focus of the review
        type: choice
        default: automatic
        options: [automatic, parallel, behavior, contracts, tests, compatibility, glm]

permissions: {}
concurrency:
  group: pullfrog-routine-${{ github.event.pull_request.number || inputs.pull_request }}
  cancel-in-progress: true

jobs:
  review:
    uses: Pick-Your-AI/.github/.github/workflows/pullfrog-routine-reusable.yml@<FULL_COMMIT_SHA>
    permissions:
      contents: read
      pull-requests: write
      issues: read
      statuses: write
      actions: read
      id-token: write
    with:
      specialists: ${{ inputs.specialists || 'automatic' }}
      pull-request: ${{ format('{0}', github.event.pull_request.number || inputs.pull_request || '') }}
      controller-ref: <FULL_COMMIT_SHA>
```

### Final Merge Review Caller (`.github/workflows/pullfrog-final.yml`)

```yaml
name: Pullfrog final merge review
run-name: Final merge review of PR ${{ inputs.pr }}
on:
  workflow_dispatch:
    inputs:
      pr:
        description: Pull request number ready to merge after CI
        required: true
        type: number

concurrency:
  group: pullfrog-final-${{ github.repository_id }}-${{ inputs.pr }}
  cancel-in-progress: false
permissions: {}

jobs:
  final:
    if: github.ref == format('refs/heads/{0}', github.event.repository.default_branch)
    uses: Pick-Your-AI/.github/.github/workflows/pullfrog-final-reusable.yml@<FULL_COMMIT_SHA>
    permissions:
      contents: read
      checks: write
      statuses: read
      issues: read
      pull-requests: read
      actions: read
      id-token: write
    with:
      pr: ${{ inputs.pr }}
      controller-ref: <FULL_COMMIT_SHA>
```

## Per-Repository Customization

- **`vars.PULLFROG_REVIEW_FOCUS`**: Read from the caller repository's Actions variables inside the reusable workflow.
- **`.github/pullfrog/{area}-review.md`**: Read from the reviewed candidate repository by `pullfrog_context.py`.

## Single-Provider Retry Behavior (Routine Reviews)

Each selected role in `pullfrog-routine-reusable.yml` gets one retry on an alternate provider when the primary Pullfrog step fails without returning a result:

| Role | Primary | Retry |
| --- | --- | --- |
| `behavior`, `contracts`, `tests` | `anthropic/claude-sonnet` | `deepseek/deepseek-flash` |
| `compatibility` | `openrouter/gemini-flash` | `anthropic/claude-sonnet` |
| `glm` | `openai-compatible/byok` | `anthropic/claude-sonnet` |
| `lead` | `deepseek/deepseek-flash` | `anthropic/claude-sonnet` |

Retries run on a fresh runner (`fallback_a`, `fallback_b`, `fallback_lead`) against the same frozen packet and read-only tool guard. If a specialist produces no verified report on either attempt, `prepare` assigns its question directly to `lead`.

## Updating the Pinned SHA in Caller Repositories

1. Resolve the target commit SHA on `Pick-Your-AI/.github` `main`:
   ```bash
   gh api repos/Pick-Your-AI/.github/commits/main --jq .sha
   ```
2. Update both the `uses: Pick-Your-AI/.github/.github/workflows/...` `@<FULL_COMMIT_SHA>` ref and `with: controller-ref: <FULL_COMMIT_SHA>` in the caller's `.github/workflows/pullfrog-routine.yml` and `.github/workflows/pullfrog-final.yml`.
3. Remove any leftover `.github/scripts/pullfrog_*.py` files in the caller repository.
4. Confirm the caller repository's Actions allowlist permits `Pick-Your-AI/.github/.github/workflows/*` and the pinned actions used by the reusable workflows.
