# Repository lifecycle register

Every GitHub repository ID in the organization has one lifecycle record. A record says how the repository is routed, tracked and covered by shared processes, or names the pending decision and who must make it. Repository names change; the ID does not, so the ID is the key everywhere.

| Part | Where | Who can read it |
| --- | --- | --- |
| Public register | [`governance/repository-register.json`](../../governance/repository-register.json) | Everyone. Public repositories only. |
| Private register | Outside Git: the `REPOSITORY_REGISTER_PRIVATE` secret in the main-only `organization-collector` environment, and an owner-held copy | Organization owners. Every private or internal repository. |
| Reconciler | [`governance/repository_lifecycle.py`](../../governance/repository_lifecycle.py) | Uses the read-only collector, never writes to GitHub settings |
| Public projection | [`docs/organization/lifecycle/coverage.json`](../organization/lifecycle/coverage.json) | Everyone. Counts and public repositories only. |
| Intake | One issue per repository ID in a private repository chosen by the owners, plus a private ledger | Owners and that repository's readers |

## What a record holds

`id`, current `name` and `aliases` (old names), `visibility`, `purpose`, `upstream` for forks, overall `status` (`accepted`, `exception` or `pending`), and these scopes:

- `escalation`: `policy` (the ID is in [`escalation-policy.json`](../../governance/escalation-policy.json), or, for a record in the private register only, in the owner-held private escalation policy described in [ESCALATION.md](ESCALATION.md)), `exception` (needs a decision reference) or `pending`.
- `public_directory`: `approved` (in [`organization-mapping.json`](../../governance/organization-mapping.json)), `excluded`, `pending` or `not_applicable`. A non-public repository is never in the public directory.
- `tracking`: `project` with Project numbers, `issue_only`, or `pending`.
- `brand`: `check` (`caller`, `exempt`, `pending`) and `release` (`adopter`, `source`, `not_vendor`, `pending`). An adopter must be on the kit's [release list](https://github.com/Pick-Your-AI/pick-your-ai-brand-kit/blob/main/adopters.json): public repositories by name, private ones by ID.
- `vocabulary`: `handback` with its `vocab/<name>.yaml` path in Knowledge Base (current name or a recorded alias), `private_route`, `exempt` or `pending`.
- `pending`: each undecided field needs a decision with a `recipient` and an `opened` date. Validation fails otherwise.

Team roles stay in the escalation policy; this register does not duplicate them, and a team name is never evidence that someone accepted a role.

## What the reconciler checks

On every run it reads all repositories and Project links through the existing collector, then compares each live ID with its record and with the process inventories: the escalation policy, the public mapping, Project links, the brand kit release list, Knowledge Base CODEOWNERS hand-back paths and the vocabulary tracker rows. Finding codes:

- Identity and visibility: `unregistered`, `private_register_unavailable`, `renamed`, `renamed_back`, `public_to_private`, `private_to_public`, `visibility_changed`, `archived`, `not_observed`.
- Escalation and directory: `escalation_missing`, `escalation_register_stale`, `directory_missing`, `directory_unrecorded`.
- Tracking: `project_unlinked`, `project_link_unrecorded`.
- Brand kit release list: `brand_release_missing`, `brand_release_unrecorded`, `brand_release_stale_name`, `brand_release_private_name`.
- Vocabulary hand-back: `handback_owner_missing`, `handback_row_missing`.
- Decisions: `pending_decision`.

Each finding is an `error`, a `warning` or `info`. Only `pending_decision` is `info`: it reports an undecided field and never keeps an intake item open on its own. The projection's `summary.with_errors` counts repositories with at least one error, so a repository with only warnings (for example `project_link_unrecorded`) or info findings is not in that count.

- **Idempotent intake.** Each ID has one intake item, found by a hidden `repository-lifecycle id=` marker. A rename or visibility change updates that item; it never opens a second one. An item closes when no actionable drift remains and reopens if drift returns. When an owner retires a record whose repository is gone, the ID leaves the report entirely; its open item is then closed with a "record retired" resolution instead of staying open. A run without the private register closes nothing this way, because every private record is missing from its report too.
- **Events and polling converge.** A `repository` webhook event (`created`, `deleted`, `archived`, `unarchived`, `edited`, `renamed`, `transferred`, `publicized`, `privatized`) only triggers a full read, so the event and the next periodic scan produce the same item. Duplicate deliveries are suppressed, and a reused delivery ID with different content fails closed. A missed event is caught by the next complete scan.
- **One run at a time.** A run holds `lifecycle.lock` in its state directory, so an event run and a scheduled run never interleave ledger updates. A run that finds the lock fails; an operator removes a lock left by a killed run after checking that no run is active.
- **Intake items are App-authored.** Only issues written by an App (the intake writer) whose body opens with the marker count as items, so a look-alike issue cannot take over an ID. An item that was deleted or transferred out of the intake repository is dropped and recreated on the next run.
- **Failure keeps the last good state.** An incomplete scan or a failed read raises, records a failed status with the last success time, and leaves the last report and projection untouched. A repository is reported `not_observed` only from a complete scan.
- **Private stays private.** The issue intake refuses a destination that is not private. Workflow logs and summaries carry counts only. The public projection lists only repositories that are public now and publicly registered; all others are counted in `summary.withheld`.

## Changing a record

1. Edit the public register, or ask an owner to edit the private register, in the same pull request as the process change it reflects, for example a new Project link, a release-list entry or a hand-back path.
2. Run `python governance/repository_lifecycle.py validate` (add `--private-register FILE` if you hold it) and `python -m unittest discover -s tests -v`.
3. Policy, role, publication and tracking choices still need their usual owner decision. Record the reference in `decision_refs`.

## Activation

The [repository lifecycle workflow](../../.github/workflows/repository-lifecycle.yml) runs hourly and on manual dispatch once an owner sets `REPOSITORY_LIFECYCLE_APPROVED=true`. It reuses the dedicated read-only collector App (`ORG_DIRECTORY_APP_ID` / `ORG_DIRECTORY_APP_KEY`, see [the activation guide](../ORGANIZATION_ACTIVATION.md)). It reads the private register from `REPOSITORY_REGISTER_PRIVATE`. Without that secret, non-public IDs are reported as unclassified. It reads the owner-held private escalation policy from the optional `REPOSITORY_ESCALATION_POLICY_PRIVATE` secret (`--private-policy FILE` locally); without it, a private record with `escalation: "policy"` reports `escalation_missing`. The private policy only satisfies private records; public records must be routed by the public policy. Issue intake also needs an owner-chosen private intake repository (`REPOSITORY_LIFECYCLE_INTAKE_REPOSITORY` secret, never a variable, because the runner prints step environment and action inputs in this public repository's logs; the workflow also masks the repository's short name before using it) and a writer limited to issues there: the intake App (`REPOSITORY_LIFECYCLE_INTAKE_APP_ID` variable, `REPOSITORY_LIFECYCLE_INTAKE_APP_KEY` secret), installed only on that repository, from which each run mints and revokes a short-lived Issues-write token. That token, never the read-only collector token (which has no Issues access), performs every intake read and write; the reconciler refuses to touch the intake without it. That intake is the only durable store of per-repository findings for scheduled runs. Until it is configured, each run warns, reports counts only and keeps nothing; the operator's local run keeps its private ledger. A run fails, keeping the last good state, if a process inventory (release list, hand-back paths) cannot be read, so an outage never closes open findings. A webhook receiver can call `repository_lifecycle.py event`, which verifies `X-Hub-Signature-256` with `PYA_WEBHOOK_SECRET` like [`refresh_trigger.py`](../../automation/refresh_trigger.py). No receiver is deployed.
