# Governance implementation disposition

This is partial implementation under [#13](https://github.com/Pick-Your-AI/.github/issues/13), not closure of its child issues.

| Issue | Delivered scope / remaining decision |
| --- | --- |
| [#14](https://github.com/Pick-Your-AI/.github/issues/14) | Owner selected all changes in the six research-family repositories. Enforcement is unchanged. Contributor-role effects and exact ruleset changes require separate approval; preserve checks, PR/history, branch/tag safeguards and local evidence/legal gates. |
| [#15](https://github.com/Pick-Your-AI/.github/issues/15) | Procedure definition with repository/artifact/routing coverage and event-based current-claim/history handling; existing domain policy and assignments remain authoritative. Numerical intervals and optional scope extensions stay proposed; changed domain policy and recurring activation require separate decisions. |
| [#16](https://github.com/Pick-Your-AI/.github/issues/16) | Read-only access/ruleset baseline and proposed alignment analysis. No membership, permissions, bypass or protection changes. Review Leads provisioned access is distinct from pending role acceptance. |
| [#17](https://github.com/Pick-Your-AI/.github/issues/17) | Resolver, governed mapping, safe public directory, failure/freshness behavior, drift checks and entrypoint integrations. Undefined role mappings stay unresolved. Webhook/App installation, recurring activation, live default-branch template flow and deployed refresh receipts remain pending. |
| [#18](https://github.com/Pick-Your-AI/.github/issues/18) | Accepted delegation and interim Project administration retained; broader delegation remains explicitly deferred. Empty specialty teams are not vacancies this PR may fill. |
| [#19](https://github.com/Pick-Your-AI/.github/issues/19) | Existing [PR #20](https://github.com/Pick-Your-AI/.github/pull/20) owns bot filtering. It is separate from routing. No invitation/apply action or issue closure is implied by a proposed fix. |

## Routing role decision

The owner explicitly selected this contact-routing policy on 2026-10-29: **Research Maintainers for the six research-family repositories; repository-team managers elsewhere; specialty lead teams next.** It grants no access and does not imply an individual accepted a task or standing assignment.

The canonical mapping therefore uses Research Maintainers (20198473) at the maintainer stage for Research, Sustainability, Applications, Papers, Catalog Pipeline and Datasets. Other public project repositories use only the repository team's directly observed GitHub team maintainers at that stage. The separate next stage is the corresponding specialty lead team, followed by applicable parent teams and finally CompleteDotTech. This is ordered escalation, not a union that skips stages.

An empty manager/lead stage remains explicitly vacant; owner placeholders are excluded until the final stage. `.github` remains the owner-controlled exception. Education's routing policy does not authorize creating its first branch. Existing permission mismatches remain read-only findings under #16.

## Lead maintainer appointments

On 2026-12-06, Luke Cline (`@luke-cline` on GitHub) volunteered and requested to serve as a lead maintainer for Android and Cloud Agents. Pick Your AI appointed Luke Cline to both roles and confirmed, as observed on 2026-12-06, that Luke Cline is an active member of both lead maintainer teams. This entry changes no team, membership, team-manager role, grant or protection. [Android lead maintainers](https://github.com/orgs/Pick-Your-AI/teams/lead-maintainers-android) · [Cloud Agents lead maintainers](https://github.com/orgs/Pick-Your-AI/teams/lead-maintainers-cloud-agents)

## Prior work

[PR #20](https://github.com/Pick-Your-AI/.github/pull/20) is reused for the bot issue. [PR #21](https://github.com/Pick-Your-AI/.github/pull/21) owns frozen organization charts and is not rewritten; its roster/invitee disclosure requires the owner's review before that separate proposal is accepted. [PR #22](https://github.com/Pick-Your-AI/.github/pull/22) owns the naming register; this change is stacked above it. Repository entrypoint changes are stacked above Research #516, Website #331, Leaderboard #526, Android #761 and Apple #455, preserving their ownership and content. Static naming/charts do not implement live routing.

The dated #13 baseline is historical. The routing collection recorded at 2026-10-30T03:21:19Z included 13 public project repositories plus `.github`; Education was empty, Market had no ruleset, and Cloud Agents had different boundary coverage. These are dated configuration observations, not a perpetual inventory or proof of push/merge behavior. The accepted private Internal Discussion exception remains outside the public audit details.

## Default community-file inheritance

The root `SUPPORT.md`, `.github/ISSUE_TEMPLATE/governance-decision.yml` and `.github/pull_request_template.md` are organization defaults. Merging this PR makes them available to repositories without the corresponding local files; this contributor-facing effect is immediate and is distinct from the inactive resolver refresh automation. The defaults preserve local evidence and security requirements and establish no new private intake route. The PR template asks for the repository's required environment/evidence, rather than imposing a new organization-wide VM requirement.

The following public default-branch file audit was read from GitHub on 2026-10-30. `Local` means the repository has an override; `Default` means the relevant local file/directory was absent and the organization default is expected to apply after this PR merges. This is a file-layout audit, not a claim that GitHub's rendered contributor flow was tested. A local issue-template directory, including a configuration file, overrides the default issue forms.

| Public repository | Support | Issue forms | PR template |
| --- | --- | --- | --- |
| Applications | Default | Default | Default |
| Apple | Local | Local | Local |
| Android | Local | Local | Local |
| Leaderboard | Default | Local | Local |
| Research | Default | Local | Local |
| Cloud Agents | Default | Default | Default |
| Market | Default | Default | Default |
| Papers | Default | Local | Local |
| Sustainability | Default | Default | Default |
| Website | Local | Local | Local |
| Education | Default | Default | Default |
| Knowledge-Base | Default | Default | Default |
| Datasets | Default | Local | Local |
| Catalog Pipeline | Default | Local | Local |
| Volunteers | Default | Default | Default |

The tracked entrypoint PRs add local overrides, so the affected defaults change as those PRs merge. Education now has a default branch; the earlier empty-repository observation is historical and grants no further bootstrap authority. Knowledge-Base and Volunteers were not in the earlier routing collection; they are now recorded under [granted repository registration](#granted-repository-registration). Private repository details remain outside this public audit; default inheritance is not an override of their local security or owner exceptions. Recheck the layout after merges and before claiming rendered contributor-flow acceptance.

## Education bootstrap reconciliation

On 2026-11-17, an authenticated read of the public Education repository's `main` branch returned commit [`2efe6c72bbe24a6b5892715c0c694b6d0e648f2d`](https://github.com/Pick-Your-AI/pick-your-ai-education/commit/2efe6c72bbe24a6b5892715c0c694b6d0e648f2d). This corroborates the completed bootstrap already recorded above; the later organization observation completed at 2026-12-10T16:30:37Z also reports Education as populated. Current guidance and the governed mapping retire the obsolete `unbootstrapped` exception; the repository identity, anchor, accepted routing roles, unresolved management and access expectations remain unchanged.

The earlier [generated directory](../directory/README.md) remains a dated observation and still shows Education as unbootstrapped. It is not regenerated from this single branch read: a complete fresh collection is still required for a new routing snapshot. The same applies to the [current organization chart](../organization/current/README.md): it was generated against the policy revision before this change, so it reports Education as populated but still lists the retired exception, and its recorded policy revision no longer matches the policy until the next owner-dispatched [organization refresh](../ORGANIZATION.md). A policy digest change invalidates old private snapshots until refreshed, and an unexpectedly empty repository still produces drift. This correction changes no Education branch, role, grant, protection or activation setting, and does not authorize future bootstrap operations.

## Permission and review proposal boundary

Before any #14 enforcement change, approve #16's per-repository merge/branch/tag capability definition. Review removal on an entire branch affects PRs from contributors as well as maintainers; do not infer that the scope decision approves new merge rights. Existing required validation and local legal/evidence policy survive an optional peer-review rule. CODEOWNERS changes remain proposals; none is made here.

The live configuration audit is kept privately, with exact repository/ruleset IDs and timestamps. It separates direct/inherited grants, effective permissions and bypass actors. Publication must not expose private rosters or raw access responses. A later owner-approved mutation needs before/after readback and appropriate behavioral evidence; this implementation provides neither that authority nor a claim those mutations occurred.

## Acceptance still required

The routing role definition above is selected. Policy review still owns expected-access discrepancies, accepted cache/research thresholds and automation transport. Public output is limited to team destinations. Production activation needs a narrow read-only credential and real trigger/fallback receipts. The existing membership-writing Early Contributors App is not silently repurposed.

No model verdict substitutes for affected owner decisions, human review, merge, deployment or live acceptance. Keep partial issue references as `Refs`; close nothing on the strength of these artifacts alone.

## Marketing team routing

The organization owner assigned the marketing repository to Marketing and its repository leadership to Lead Maintainers - Marketing; this section and [#43](https://github.com/Pick-Your-AI/.github/pull/43) record that assignment, and merging #43 is its acceptance. Following the [routing role decision](#routing-role-decision), questions go first to Marketing, then to Marketing's own GitHub team maintainers, then to Lead Maintainers - Marketing, then to the parent Organization Maintainers and finally the organization owner. Marketing and Lead Maintainers - Marketing are child teams of Organization Maintainers, so GitHub also gives their members any repository access granted to that parent; this decision grants Organization Maintainers nothing. As on the other non-research repositories, Marketing's team maintainers are already members of Marketing, so the resolver reports that stage as already included; making Maintainers - Marketing the maintainer stage instead would change the routing role decision and needs the owner.

On the marketing repository, the Marketing team has Write and the lead team has Maintain. Maintainers - Marketing also holds Maintain there; the policy records that grant as observed, not as part of this decision. The resolver reads current membership from GitHub. Individual issue assignments remain with their assignees. The repository itself is public, so its policy entry stays `public: true` and the routing directory command can list it. The published organization chart in `docs/organization/current` shows only repositories on the public allowlist in `governance/organization-mapping.json`, and this repository is not on it yet, so the chart will not show this route until the owner approves adding it.

## Granted repository registration

On 2026-12-14 the organization owner directed that every repository which already has team grants gets a published escalation route, built from current GitHub repository and team IDs. This PR is that route; merging it is the owner's acceptance. It applies the existing [routing role decision](#routing-role-decision) to teams that already hold grants. It creates no team, grant, membership, team-manager role or protection, and it does not appoint anyone.

| Repository | Repository team (anchor) | Maintainer stage | Lead stage | Parent teams |
| --- | --- | --- | --- | --- |
| [Voice Builder](https://github.com/Pick-Your-AI/pick-your-ai-voice-builder) | Voice Builder | Voice Builder's team maintainers | Lead Maintainers - Voice Builder | Websites, Organization Maintainers |
| [Schema](https://github.com/Pick-Your-AI/pick-your-ai-schema) | Schema | Schema's team maintainers | Lead Maintainers - Schema | Research, Organization Maintainers |
| [Hardware](https://github.com/Pick-Your-AI/pick-your-ai-hardware) | Hardware | Hardware's team maintainers | Lead Maintainers - Hardware | Hardware & Infrastructure, Research, Organization Maintainers |
| [Data Quality](https://github.com/Pick-Your-AI/pick-your-ai-data-quality) | Data Quality | Data Quality's team maintainers | Lead Maintainers - Data Quality | Research, Organization Maintainers |
| [Universal Asset Discovery](https://github.com/Pick-Your-AI/universal-asset-discovery) | Universal Asset Discovery | its team maintainers | Lead Maintainers - Universal Asset Discovery | Research, Organization Maintainers |
| [Knowledge-Base](https://github.com/Pick-Your-AI/Knowledge-Base) | Organization Maintainers | Organization Maintainers' team maintainers | **Proposed:** Review Leads, pending acceptance | none |
| [Volunteers](https://github.com/Pick-Your-AI/pick-your-ai-volunteers) | Lead Maintainers - Volunteers | its team maintainers | Lead Maintainers - Volunteers | none |
| [Brand Kit](https://github.com/Pick-Your-AI/pick-your-ai-brand-kit) | Lead Maintainers - Marketing | its team maintainers | Lead Maintainers - Marketing | Organization Maintainers |

The final stage is always CompleteDotTech. Each record lists that repository's current team grants as its expected grant baseline. The anchor and lead teams are the accepted baseline. Other grants, such as Review Leads, Early Contributors or the parent teams' Triage, are recorded as observed. The resolver reports any later difference as drift and changes nothing.

- **Schema, Hardware, Data Quality and Universal Asset Discovery** are not among the six research-family repositories, so their maintainer stage is the repository team's own GitHub team maintainers, not Research Maintainers. Research Maintainers keeps its observed Write on the first three.
- **Knowledge-Base** has no contributor team. Its grants go to Organization Maintainers, Review Leads and the specialty lead teams, and its CODEOWNERS gate is Review Leads. The accountable steward is not yet confirmed and Review Leads' role acceptance is still pending under [#16](https://github.com/Pick-Your-AI/.github/issues/16). The lead stage therefore stays **proposed**, so questions reach the owner after Organization Maintainers until a steward accepts. The dictionary review gate is unchanged.
- **Volunteers** and **Brand Kit** each grant a single lead team, which is both repository team and lead stage. Volunteers' local [volunteer-review authority](https://github.com/Pick-Your-AI/pick-your-ai-volunteers/blob/main/docs/review.md) stays separate and inactive. This route covers repository questions only, not volunteer applications. Brand Kit's kit owners remain its CODEOWNERS reviewers. The team-access proposal in [brand-kit #18](https://github.com/Pick-Your-AI/pick-your-ai-brand-kit/issues/18) is a separate owner decision.
- **Private repositories with team grants** are recorded the same way in an access-controlled private policy kept in the organization's private workspace, never in this file. Every record is keyed by stable repository ID, so a renamed repository keeps its route; the resolver accepts the ID or the current name.

New contributors still start in Discord. They request the GitHub organization through the bot and join a team through the bot's team picker, where that team's leads and maintainers vote. This route only says whom to ask. It never invites anyone.

## Interim fallbacks

A role can name an approved `interim_fallback`. The resolver consults it only when the accepted stage selects nobody, either because it is vacant or because the only candidate is the owner placeholder. It keeps the vacancy visible as `primary_disposition`, and its people are not treated as having accepted the vacant role. These fallbacks are accepted:

- **Every maintainer stage that selects the repository team's GitHub team maintainers** falls back to that repository's own lead team. Main Website and Contributor Leaderboard have no direct team maintainer today, so their questions go to Lead Maintainers - Main Website and Lead Maintainers - Contributor Leaderboard, which are already the next stage. The fallback adds nobody to any route; it only stops a vacancy from reading as a dead end.
- **Papers and Datasets** have empty specialty lead teams. Their lead stage falls back to Lead Maintainers - Research, the shared Research lead that already holds Maintain on both repositories. Research Maintainers still covers their maintainer stage. The organization owner assigned this coverage by merging [#74](https://github.com/Pick-Your-AI/.github/pull/74). Lead Maintainers - Research has not yet confirmed that it accepts it; until it does, treat the fallback as an owner-assigned route, not as accepted responsibility.

The empty `Maintainers - *` teams and the empty specialty lead teams are filled only through the Discord team request and lead vote, or a later owner decision under [#18](https://github.com/Pick-Your-AI/.github/issues/18). Do not fill them by direct invitation. When one gains a member, remove its fallback in a reviewed PR.

**Research Maintainers on Research.** The routing stage is usable as it stands. Research Maintainers is a contact and triage stage there, and Research's CODEOWNERS does not name it as a reviewer. Its effective Triage does mean that its approvals do not count toward Research's required review. Changing that grant is the alternative-B row in [ACCESS_ALIGNMENT.md](ACCESS_ALIGNMENT.md) and remains an owner disposition under #16. This record grants nothing.
