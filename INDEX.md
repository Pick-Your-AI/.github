# Index — where this repository's vocabulary lives

Repo-local index for Pick-Your-AI/.github (vocab hand-back issue #47).
This file only lists where terms are already defined; it mints no IDs,
freezes nothing, and changes no meanings. The consolidated hand-back is
`vocab/.github.yaml` in Pick-Your-AI/Knowledge-Base.

| Path | What defines terms here |
| --- | --- |
| `README.md` | Organization profile, contribution guidance, and shared community health files; file-purpose table. |
| `AGENTS.md` | Agent entrypoint: governance vocabulary (escalation stages, owners/leads, Review Leads) and the checks to run. |
| `CONTRIBUTING.md` | Organization-wide access, branch, review and merge rules. |
| `CODE_OF_CONDUCT.md` | Community standards, reporting, and enforcement terms. |
| `SECURITY.md` / `SUPPORT.md` | Security-reporting and support routing vocabulary. |
| `docs/NAMING.md` | Canonical team, repository and Project names (naming register). |
| `docs/ORGANIZATION.md` | Shared directory, refresh status, unresolved responsibility and proposed mapping changes. |
| `docs/ORGANIZATION_ACTIVATION.md` / `docs/ORGANIZATION_ACCEPTANCE.md` | Organization activation and acceptance criteria. |
| `docs/governance/ESCALATION.md` | Governed routing and escalation guidance (stages, recipients). |
| `docs/governance/DECISIONS.md` | Governance disposition log: selected policy scope, pending decisions, activation boundaries. |
| `docs/governance/ACCESS_ALIGNMENT.md` | Access-alignment proposal (owner review, no settings changes). |
| `docs/governance/RESEARCH_REFRESH.md` | Proposed evidence-refresh procedure and intervals. |
| `governance/POLICY_FORMAT.md` | Format for governance policy records. |
| `governance/escalation-policy.json` | Machine-readable escalation policy consumed by `governance/router.py` (validated by `router.py validate-policy`). |
| `governance/router.py` | Resolver for current recipients through the escalation policy. |
| `governance/organization.py` | Organization inventory and public projection (canonical implementation; policy remains in `router.py`). |
| `governance/organization-mapping.json` | Versioned public-entity allowlist and display areas, with owner and decision provenance. |
| `governance/discord-layout.json` | Exported Discord category and channel layout that defines the display areas. |
| `docs/directory/README.md` / `docs/directory/directory.json` | Generated routing directory (dated team destinations; rerun the resolver before relying on it). |
| `docs/organization/current/README.md` | Generated current organization chart (dated observation; rerun the publisher before relying on it). |
| `automation/` (`organization_status.py`, `publish_organization.py`, `refresh_trigger.py`, `discord_areas.py`, `collector_token.mjs`) | Organization status, publishing and refresh automation. |
| `assets/PROMPTS.md` | Image-generation record for committed illustrations. |
| `profile/README.md` | Public organization profile text. |

Deliberately not done here: no Glossary terms, upper-ontology attachments,
CODEOWNERS changes, freeze list, or `llms.txt` — those are the sibling
issues (#48/#49/#50/#51) and need lead naming/freezing decisions.
