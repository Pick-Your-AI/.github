# Organization glossary

Draft for [.github#48](https://github.com/Pick-Your-AI/.github/issues/48), based on `.github` main at `65b7e7c` (2026-12-12). These mappings are proposals for Knowledge-Base review; none are freeze requests or accepted organization policy.

| Concept ID | Definition grounded in this repository | Candidate upper class | Source |
| --- | --- | --- | --- |
| `term.org.repository` | A GitHub repository that stores code, documentation, or other project artifacts. Repository name and membership do not by themselves establish responsibility. | `upper.Artifact` | README.md; CONTRIBUTING.md |
| `term.org.team` | A GitHub team used for membership, hierarchy, repository grants or project grouping. Those are separate facts and a team name alone does not establish permission or accepted responsibility. | `upper.Agent` | CONTRIBUTING.md; docs/NAMING.md |
| `term.org.role` | A function held by a person or team in a stated context, such as contributor, maintainer or reviewer. It is distinct from team membership, repository access and accepted operational responsibility. | `upper.Role` | CONTRIBUTING.md |
| `term.org.repository_grant` | A GitHub access grant associating a team or person with a repository and permission level. A documented or proposed mapping does not prove the current effective grant. | `upper.Rule` | CONTRIBUTING.md; docs/ORGANIZATION.md |
| `term.org.display_association` | A reviewed mapping used to display a repository, team or Project in an area. It does not assert operational ownership. | `upper.Claim` | docs/NAMING.md; docs/ORGANIZATION.md |
| `term.org.accepted_responsibility` | An explicitly accepted assignment connecting a Project to responsible team(s), retained separately from names, display grouping, membership and access. The current docs describe this mapping as initially empty. | `upper.Claim` | docs/ORGANIZATION.md |
| `term.org.product_tier` | One of the seven ordered product layers T0–T6. T3–T5 are optional. | `upper.Classification` | [profile/README.md](profile/README.md) |
| `term.org.escalation_stage` | One step in the routing sequence for a repository. Repository team, maintainer and lead precede applicable parent teams and the owner fallback. | `upper.WorkItem` | [docs/governance/ESCALATION.md](docs/governance/ESCALATION.md) |
| `term.org.team_management_role` | GitHub role that permits managing a specific team’s membership and settings. | `upper.Role` | [CONTRIBUTING.md](CONTRIBUTING.md) |
| `term.org.policy_role_state` | Input value recording whether a routing role assignment is accepted, proposed, unresolved or an exception. | `upper.Status` | [governance/POLICY_FORMAT.md](governance/POLICY_FORMAT.md) |
| `term.org.routing_disposition` | Resolver output describing the outcome at an escalation stage, such as resolved, vacant or already included. | `upper.Status` | [governance/router.py](governance/router.py) |
| `term.org.snapshot_freshness` | Status of a routing observation evaluated at read time using its source, age threshold and recorded refresh outcome. | `upper.Status` | [governance/router.py](governance/router.py) |
| `term.context.window_tokens` | The maximum number of tokens (prompt plus generated output) a model release accepts in a single request, as published by the model provider. | `upper.Measurement` | [profile/README.md](profile/README.md) |
| `term.memory.device_vram_gb` | Dedicated memory on one accelerator device. | `upper.Measurement` | [profile/README.md](profile/README.md) |
| `term.engine.inference_engine` | Software that loads an artifact and serves generation (e.g. llama.cpp, vLLM, MLX). | `upper.Artifact` | [profile/README.md](profile/README.md) |

The profile uses the shared IDs for context window, device memory and inference engine. Upper classes here are proposed mappings. For a model, the receiving dictionary distinguishes a family, a release and a downloadable artifact. The organization profile introduces that product vocabulary; the research contract defines the product fields.

Project names, example hardware, team names, changing contributor counts and historical slugs in the extraction are references to individual entities or observations. Look them up in their cited source. For the complete permitted routing values, use the [policy format](governance/POLICY_FORMAT.md) and the [resolver](governance/router.py).
