# Issue triage and labels

This guide describes how open issues across `Pick-Your-AI` repositories are triaged and which shared labels record the result. It applies to every repository unless that repository's own contribution guide says otherwise.

The scheme was first applied on 2026-12-15, to 1,212 open issues in 30 repositories. Triage records an assessment. It does not change ownership, access, assignments or accepted decisions; those follow [CONTRIBUTING.md](../CONTRIBUTING.md), the [naming register](NAMING.md) and the [escalation guidance](governance/ESCALATION.md).

## What triage sets on an issue

- **Issue type:** one of the organization's issue types (see [Issue types](#issue-types)). Set it where the issue has none; correct a wrong one as [Fixing a wrong type](#fixing-a-wrong-type) says.
- **One priority label:** `priority:P0` to `priority:P3`.
- **One size label:** `size:S` to `size:XL`.
- **A state label, where one applies:** `status:blocked`, `needs-info`, `stale` or `duplicate`.
- **An existing area label,** where one fits. Triage does not invent area labels.
- **`triaged`:** added last, once the above has been reviewed.

The owner team for an issue comes from the [naming register](NAMING.md) area map. Naming an owner team is a routing suggestion, not an assignment or a grant.

## Issue types

The organization has 11 issue types. Use the most specific one that fits.

| Type | Use it for |
| --- | --- |
| `Program` | The root of a large body of work that parents several epics, such as a whole product or campaign |
| `Epic` | A tracker with sub-issues that together deliver one outcome |
| `Feature` | New user-facing capability or a change to how something works |
| `Bug` | Something that is broken or behaves differently from what is documented |
| `Task` | A single piece of work that fits no other type, such as a chore or a setup step |
| `Subtask` | A step under a `Task` or `Feature` that is tracked on its own |
| `Research` | An investigation, study or evaluation whose output is findings, not shipped code |
| `Decision` | A question that needs an owner's or lead's decision before work can go on |
| `Documentation` | Writing or fixing docs, guides or reference material |
| `Security` | A vulnerability, exposure or hardening item. Keep the details as private as the repository's security policy asks |
| `Operations` | Running, deploying, monitoring or maintaining live services and infrastructure |

The first triage pass on 2026-12-15 used only `Bug`, `Feature`, `Task` and `Epic`, and typed docs, research and decision requests as `Task`. Those issues can be moved to the specific type the next time the repository team touches them.

### Fixing a wrong type

Triage may set a type where an issue has none. Where an issue already has a type that looks wrong, triage does not change it. It records the suggested type and the reason in the triage notes and asks the repository's lead team to decide, through the [escalation guidance](governance/ESCALATION.md) where needed. Signs of a wrong type include an `epic` label or sub-issues on an issue typed `Feature`, or a bug report typed `Task`.

When the lead team agrees, a maintainer of that repository changes the type. For a batch, such as a set of epics typed `Feature`, one decision on the batch is enough.

## Shared labels

Labels are created in a repository the first time an issue there needs one, so not every repository has every label. The names below are the standard. The colours are the standard for new labels, and the last column says how many of the 31 repositories checked on 2026-12-16 have the label today.

| Label | Colour | Meaning | Repositories with it |
| --- | --- | --- | --- |
| `priority:P0` | `#b60205` | Production broken, security or data exposure, data loss, or blocks the current release critical path | 5 |
| `priority:P1` | `#d93f0b` | Needed for the current milestone, or blocks several other issues | 16 |
| `priority:P2` | `#fbca04` | Normal planned work | 24 |
| `priority:P3` | `#c5def5` | Backlog, nice to have, or long-horizon research | 28 |
| `size:S` | `#e6f4ea` | Under a day | 29 |
| `size:M` | `#c2e0c6` | A few days | 24 |
| `size:L` | `#8fd19e` | One to two weeks | 20 |
| `size:XL` | `#5bb974` | Several weeks; should be split | 15 |
| `status:blocked` | `#b60205` | Waiting on another issue, a decision, access or an outside party | 27 |
| `needs-info` | `#d876e3` | Missing a reproduction, acceptance criteria or scope; someone must clarify before work starts | 8 |
| `stale` | `#ededed` | No meaningful activity for 30 days or more and no clear owner or plan | 3 |
| `duplicate` | `#cfd3d7` | Repeats another issue; the original is named on the issue | 31 |
| `triaged` | `#0e8a16` | Type, priority, size and owner reviewed | 30 |

### Colours that differ today

- `status:blocked` is `#ededed`, the same colour as `stale`, in android, applications, apple, catalog-pipeline, datasets, sustainability, website, volunteers and `.github`. In android and apple both labels exist, so blocked and stale look the same there. A maintainer of each repository can recolour `status:blocked` to `#b60205`.
- `priority:P3` is `#c2e0c6`, the same colour as `size:M`, in sustainability.

GitHub label colours are repository settings, not brand colours, and are not used in branded material.

### Repository variants

Some repositories already had equivalent labels. Keep them rather than adding a second label with the same meaning:

- `internal-discussion` uses `priority: P0` to `priority: P3` and `status: blocked`, with a space after the colon. Their colours are its own: `priority: P0` `#b91c1c`, `priority: P1` `#f97316`, `priority: P2` `#facc15`, `priority: P3` `#c5def5` and `status: blocked` `#dc2626`.
- `pick-your-ai-asset-discovery` uses `blocked` (`#b60205`).

## Choosing a state

- **Blocked:** name what it waits on (an issue, a decision, a reviewer, access or an outside party) so the blocker can be routed through the [escalation guidance](governance/ESCALATION.md).
- **Needs info:** say what is missing. Ask the author or the repository team.
- **Stale:** re-check before closing. Stale is a prompt to confirm the issue still matters, not a reason to close it.
- **Duplicate:** apply only when the scope genuinely overlaps and the original is named as `repository#number`.
- **Looks finished:** there is no label. When every box is ticked or the work has merged, recommend closing in a comment for a maintainer to act on.

## Priorities already on an issue

A priority label set by a repository team stays unless that team changes it. When triage disagrees, record the disagreement and the reason with the triage notes instead of overwriting the label.

## What triage does not do

- Assign people, close, lock or transfer issues, or post comments on a maintainer's behalf.
- Change assignees, accepted decisions, explicit deferrals or contributor ownership.
- Change memberships, permissions, branch protections or Projects.
- Treat a passing label as evidence that work is done, accepted or live.

## Adding the labels to a repository

A maintainer creates a missing label when an issue first needs it, with the GitHub CLI. Replace `REPOSITORY` and use the name, colour and meaning from the table above:

```sh
gh api repos/Pick-Your-AI/REPOSITORY/labels \
  -f name='priority:P1' -f color='d93f0b' \
  -f description='High: current milestone, or blocks other work'
```

Check the repository's existing labels first and reuse an equivalent one where it exists.
