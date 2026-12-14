# Escalation and current responsibility

**Branded copies:** [PDF, Word and web page](https://github.com/Pick-Your-AI/Knowledge-Base/tree/main/documents/community/escalation)

Start with the repository team, then the repository maintainer, repository lead maintainer, applicable parent teams, and finally CompleteDotTech. Keep the disposition of every level, including an unfilled or undefined role. Do not skip directly to the owner because an earlier team includes the owner as a placeholder.

The parent stage uses each ancestor team's direct members. Members inherited from unrelated sibling teams are not automatically additional escalation recipients. The repository-team stage still includes relevant descendants of that repository team.

The [policy](../../governance/escalation-policy.json) records stable repository and team identities, accepted mappings, unresolved roles and decision sources. The [naming register](../NAMING.md) controls names. Current GitHub data supplies people, team managers, hierarchy and access. Those observations do not establish accepted individual responsibility. Issue assignees remain the authority for accepted issue ownership.

## Resolve before escalating

Use Python 3.12 and an authenticated GitHub CLI with read access to the relevant organization data. Keep snapshots outside public repositories. These commands read GitHub; they do not change members, permissions, protections or Projects.

```sh
python governance/router.py validate-policy --policy governance/escalation-policy.json
python governance/router.py refresh --policy governance/escalation-policy.json --snapshot /private/path/routing-snapshot.json --status /private/path/routing-status.json
python governance/router.py resolve --policy governance/escalation-policy.json --snapshot /private/path/routing-snapshot.json --status /private/path/routing-status.json --repo Pick-Your-AI/pick-your-ai-research --max-age-seconds 86400
```

The last value is an explicitly selected example tolerance, **not an approved organization threshold**. Refresh before a new escalation. A cached operation without an accepted policy threshold requires the caller to select a tolerance. The proposed one-day value in the policy is inert. A failed refresh preserves the last successful snapshot and its timestamp; consult the failure status as well. Do not describe stale, partial, denied or unavailable information as current.

### Local persistence and recovery

The manual refresh protects the snapshot and status sidecar with the same exclusive
local lock used by event refreshes. Before replacing an existing snapshot, it saves
the original bytes in a `0600` backup inside the `0700` `SNAPSHOT.refresh.lock`
directory. A persistence failure restores the previous bytes and permissions, or
removes the uncommitted snapshot when this was the first refresh, then records the
failed attempt separately from the previous successful verification time.
New failure sidecars identify that retained routing generation through
`snapshot_generation`, containing its completion time and content digest, alongside
`last_success_at`. Cached reads honor a failure for that same generation even when
a backward clock adjustment puts `attempted_at` before its completion time. A
marker for another explicit generation cannot suppress a later successful
snapshot through its attempt time. A failed first refresh records a null generation
because there was no previous snapshot. Malformed explicit references refuse the
read; older sidecars without this field retain conservative timestamp handling
because their `last_success_at` may refer to an overall organization observation.
The reported attempt time is never rewritten to simulate a successful verification.
After acquiring the lock, refresh must establish snapshot absence or read a valid
prior generation before collection begins. If that check cannot be completed, it
returns `refresh_recovery_required`, preserves the existing snapshot and status,
and retains the lock for reconciliation. Unknown prior state is never recorded as
a null generation; null remains reserved for a confirmed absent snapshot. An old
complete status is historical evidence while the retained lock blocks cached reads.
Snapshot and sidecar aliases are resolved before choosing the lock and performing
writes, so a supplied symlink does not change the recovery lock's identity.

On POSIX, every successful `private=True` write leaves mode `0600`, including
unchanged content with a different existing mode. Permission repair uses atomic
replacement and can change the inode and filesystem modification time; it preserves
the requested bytes and never invents a new observation timestamp. Identical
content already at `0600` remains a no-op. Public writes retain their existing
no-op behavior. Transaction rollback restores the exact original permission bits,
including special bits and a read-only or previously broader mode. Other platforms
retain the existing file-mode handling; no platform ACL validation is implied.

If snapshot restoration or the failure-status write cannot be confirmed, the
command returns `refresh_recovery_required` and retains its lock and any original
backup. An interrupt or unexpected exception also retains the pending lock until
recovery is confirmed; interruption still propagates to the caller. Cached
`resolve`, `directory`, and `check` commands acquire the same lock
while reading their snapshot/status pair. An active or retained lock therefore
returns `refresh_busy_or_reconciliation_required` without contact results. Cached
CLI reads need permission to create and remove this local lock; they do not call
GitHub or change membership, permissions, or policy.

Do not expire or blindly delete a retained lock. Stop manual and event invocations
before an authorized operator privately inspects `owner.json`, any
`snapshot-before.json` backup, the snapshot and its sidecar. Reconcile the snapshot
from the retained original (or verify absence after a failed first refresh), retain
its actual prior verification time, and persist a failed-attempt sidecar before
clearing the lock. Keep private recovery material until destination writes and
their directory synchronization have been verified. A later successful refresh
can establish a new verification time. An interruption can also happen after a
complete snapshot/status pair was persisted and its backup removed: verify both
the content digest and completion time before treating that pair as last-good.
Missing backup material alone is not proof of a first refresh or permission to
discard a snapshot. Keep cached reads blocked if the last-good state cannot be
established. These are recovery instructions, not a
claim that a real receiver, persistent store or crash-recovery system has been
activated or tested.

Private resolver output can contain current people. Public directory output contains team destinations and dispositions, never a membership roster or pending invitees. Do not post raw snapshots, credentials, private repository metadata or access audit details.

```sh
python governance/router.py directory --policy governance/escalation-policy.json --snapshot /private/path/routing-snapshot.json --status /private/path/routing-status.json --max-age-seconds 86400
python governance/router.py check --policy governance/escalation-policy.json --snapshot /private/path/routing-snapshot.json --status /private/path/routing-status.json --max-age-seconds 86400
```

`--repo` also accepts the numeric repository ID, or the current name of a repository renamed since its record was written. The record is matched by stable ID, so a rename never orphans a route.

If a stage reports `interim_fallback` or `already_included` with a `primary_disposition`, the stage itself is unfilled. Contact its [approved interim fallback](DECISIONS.md#interim-fallbacks), record the vacancy, and don't treat the fallback's people as having accepted the role. Unfilled teams are filled through the Discord team request and lead vote, never by direct invitation.

Private repositories are routed from an access-controlled private policy in the same format, kept in the organization's private workspace. Pass it as `--policy` with a separate private snapshot. Never copy its records into this public policy or directory.

Use `--path` for a repository-relative path when resolving. An accepted path override can narrow maintainer/lead routing; none is configured initially. A CODEOWNERS entry does not itself authorize an escalation mapping.

## What the three kinds of authority mean

- **Operational responsibility:** an accepted role mapping or explicit issue assignment. Membership, repository Admin and a team-management role are not acceptance of work, deadlines or availability.
- **Team management:** GitHub's team-maintainer role controls membership/settings for that team. The accepted delegations and explicit deferrals remain in [#18](https://github.com/Pick-Your-AI/.github/issues/18).
- **Repository permissions:** observed effective access and configured grants. They do not prove merge eligibility, branch bypass, or acceptance of an operational role. [#16](https://github.com/Pick-Your-AI/.github/issues/16) tracks alignment separately.

The owner [selected the routing-role mapping](DECISIONS.md#routing-role-decision): Research Maintainers in the six research-family repositories, directly observed repository-team managers elsewhere, then specialty lead teams. New undefined roles remain unresolved; no assignment is invented from Admin grants. Sustainability's explicit [#143](https://github.com/Pick-Your-AI/pick-your-ai-sustainability/issues/143) remains a separate mandate. Shared Research Project administration is not repository responsibility. Empty specialty lead teams remain unfilled. Review Leads is a coordination sidecar whose role acceptance is pending; it is not an extra escalation level.

`.github` remains owner-controlled for governance even though a separately authorized Write grant exists. Internal Discussion is an accepted private exception, not an unresolved protection or delegation gap. Its private inventory is excluded from the public policy. Education's [completed bootstrap](DECISIONS.md#education-bootstrap-reconciliation) supersedes the earlier empty-repository observation. The resolver continues to derive repository state from its snapshot and report unexpected empty repositories; historical directories retain their original observation time.

## Policy changes and refresh activation

Change mappings through a reviewed PR with the affected decision owner and links to accepted decisions. A live team rename preserves identity; a removal, changed parent or permission discrepancy requires reconciliation. Neither live lookup nor a model agreement can approve new policy, access or appointments.

The executable collector supports manual read-only refresh. [The refresh workflow example](../../automation/routing-directory.yml.example) is outside GitHub's active workflow directory and has no schedule. [The prepared event adapter and activation procedure](../../automation/ACTIVATION.md) cover authenticated delivery, duplicate suppression and recovery; no organization webhook, GitHub App, dispatch relay or recurring refresh is installed by this PR. Organization membership/team changes cannot be handled merely by naming them in a repository workflow. Activation needs an approved credential/transport, publication destination, threshold, and an actual delivery plus fallback reconciliation receipt.

The new generated directory is separate from [PR #21](https://github.com/Pick-Your-AI/.github/pull/21)'s historical charts. Neither those charts nor [PR #22](https://github.com/Pick-Your-AI/.github/pull/22)'s naming register completes dynamic routing. See [remaining decisions](DECISIONS.md) and [research refresh](RESEARCH_REFRESH.md).
