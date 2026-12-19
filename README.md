<!-- showcase:banner:start -->
<p align="center">
  <img src="docs/images/banner.png" alt=".github by Pick Your AI" width="100%">
</p>
<!-- showcase:banner:end -->

<!-- showcase:nav:start -->
**Pick Your AI** · [All repositories](https://github.com/Pick-Your-AI) · [Docs](docs/) · [Contributing](CONTRIBUTING.md) · [Security](https://github.com/Pick-Your-AI/.github/blob/main/SECURITY.md)
<!-- showcase:nav:end -->

<div align="center">

# Pick Your AI Organization Files

<!-- showcase:badges:start -->
<!-- showcase:badges:generated sha256=8b04c8878916d89cf3205000a42f68766099a7d7e8fc9ffe0ab278f1a4cef36f replaces=cba44f2c42e846c18ecc3a45f226fc60780532f541913df4bd347aecd5b50dba -->
![Language Python](https://img.shields.io/badge/language-Python-115E59)
![Type GitHub profile](https://img.shields.io/badge/type-GitHub%20profile-0F766E)
![License MIT](https://img.shields.io/badge/license-MIT-115E59)
<!-- showcase:badges:end -->

<!-- showcase:tagline:start -->
**Organization profile, contribution guidance, and shared community health files for Pick Your AI, a PCPartPicker-inspired AI stack builder.**
<!-- showcase:tagline:end -->

</div>

---

## About

This repository maintains the public [Pick Your AI organization profile](https://github.com/Pick-Your-AI), the community health files that repositories in the organization inherit by default, and the read-only governance tooling behind contributor routing, lifecycle reconciliation, and the published organization chart.

| File | Purpose |
| --- | --- |
| [profile/README.md](profile/README.md) | Public organization profile covering all public repositories and Project boards |
| [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) | Community standards, reporting, and enforcement |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Organization-wide access, branch, review and merge rules |
| [SECURITY.md](SECURITY.md) | Default security reporting policy and escalation route |
| [SUPPORT.md](SUPPORT.md) | Default community support routing |
| [docs/NAMING.md](docs/NAMING.md) | Canonical team, repository and Project names |
| [INDEX.md](INDEX.md) | Repository-local vocabulary index pointing to where governance terms are defined |
| [docs/governance/ESCALATION.md](docs/governance/ESCALATION.md) | Governed routing, live lookup and public directory generation |
| [docs/directory/README.md](docs/directory/README.md) | Dated team destinations; rerun the resolver before relying on them |
| [docs/governance/DECISIONS.md](docs/governance/DECISIONS.md) | Selected policy scope, pending decisions and activation boundaries |
| [docs/governance/REPOSITORY_LIFECYCLE.md](docs/governance/REPOSITORY_LIFECYCLE.md) | Immutable-ID repository lifecycle register and read-only reconciliation rules |
| [docs/governance/ISSUE_GRAPH_SOURCES.md](docs/governance/ISSUE_GRAPH_SOURCES.md) | Source boundary and version 1 schema rules for issue-graph declarations |
| [docs/governance/RESEARCH_REFRESH.md](docs/governance/RESEARCH_REFRESH.md) | Proposed evidence refresh procedure and intervals |
| [docs/ORGANIZATION.md](docs/ORGANIZATION.md) | Shared directory, refresh status, unresolved responsibility and proposed mapping changes |

Web application work belongs in [pick-your-ai-website](https://github.com/Pick-Your-AI/pick-your-ai-website). Research, evidence, and shared contracts belong in [pick-your-ai-research](https://github.com/Pick-Your-AI/pick-your-ai-research). The Android and Apple/iOS planning clients live in [pick-your-ai-android](https://github.com/Pick-Your-AI/pick-your-ai-android) and [pick-your-ai-apple](https://github.com/Pick-Your-AI/pick-your-ai-apple), and funding and sustainability work lives in [pick-your-ai-sustainability](https://github.com/Pick-Your-AI/pick-your-ai-sustainability). The [organization profile](profile/README.md#where-the-work-happens) lists all 25 public repositories and all 14 public Project boards. Follow each repository's contribution guide for its workflow and required checks.

Contributor recognition and leaderboard delivery planning belong in [pick-your-ai-leaderboard](https://github.com/Pick-Your-AI/pick-your-ai-leaderboard), with the [delivery project](https://github.com/orgs/Pick-Your-AI/projects/6) and [program](https://github.com/Pick-Your-AI/pick-your-ai-leaderboard/issues/1) tracking the work. The repository and project describe planned capabilities; their creation does not establish a deployed leaderboard. Link to the leaderboard repository for current metric definitions and workflow.

## Files

| Path | What it holds |
| --- | --- |
| [`profile/`](profile/) | Organization profile shown at [github.com/Pick-Your-AI](https://github.com/Pick-Your-AI) |
| [`governance/`](governance/) | Read-only routing resolver (`router.py`), escalation policy (`escalation-policy.json`, [format](governance/POLICY_FORMAT.md)), organization inventory and public chart publisher (`organization.py`), repository lifecycle reconciler (`repository_lifecycle.py` and `repository-register.json`), bounded read-only issue collector (`issue_collection.py`, [docs](governance/ISSUE_COLLECTION.md)), issue-graph declaration schema (`issue-graph.schema.json`), Pullfrog App scope check (`pullfrog_scope.py`), offline ruleset proposal verifier (`review_exception.py`), and the brand-kit fonts and tokens used by the chart |
| [`automation/`](automation/) | Organization refresh helpers: default-branch-only artifact PR publisher, public-safe run receipts, Discord area mapping, and a prepared but inactive webhook refresh adapter ([ACTIVATION.md](automation/ACTIVATION.md)) |
| [`docs/`](docs/) | Naming register, governance records, generated routing directory, [current organization chart](docs/organization/current/README.md), and public lifecycle coverage projection (`docs/organization/lifecycle/coverage.json`) |
| [`proposals/`](proposals/) | Bundled ruleset proposals checked offline by `governance/review_exception.py` |
| [`assets/`](assets/) | Profile hero illustrations, SVG banners, tier icons, legacy repository social-preview cards, organization avatar, brand-kit logo copies and the image [provenance record](assets/PROMPTS.md) |
| [`tests/`](tests/) | Offline Python and Node unit tests for routing, organization publishing, lifecycle reconciliation, bounded issue collection, refresh triggers, Pullfrog scope, review exceptions and security-policy links |
| [`.github/`](.github/) | Workflows, governance-decision issue form, pull request template, showcase overrides and CODEOWNERS |

### Workflows

| Workflow | Trigger | What it does |
| --- | --- | --- |
| `brand-check` | Pull request, push to `main` | Runs the brand kit's reusable check in `warn` mode (kit decision 0005) |
| `Governance checks` | Pull request touching `governance/`, `tests/`, `automation/`, `proposals/`, `docs/directory/`, `docs/organization/`, or workflow files; manual | Runs Node and Python unit tests, validates `governance/escalation-policy.json` and the repository lifecycle register, and checks patch whitespace with `git diff --check` |
| `Organization refresh` | Manual (`workflow_dispatch`, gated on `main` and `vars.ORG_DIRECTORY_ACTIVATION_APPROVED`) | Reconciles the published organization model and chart through a reviewed pull request from a `contrib/` branch |
| `Repository lifecycle reconciliation` | Hourly schedule (`17 * * * *`), manual (`workflow_dispatch`, gated on `main` and `vars.REPOSITORY_LIFECYCLE_APPROVED`) | Reconciles every live repository ID against the public and private lifecycle registers and opens or updates bounded private intake issues |
| `Early Contributors` | Daily dry run (`13:17 UTC`), manual | Opens or updates one issue listing proposed Early Contributors team members; nobody is invited unless a maintainer runs it manually with `apply = true` |
| `Early Contributors checks` | Push, pull request | Runs offline regression tests for the Early Contributors workflow |
| `Pullfrog` | Manual (`workflow_dispatch`) | Runs the pinned Pullfrog review action |

## Notes

### Local verification

```bash
python -m pip install -r tests/requirements.txt
node --test tests/collector_token.test.mjs
python -m unittest discover -s tests -v
python governance/router.py validate-policy --policy governance/escalation-policy.json
python governance/repository_lifecycle.py validate
git diff --check
```

When reviewing committed work, also run `git diff --check <base>...HEAD`. A passing fixture test does not prove source truth, human acceptance, active automation or live GitHub enforcement ([AGENTS.md](AGENTS.md)).

### Updating these files

Submit changes through a branch and pull request against `main`. Contributor branches use the `contrib/` prefix, which the repository branch ruleset reserves for contributors. Check Markdown rendering and link destinations, and verify product-status claims against the current application and research documentation. Keep the preview's synthetic-data disclosure visible. Link to repository guidance instead of duplicating changing ownership, Project fields, or validation commands here.

The Code of Conduct can serve as a default for organization repositories without their own copy. Changes to it affect shared community guidance and should be reviewed with that scope in mind.

### Assets

[`assets/`](assets/) contains the light and dark hero illustrations, editable SVG banners, seven transparent tier icons, six legacy repository social-preview cards with half-size WebP thumbnails (`repo-cards/thumbs/`), a 500×500 organization avatar rendered from the favicon (`avatar-500.png`, full-bleed teal so it crops cleanly), the brand kit's `favicon.svg` and `mark.svg` copied unchanged, and the kit's divider. These are illustrations, not screenshots or evidence of product capabilities. [`assets/PROMPTS.md`](assets/PROMPTS.md) records the exact generation prompts, tool/model disclosure, date and selected variants. [`assets/build_assets.py`](assets/build_assets.py) resizes the generated sources and composes real text with Pillow; it uses Windows Segoe UI fonts for the social cards and pngquant for PNG optimization. The banners embed compact WebP versions of the matching heroes and place the kit's `mark.svg`. [`assets/review/`](assets/review/) holds verification evidence and clearly labelled before/after profile screenshots. The README banner [`docs/images/banner.png`](docs/images/banner.png) is rendered deterministically by the showcase toolchain (inputs and output checksum in [`docs/images/.showcase.json`](docs/images/.showcase.json) and recorded in [`assets/PROMPTS.md`](assets/PROMPTS.md)); it is not an image-model generation.

Colours, type and the mark come from the [Pick Your AI brand kit](https://github.com/Pick-Your-AI/pick-your-ai-brand-kit) (see `AGENTS.md`). These assets use its brand colours: brand teal `#0f766e` with the teal scale (`#f0fdfa` to `#042f2e`) for illustrations, and signature amber `#fbbf24` only as the logo dot or one small accent ([decision 0001](https://github.com/Pick-Your-AI/pick-your-ai-brand-kit/blob/main/decisions/0001-palette.md)). New text uses the kit's fonts (Space Grotesk, DM Sans, IBM Plex Mono); the legacy profile banners and cards are still set in Segoe UI / system sans, and replacing those remaining raster assets is tracked in [#54](https://github.com/Pick-Your-AI/.github/issues/54). The mark is the kit's logo file, unchanged since [v1.0.0](https://github.com/Pick-Your-AI/pick-your-ai-brand-kit/tree/v1.0.0/logo) and identical at [v1.0.1](https://github.com/Pick-Your-AI/pick-your-ai-brand-kit/tree/v1.0.1/logo): `favicon.svg` and `mark.svg` are copies whose SHA-256 matches `logo/checksums.txt`. Copy them unchanged and never regenerate the mark with an image model. The remaining differences from the kit's [imagery rules](https://github.com/Pick-Your-AI/pick-your-ai-brand-kit/blob/main/imagery.md) are listed in [#54](https://github.com/Pick-Your-AI/.github/issues/54) and in `assets/PROMPTS.md`.

Maintainer-only follow-ups, outside the files in this repository:

- Upload `assets/avatar-500.png` as the organization avatar in organization settings (GitHub has no API for this).
- Upload repository social-preview images under each repository's **Settings → Social preview**.
- Review the organization website (`https://pickyour.ai`) and description in organization settings. Keep the preview and synthetic-data qualifications in any description.

No avatar, social preview, repository metadata or organization setting is changed by committing these files.

### Organization operation and mapping

See [current organization operation and mapping](docs/ORGANIZATION.md) for the shared directory, refresh status, unresolved responsibility and proposed mapping changes. Published artifact observations and latest refresh checks are separate timestamps.

## License

Code and documentation in this repository are licensed under the [MIT License](LICENSE).
