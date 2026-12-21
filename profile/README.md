<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/banner-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="../assets/banner-light.svg">
    <img src="../assets/banner-light.svg" alt="Pick Your AI — Build a compatible AI stack, part by part. Illustrated model chip, GPU, database, tool block and guardrail shield in a modular tray." width="1600">
  </picture>
</p>

<p align="center">
  <a href="https://pickyour.ai"><img src="https://img.shields.io/badge/Try_the_preview-0f766e?style=for-the-badge" alt="Try the preview"></a>
  <a href="https://github.com/orgs/Pick-Your-AI/projects/1"><img src="https://img.shields.io/badge/Research_board-115e59?style=for-the-badge" alt="Research board"></a>
  <a href="https://github.com/Pick-Your-AI/pick-your-ai-research/blob/main/CONTRIBUTING.md"><img src="https://img.shields.io/badge/Contribute-115e59?style=for-the-badge" alt="Contribute"></a>
  <a href="https://github.com/Pick-Your-AI/pick-your-ai-brand-kit"><img src="https://img.shields.io/badge/Brand_kit-115e59?style=for-the-badge" alt="Brand kit"></a>
</p>

<p align="center">
  <a href="https://github.com/Pick-Your-AI/pick-your-ai-website">Application</a> ·
  <a href="https://github.com/Pick-Your-AI/pick-your-ai-research">Research</a> ·
  <a href="https://github.com/Pick-Your-AI/pick-your-ai-android">Android</a> ·
  <a href="https://github.com/Pick-Your-AI/pick-your-ai-apple">Apple/iOS</a> ·
  <a href="https://github.com/Pick-Your-AI/pick-your-ai-leaderboard">Leaderboard plan</a> ·
  <a href="#where-the-work-happens">All repositories</a> ·
  <a href="#project-boards">Project boards</a> ·
  <a href="https://github.com/Pick-Your-AI/pick-your-ai-website/blob/main/LICENSE">MIT licence</a>
</p>

> [!NOTE]
> **Preview status.** The application is available as a preview. Its components, prices, and compatibility results use synthetic demonstration data. The real component catalog is still being researched; preview results are not validated recommendations or current vendor quotes.

## Get involved

Pick Your AI is a volunteer project that is being set up as a non-profit; its legal status is unverified. This volunteer program does not establish incorporation, tax exemption or tax-deductible donation eligibility. Volunteers can start at the [volunteer hub](https://github.com/Pick-Your-AI/pick-your-ai-volunteers); recruiting capacity is not yet confirmed, and an application does not grant repository access. New contributors start in the [Discord server](https://discord.gg/pick-your-ai), where they request the GitHub organization through the bot and join a team through the bot's team picker, where that team's leads and maintainers vote. Continue using the contribution paths below.

<table>
<tr>
<td width="33%" valign="top">
<h3>Research</h3>
<ol>
<li>Read the <a href="https://github.com/Pick-Your-AI/pick-your-ai-research/blob/main/CONTRIBUTING.md">contribution guide</a></li>
<li>Choose an existing issue on the <a href="https://github.com/orgs/Pick-Your-AI/projects/1">research board</a></li>
<li>Follow the <a href="https://github.com/Pick-Your-AI/pick-your-ai-research/blob/main/docs/RESEARCH_WORKFLOW.md">submission workflow</a></li>
</ol>
<sub>Preserve the issue's deliverable path and coordinate with its live assignees. Keep incomplete findings in notes; never invent facts to fill a schema.</sub>
</td>
<td width="33%" valign="top">
<h3>Application</h3>
<ol>
<li>Read the <a href="https://github.com/Pick-Your-AI/pick-your-ai-website/blob/main/CONTRIBUTING.md">application contribution guide</a></li>
<li>Link implementation work to its research counterpart</li>
<li>Propose contract changes in <a href="https://github.com/Pick-Your-AI/pick-your-ai-research/issues/40">research issue #40</a></li>
</ol>
</td>
<td width="33%" valign="top">
<h3>Recognition</h3>
<ol>
<li>Start with the <a href="https://github.com/orgs/Pick-Your-AI/projects/6">leaderboard delivery project</a></li>
<li>Read the <a href="https://github.com/Pick-Your-AI/pick-your-ai-leaderboard">repository guidance</a></li>
</ol>
<sub>Contributions remain in their owning repositories; leaderboard work links to that evidence.</sub>
</td>
</tr>
</table>

Everyone follows our [Code of Conduct](https://github.com/Pick-Your-AI/.github/blob/main/CODE_OF_CONDUCT.md). Report security concerns privately through the affected repository's security policy; the research repository's [security policy](https://github.com/Pick-Your-AI/pick-your-ai-research/blob/main/SECURITY.md) describes its process. Do not post credentials, personal data, or vulnerability details in public issues.

### Official project links

[Website](https://pickyour.ai/) · [LinkedIn](https://www.linkedin.com/company/pick-your-ai/) · [Instagram](https://www.instagram.com/pickyour.ai/) · [YouTube](https://www.youtube.com/@Pick-Your-AI) · [X](https://x.com/Pick_Your_AI) · [Threads](https://www.threads.com/@pickyour.ai) · [Discord](https://discord.gg/pick-your-ai) · [Bluesky](https://bsky.app/profile/did:plc:q7yjj25tgcuvdktsqi6ectpo) · [Hugging Face](https://huggingface.co/Pick-Your-AI) · [Reddit](https://www.reddit.com/r/PickYourAI/)

## What is Pick Your AI?

Pick Your AI is a web-based builder for assembling a complete AI solution, like a PC build. Start with a workload and deployment mode, then choose models, infrastructure, and optional capabilities. The goal is to help people understand compatibility, costs, and tradeoffs, with evidence behind each recommendation.

The idea is inspired by [PCPartPicker](https://pcpartpicker.com/list/), which serves as a functional reference; Pick Your AI is independent of PCPartPicker and develops its own brand, interface, and code.

## The problem

Model licences, context limits, GPU memory, inference-engine support, hosting availability, retrieval, tool permissions and pricing constrain each other. A model may not fit a GPU; an engine may not support a format; a hosting region may not offer the hardware. We aim to make these relationships and their evidence easier to inspect.

## Seven tiers

The configurator is intended to guide users through seven tiers. T3 to T5 are optional and can be left out entirely.

| | Tier | Focus |
| --- | --- | --- |
| <img src="../assets/tiers/t0.png" width="48" height="48" alt="Configuration sliders and dial"> | **T0** Configuration | Workload / use case and deployment mode (API, managed, self-hosted, hybrid) |
| <img src="../assets/tiers/t1.png" width="48" height="48" alt="Model chip"> | **T1** Model Selection | Provider, model, context window |
| <img src="../assets/tiers/t2.png" width="48" height="48" alt="GPU card"> | **T2** Infrastructure | Hosting, GPU / compute, inference engine |
| <img src="../assets/tiers/t3.png" width="48" height="48" alt="Outlined database and document"> | **T3** Knowledge & Retrieval *(optional)* | Knowledge base, embeddings, vector database, RAG |
| <img src="../assets/tiers/t4.png" width="48" height="48" alt="Outlined connected plug-in blocks"> | **T4** Agents & Integrations *(optional)* | Agent framework, tools and APIs, MCP servers, memory |
| <img src="../assets/tiers/t5.png" width="48" height="48" alt="Outlined gear and dataset stack"> | **T5** Training & Fine-Tuning *(optional)* | Training framework, compute, dataset, fine-tuned model |
| <img src="../assets/tiers/t6.png" width="48" height="48" alt="Guardrail shield with a pulse line"> | **T6** Deployment & Operations | Guardrails, evaluation, deployment, monitoring, cost estimate |

Tiers constrain each other in both directions: models affect GPU requirements, and GPU availability limits model choices. The intended compatibility system re-checks affected selections when a component changes, and never treats unknown compatibility as compatible.

## Where the work happens

All 25 public repositories, grouped by what they hold. Each repository's own README and contribution guide is authoritative for its workflow and required checks. Every repository takes its name, logo, colours and type from the [brand kit](https://github.com/Pick-Your-AI/pick-your-ai-brand-kit).

### Product and clients

| Repository | What it holds | Board |
| --- | --- | --- |
| [pick-your-ai-website](https://github.com/Pick-Your-AI/pick-your-ai-website) | The pickyour.ai builder: application, interface, tests and data integration, in a preview using synthetic data | [#3](https://github.com/orgs/Pick-Your-AI/projects/3) |
| [pick-your-ai-android](https://github.com/Pick-Your-AI/pick-your-ai-android) | Android planning client | [#4](https://github.com/orgs/Pick-Your-AI/projects/4) |
| [pick-your-ai-apple](https://github.com/Pick-Your-AI/pick-your-ai-apple) | Apple/iOS planning client | [#5](https://github.com/orgs/Pick-Your-AI/projects/5) |
| [pick-your-ai-voice-builder](https://github.com/Pick-Your-AI/pick-your-ai-voice-builder) | A local, voice-driven build picker comparing apps, APIs, hosted models, rented GPUs and local hardware | |
| [pick-your-ai-leaderboard](https://github.com/Pick-Your-AI/pick-your-ai-leaderboard) | Contributor recognition: leaderboard delivery plan, metric definitions, evidence and governance | [#6](https://github.com/orgs/Pick-Your-AI/projects/6) |

### Catalog and research

| Repository | What it holds | Board |
| --- | --- | --- |
| [pick-your-ai-research](https://github.com/Pick-Your-AI/pick-your-ai-research) | Evidence, decision records, catalog and pricing proposals, and the shared data contracts | [#1](https://github.com/orgs/Pick-Your-AI/projects/1) |
| [pick-your-ai-hardware](https://github.com/Pick-Your-AI/pick-your-ai-hardware) | Hardware catalog: GPUs, accelerators, PC parts and complete systems, with specs, prices and measurements | |
| [pick-your-ai-applications](https://github.com/Pick-Your-AI/pick-your-ai-applications) | Source-linked directory research for end-user and enterprise AI applications, products and services | [#10](https://github.com/orgs/Pick-Your-AI/projects/10) |
| [pick-your-ai-datasets](https://github.com/Pick-Your-AI/pick-your-ai-datasets) | AI datasets and benchmarks: identity, versions, rights, provenance and evaluation integrity | [#11](https://github.com/orgs/Pick-Your-AI/projects/11) |
| [pick-your-ai-papers](https://github.com/Pick-Your-AI/pick-your-ai-papers) | Source-linked AI literature, methods, authors, labs and reproducibility planning | [#9](https://github.com/orgs/Pick-Your-AI/projects/9) |
| [pick-your-ai-cloud-agents](https://github.com/Pick-Your-AI/pick-your-ai-cloud-agents) | Early research on cloud agent platforms, SDKs, runtimes and architecture | [#12](https://github.com/orgs/Pick-Your-AI/projects/12) |
| [pick-your-ai-market-research](https://github.com/Pick-Your-AI/pick-your-ai-market-research) | Competitive intelligence, market validation, customer research and product differentiation | [#2](https://github.com/orgs/Pick-Your-AI/projects/2) |

### Data and infrastructure

| Repository | What it holds | Board |
| --- | --- | --- |
| [pick-your-ai-catalog-pipeline](https://github.com/Pick-Your-AI/pick-your-ai-catalog-pipeline) | Catalog ingestion and publishing: source governance, evidence review and a synthetic bootstrap | [#8](https://github.com/orgs/Pick-Your-AI/projects/8) |
| [pick-your-ai-schema](https://github.com/Pick-Your-AI/pick-your-ai-schema) | Catalog database schema: Postgres design, migrations and ID decisions | |
| [pick-your-ai-data-quality](https://github.com/Pick-Your-AI/pick-your-ai-data-quality) | Record verification, machine-readable compatibility rules and coverage tracking | |
| [pick-your-ai-asset-discovery](https://github.com/Pick-Your-AI/pick-your-ai-asset-discovery) | Cross-platform hardware, software and compute asset discovery using BOINC, Folding@home, Fleet, osquery and native collectors | |

### Brand and community

| Repository | What it holds | Board |
| --- | --- | --- |
| [pick-your-ai-brand-kit](https://github.com/Pick-Your-AI/pick-your-ai-brand-kit) | Logo, colours, type, voice, shared design tokens and the brand-check CI job | |
| [pick-your-ai-marketing](https://github.com/Pick-Your-AI/pick-your-ai-marketing) | Social media, public relations, content, campaigns, community and events | |
| [pick-your-ai-education](https://github.com/Pick-Your-AI/pick-your-ai-education) | Learning paths, tutorials, workshops and contributor onboarding | [#13](https://github.com/orgs/Pick-Your-AI/projects/13) |
| [pick-your-ai-volunteers](https://github.com/Pick-Your-AI/pick-your-ai-volunteers) | Volunteer directory, public-safe intake, placement review and onboarding | [#14](https://github.com/orgs/Pick-Your-AI/projects/14) |
| [pick-your-ai-sustainability](https://github.com/Pick-Your-AI/pick-your-ai-sustainability) | Funding, grants, donated infrastructure, open-source support and non-profit readiness | [#7](https://github.com/orgs/Pick-Your-AI/projects/7) |
| [pick-your-ai-knowledge-base](https://github.com/Pick-Your-AI/pick-your-ai-knowledge-base) | Proposed documentation structures and shared reference notes | |
| [.github](https://github.com/Pick-Your-AI/.github) | This profile, community defaults, governance routing and the organization chart | |

### Skills and tooling

| Repository | What it holds | Board |
| --- | --- | --- |
| [pick-your-ai-skills-github-showcase](https://github.com/Pick-Your-AI/pick-your-ai-skills-github-showcase) | Fork of [`CompleteTech-Skills/github-showcase-skill`](https://github.com/CompleteTech-Skills/github-showcase-skill) (MIT) for repository banners, cards, icons and README checks | |
| [pick-your-ai-skills-usage-ledger](https://github.com/Pick-Your-AI/pick-your-ai-skills-usage-ledger) | Fork of [`CompleteTech-Skills/ai-usage-ledger-skill`](https://github.com/CompleteTech-Skills/ai-usage-ledger-skill) (MIT) that compiles and prices local AI coding-agent usage into a ledger | |

Application, research and leaderboard work have separate workflows. The application demonstrates selection with synthetic fixtures. Research gathers sourced facts, dated prices and proposed compatibility rules under a versioned shared contract. **Merged research does not automatically become production catalog data.** The brand kit's `logo/mark.svg` and `logo/favicon.svg` are used here unchanged ([v1.0.1](https://github.com/Pick-Your-AI/pick-your-ai-brand-kit/tree/v1.0.1/logo)).

The mobile repositories are early-stage and unreleased. Android has a Kotlin/JVM core and an unsigned debug diagnostic; Apple/iOS has an unsigned SwiftUI app with local drafts. Neither has a signed installable product, production backend or release yet.

### Project boards

All 14 public boards. Each board's README describes its fields and what it does not track.

<p>
  <a href="https://github.com/orgs/Pick-Your-AI/projects/1"><img src="https://img.shields.io/badge/Research-AI_Builder_T0%E2%80%93T6-0f766e?style=for-the-badge&labelColor=042f2e" alt="Project 1, Research: AI Builder, T0 to T6 research workstreams"></a>
  <a href="https://github.com/orgs/Pick-Your-AI/projects/2"><img src="https://img.shields.io/badge/Research-Market_intelligence-0f766e?style=for-the-badge&labelColor=042f2e" alt="Project 2, Research: market and competitive intelligence"></a>
  <a href="https://github.com/orgs/Pick-Your-AI/projects/9"><img src="https://img.shields.io/badge/Research-AI_papers-0f766e?style=for-the-badge&labelColor=042f2e" alt="Project 9, Research: AI papers and index"></a>
  <a href="https://github.com/orgs/Pick-Your-AI/projects/10"><img src="https://img.shields.io/badge/Research-AI_applications-0f766e?style=for-the-badge&labelColor=042f2e" alt="Project 10, Research: AI applications"></a>
  <a href="https://github.com/orgs/Pick-Your-AI/projects/11"><img src="https://img.shields.io/badge/Research-Datasets_%26_benchmarks-0f766e?style=for-the-badge&labelColor=042f2e" alt="Project 11, Research: datasets and benchmarks"></a>
  <a href="https://github.com/orgs/Pick-Your-AI/projects/12"><img src="https://img.shields.io/badge/Research-Cloud_agents-0f766e?style=for-the-badge&labelColor=042f2e" alt="Project 12, Research: cloud agents (organizational shell, backlog not started)"></a>
</p>
<p>
  <a href="https://github.com/orgs/Pick-Your-AI/projects/3"><img src="https://img.shields.io/badge/Development-Website-115e59?style=for-the-badge&labelColor=042f2e" alt="Project 3, Development: main website"></a>
  <a href="https://github.com/orgs/Pick-Your-AI/projects/4"><img src="https://img.shields.io/badge/Development-Android-115e59?style=for-the-badge&labelColor=042f2e" alt="Project 4, Development: Android"></a>
  <a href="https://github.com/orgs/Pick-Your-AI/projects/5"><img src="https://img.shields.io/badge/Development-Apple%2FiOS-115e59?style=for-the-badge&labelColor=042f2e" alt="Project 5, Development: Apple/iOS"></a>
  <a href="https://github.com/orgs/Pick-Your-AI/projects/6"><img src="https://img.shields.io/badge/Development-Contributor_leaderboard-115e59?style=for-the-badge&labelColor=042f2e" alt="Project 6, Development: contributor leaderboard"></a>
  <a href="https://github.com/orgs/Pick-Your-AI/projects/8"><img src="https://img.shields.io/badge/Development-Catalog_pipeline-115e59?style=for-the-badge&labelColor=042f2e" alt="Project 8, Development: catalog pipeline"></a>
</p>
<p>
  <a href="https://github.com/orgs/Pick-Your-AI/projects/7"><img src="https://img.shields.io/badge/Operations-Sustainability-115e59?style=for-the-badge&labelColor=042f2e" alt="Project 7, Operations: funding, grants and sustainability"></a>
  <a href="https://github.com/orgs/Pick-Your-AI/projects/13"><img src="https://img.shields.io/badge/Community-Education-115e59?style=for-the-badge&labelColor=042f2e" alt="Project 13, Community: education"></a>
  <a href="https://github.com/orgs/Pick-Your-AI/projects/14"><img src="https://img.shields.io/badge/Operations-Volunteers-115e59?style=for-the-badge&labelColor=042f2e" alt="Project 14, Operations: volunteer operations"></a>
</p>

## Contributor recognition · Planned

The [contributor leaderboard project](https://github.com/orgs/Pick-Your-AI/projects/6) and its [delivery program](https://github.com/Pick-Your-AI/pick-your-ai-leaderboard/issues/1) plan public, source-linked recognition across pull requests, code changes, reviews, issues, triage, documentation, research, and maintenance. The plan defines **98 metrics, 20 epics, 112 work packages and 474 implementation checklist tasks**. These are planned capabilities, not a deployed leaderboard. Metric availability, historical coverage, and limitations must be visible, and lines of code do not establish contribution quality.

The [leaderboard repository](https://github.com/Pick-Your-AI/pick-your-ai-leaderboard) owns its metric definitions, delivery workflow, and correction process. Existing repository contribution and review rules continue to determine whether work is accepted.

<img src="../assets/divider.svg" width="1200" alt="Teal closing divider with an amber node">

[Current organization directory, routing and refresh status](https://github.com/Pick-Your-AI/.github/blob/main/docs/ORGANIZATION.md) · [Current chart sources and downloads](https://github.com/Pick-Your-AI/.github/tree/main/docs/organization/current).
