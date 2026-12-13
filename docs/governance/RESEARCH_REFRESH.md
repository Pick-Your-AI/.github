# Research refresh procedure definition

Status: procedure definition for review under [#15](https://github.com/Pick-Your-AI/.github/issues/15). Existing accepted domain policy, research evidence and contract requirements remain authoritative. This procedure starts or changes no recurring work, accepts no numerical threshold and assigns no new standing duties.

## Coverage and existing responsibility

The initial scope is research artifacts in the six canonical repositories below, including incomplete notes and withheld proposals. Coverage is not an assertion that each artifact exists, is verified or is ready for publication. Market and research-relevant Cloud Agents artifacts remain proposed extensions requiring the affected owners' decision.

| Repository | Research artifacts covered when present | Existing repository-team routing destination |
| --- | --- | --- |
| [Research](https://github.com/Pick-Your-AI/pick-your-ai-research) | T0–T6 decision notes, catalog/price/compatibility proposals, claim-level sources and provenance | [AI Builder](https://github.com/orgs/Pick-Your-AI/teams/ai-builder) |
| [Sustainability](https://github.com/Pick-Your-AI/pick-your-ai-sustainability) | Opportunity and provider research, program/round eligibility and terms, funding assumptions, source observations | [Funding, Grants & Sustainability](https://github.com/orgs/Pick-Your-AI/teams/funding-grants-sustainability) |
| [Applications](https://github.com/Pick-Your-AI/pick-your-ai-applications) | Application/product/service notes and metadata proposals; scoped capability, availability, price, evidence and rights claims | [AI Applications](https://github.com/orgs/Pick-Your-AI/teams/ai-applications) |
| [Papers](https://github.com/Pick-Your-AI/pick-your-ai-papers) | Scholarly identities and exact revisions, metadata and claim evidence, corrections/retractions, reproduction and rights observations | [AI Papers & Index](https://github.com/orgs/Pick-Your-AI/teams/ai-papers-index) |
| [Catalog Pipeline](https://github.com/Pick-Your-AI/pick-your-ai-catalog-pipeline) | Source-use/acquisition decisions, normalization and provenance records, admission findings, versioned release and consumer handoffs | [Catalog Pipeline](https://github.com/orgs/Pick-Your-AI/teams/catalog-pipeline) |
| [Datasets](https://github.com/Pick-Your-AI/pick-your-ai-datasets) | Dataset/benchmark identity, version, rights and evaluation-integrity notes; metadata manifests, evidence pointers and checksums; never dataset contents | [Datasets & Benchmarks](https://github.com/orgs/Pick-Your-AI/teams/datasets-benchmarks) |

Start with the artifact's existing issue, actual assignees and accepted domain roles; preserve its scope and consumer handoffs. Team names follow the [naming register](../NAMING.md). Stable identities and routing stages remain in the [canonical policy](../../governance/escalation-policy.json): the repository team, Research Maintainers for all six, the repository's specialty lead, applicable parents and the final owner fallback, as already selected in the [routing decision](DECISIONS.md#routing-role-decision). Resolve current recipients through the [escalation guide](ESCALATION.md); preserve vacant, unresolved or unavailable stages. This table does not assign a task to every member or infer accepted duties from access, membership or a team-manager role.

Research [#41](https://github.com/Pick-Your-AI/pick-your-ai-research/issues/41), the repository's evidence/freshness decisions, and tier-owner ADRs remain the sources for artifact-specific policy. These organization-level intervals do not override accepted domain policy or impose a universal expiry on version-pinned evidence.

The accepted [H41-39 current-state/price interface](https://github.com/Pick-Your-AI/pick-your-ai-research/issues/39#issuecomment-6254388872) and [H41-42 retained-history interface](https://github.com/Pick-Your-AI/pick-your-ai-research/issues/42#issuecomment-6254389540) retain their bounded scope. Existing local cadence or monitoring authorization, such as [Sustainability's freshness procedure](https://github.com/Pick-Your-AI/pick-your-ai-sustainability/blob/main/docs/research-freshness.md), remains local; this document neither changes nor verifies its operational status.

## Event-based refresh decisions

Use relevant events, a new current-state use, or an already accepted local cadence to select the affected claims for review. A trigger initiates a scoped evidence check through the existing issue workflow; it is not an automatic publication, schema-state transition or declaration that the old claim is false. Apply the owning repository's evidence, rights, review and validation requirements.

| Event or condition | Current-claim handling | History and consumer handling |
| --- | --- | --- |
| A recommendation or decision needs current price, availability, eligibility, limits or terms | Recheck the applicable source and exact scope before reliance. Missing required current evidence remains unresolved; source access alone is not independent reproduction. | Keep permitted earlier observations with their original dates and pins; record the intended use, actual check and remaining uncertainty. |
| A selected version, offering, region, currency, account/plan, method or other material condition changes | Review affected claims for the new selection; old-scope evidence does not silently transfer. A newer release alone does not invalidate an immutable pin. | Preserve the old revision and explain the changed scope; identify affected consumers in existing issue handoffs. |
| A correction, contradictory result or material finding appears | Recheck claim-level scope and provenance; retain disputed or unknown status until the owning policy resolves it. | Preserve both observations and the deciding evidence; obtain existing owner/consumer review for changed interpretation or compatibility. |
| An explicit applicable validity interval ends, an offer closes or a governing deadline passes | Record ineligibility for that current use. Without eligible replacement evidence, a dependent current quote or decision remains unknown. | Preserve permitted historical results and exact inputs; do not convert unknown cost to zero or invalidate a historical build solely because time passed. |
| Source access fails, is partial, or historical evidence is unavailable | Record the failed attempt separately from the last successful check. Unsupported current eligibility stays unresolved; retrieval failure does not prove falsity, withdrawal or unchanged content. | Retain permitted historical citations and uncertainty; record affected claims/consumers and escalate critical unavailable evidence through the existing route. |
| An actual retraction, withdrawal or rights restriction is established | Record the scoped finding or restricted intended use; distinguish it from retrieval failure. | Preserve citations/correction trails where permitted; review downstream use and historical disclosure rights. Retaining history cannot override restrictions. |
| Time passes without an applicable local threshold or material change | Do not invent expiry for immutable version-pinned facts or apply the illustrative intervals below as accepted policy. Follow any already accepted local cadence. | Keep original dates and versions visible; an administrative review date does not replace source-access or measurement dates. |
| A scoped recheck supports unchanged or refreshed findings | Record the actual source/version/date, result and uncertainty; claim independent verification only with eligible evidence. | Preserve the prior revision, describe changes, run local validation and use normal reviewed handoffs. Runtime/deployment acceptance remains separate. |

## Illustrative intervals requiring separate acceptance

The following intervals remain proposals, not defaults or expiry rules. The event-based procedure above can be used without adopting them. A domain-specific interval, scope extension or changed responsibility requires the applicable owner decision; defining this common procedure does not claim those decisions occurred.

| Artifact | Proposed recheck interval | Event that prompts earlier review |
| --- | --- | --- |
| Current prices, availability and service limits | 30 days | Vendor change, unavailable offer, billing discrepancy |
| Capabilities and version-dependent measurements | 90 days | New evaluated version, changed methodology, contradictory result |
| Papers metadata | 180 days; proposed retraction recheck every 30 days | Retraction, correction, withdrawal |
| Dataset rights, access and availability | 90 days | Licence change, removal, rights dispute |
| Funding opportunities | 14 days and within 7 days before a deadline | Deadline, eligibility or sponsor change |
| Market observations (if coverage is accepted) | 60 days | Launch, acquisition or material correction |

## Perform a refresh

1. Start from the existing issue, decision record and exact artifact version. Preserve assignees, triage and original evidence. Identify the claim being rechecked and its affected consumers.
2. Revisit the primary source using an allowed access route. Record actual source access date, source/version locator, method, conditions, units and uncertainty in the existing research format. Do not replace an original measurement date with a later web access date.
3. Compare claim-level facts. Record unchanged, changed, superseded, withdrawn or unverifiable findings. Keep the prior revision and explain the difference. A failed link is not proof a finding was false; a vendor statement is not an independent reproduction.
4. Validate using the owning repository's prescribed commands. Preserve the imported v1 contract; use existing fields according to [the contract mapping](https://github.com/Pick-Your-AI/pick-your-ai-research/blob/main/docs/CONTRACT_MAPPING.md). New fields or units require the [#40](https://github.com/Pick-Your-AI/pick-your-ai-research/issues/40) versioning/owner process. Incomplete findings remain notes, not invented schema values.
5. Request affected owner/consumer review for changed interpretation, compatibility, rights or downstream use. Publish a scoped PR with source links and a clear description of remaining uncertainty. Notify consumers through their existing issue handoffs; this does not authorize deployment or a production catalog update.

## Failures and stale evidence

Record the last successful verification and the failed attempt separately. Preserve historical artifacts and rights restrictions. Flag current-state claims for review when their accepted domain threshold or a material event warrants it. Do not automatically delete old research, fabricate replacement measurements, convert unknown compatibility to pass, or relabel a vendor claim as independently reproduced.

For a retraction, rights concern, conflicting measurement or unavailable critical source, record the affected claim and consumers promptly, retain the historical citation, and follow [escalation](ESCALATION.md). For a confirmed retraction, record the escalation disposition with the finding. Preserve uncertainty at every level. Do not silently route straight to the organization owner or publish restricted evidence.

Schema checks establish shape and references, not source truth, freshness, rights, scientific validity or runtime acceptance. Repeating research does not prove its correctness.

## Synthetic acceptance walkthrough

Rehearse the procedure offline in two synthetic local issue fixtures. Keep source checks and escalation in `fixture:issue/papers`. Keep the citation, recommendation and simulated handoff in `fixture:issue/research`. The Papers source at `fixture:paper/v1` reports claim `C1` for a specific configuration. The Research brief at `fixture:brief/r1` cites `C1` in its history and proposes using it in a current recommendation. The scenario permits retention of citation and status metadata.

| Fixture event (UTC) | Expected record and decision |
| --- | --- |
| 2026-01-10T12:00:00Z. The primary source is available. The paper dates its observation to 2026-01-08. | Record the exact source and claim, original observation date, and successful source check. Attribute `C1` to the paper under its stated conditions. Preserve the brief's citation as part of its revision history. |
| 2026-01-20T12:00:00Z. The proposed recommendation prompts a new check. The source cannot be retrieved. | Record the retrieval failure and its time alongside the January 10 successful check and the January 8 observation. Keep the permitted version-pinned citation. Record current use as unresolved and withhold the recommendation pending eligible evidence. |
| 2026-01-21T12:00:00Z. A publisher notice at `fixture:notice/r1` confirms retraction of the cited paper revision and covers `C1`. | Record the notice, check time, affected revision and claim in the Papers fixture. Simulate the [escalation route](ESCALATION.md) and record its disposition there, including the stage reached and its outcome. Withdraw `C1` as support for the current recommendation. Retain the permitted citation, original timestamps and correction trail, and flag the historical citation with the retraction. Record the affected brief and the simulated handoff requesting reconsideration in the Research fixture. |

Walk through the events in order using the two local issue fixtures for every record. The walkthrough passes when the fixtures preserve the original dates and source pin, distinguish the failed attempt from the verified retraction, record the escalation disposition for the confirmed retraction, and trace the withdrawal of current support to the affected consumer. If the notice's scope cannot be established, keep current use unresolved and record the simulated escalation of the scope question in the Papers fixture.

## Review and activation boundaries

Apply the repositories' current independent review requirements and checks. The [#14](https://github.com/Pick-Your-AI/.github/issues/14) scope decision covers all changes in the six research-family repositories. [Changes to review enforcement](DECISIONS.md#permission-and-review-proposal-boundary) require separate approval.

Issue #15 asks for a procedure definition and permits event-based triggers. Delivery and review of this definition are distinct from adopting new domain thresholds or operating a recurring job. A future activation PR must specify credential scope, responsible role acceptance, output destination, triggers/fallback, failure handling and rollback, and include real verification receipts before calling it operational.
