# Issue triage and labels

This guide describes how open issues across `Pick-Your-AI` repositories are triaged and which shared labels record the result. It applies to every repository unless that repository's own contribution guide says otherwise.

The scheme was first applied on 2026-12-15, to 1,212 open issues in 30 repositories. Triage records an assessment. It does not change ownership, access, assignments or accepted decisions; those follow [CONTRIBUTING.md](../CONTRIBUTING.md), the [naming register](NAMING.md) and the [escalation guidance](governance/ESCALATION.md).

## What triage sets on an issue

- **Issue type:** `Bug`, `Feature`, `Task` or `Epic`. Set only where the issue has none. Docs, research, questions, chores and decision requests are `Task`. Trackers and campaigns with sub-issues are `Epic`.
- **One priority label:** `priority:P0` to `priority:P3`.
- **One size label:** `size:S` to `size:XL`.
- **A state label, where one applies:** `status:blocked`, `needs-info`, `stale` or `duplicate`.
- **An existing area label,** where one fits. Triage does not invent area labels.
- **`triaged`:** added last, once the above has been reviewed.

The owner team for an issue comes from the [naming register](NAMING.md) area map. Naming an owner team is a routing suggestion, not an assignment or a grant.

## Shared labels

| Label | Colour | Meaning |
| --- | --- | --- |
| `priority:P0` | `#b60205` | Production broken, security or data exposure, data loss, or blocks the current release critical path |
| `priority:P1` | `#d93f0b` | Needed for the current milestone, or blocks several other issues |
| `priority:P2` | `#fbca04` | Normal planned work |
| `priority:P3` | `#c5def5` | Backlog, nice to have, or long-horizon research |
| `size:S` | `#e6f4ea` | Under a day |
| `size:M` | `#c2e0c6` | A few days |
| `size:L` | `#8fd19e` | One to two weeks |
| `size:XL` | `#5bb974` | Several weeks; should be split |
| `status:blocked` | `#b60205` | Waiting on another issue, a decision, access or an outside party |
| `needs-info` | `#d876e3` | Missing a reproduction, acceptance criteria or scope; someone must clarify before work starts |
| `stale` | `#ededed` | No meaningful activity for 30 days or more and no clear owner or plan |
| `duplicate` | GitHub default | Repeats another issue; the original is named on the issue |
| `triaged` | `#0e8a16` | Type, priority, size and owner reviewed |

GitHub label colours are repository settings, not brand colours, and are not used in branded material.

### Repository variants

Some repositories already had equivalent labels. Keep them rather than adding a second label with the same meaning:

- `internal-discussion` uses `priority: P0` to `priority: P3` and `status: blocked`, with a space after the colon.
- `pick-your-ai-asset-discovery` uses `blocked`.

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

A maintainer can create a missing label with the GitHub CLI. Replace `REPOSITORY` and repeat for each label from the table above:

```sh
gh api repos/Pick-Your-AI/REPOSITORY/labels \
  -f name='priority:P1' -f color='d93f0b' \
  -f description='High: current milestone, or blocks other work'
```

Check the repository's existing labels first and reuse an equivalent one where it exists.
