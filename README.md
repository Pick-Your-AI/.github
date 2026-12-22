<!-- showcase:banner:start -->
<p align="center">
  <img src="docs/images/banner.png" alt=".github by Pick Your AI" width="100%">
</p>
<!-- showcase:banner:end -->

<!-- showcase:nav:start -->
**Pick Your AI** · [All repositories](https://github.com/Pick-Your-AI) · [Contributing](CONTRIBUTING.md) · [Security](https://github.com/Pick-Your-AI/.github/blob/main/SECURITY.md)
<!-- showcase:nav:end -->

<div align="center">

# Pick Your AI organization files

<!-- showcase:badges:start -->
![Language Python](https://img.shields.io/badge/language-Python-115E59)
<!-- showcase:badges:end -->

<!-- showcase:tagline:start -->
**Organization profile, contribution guidance, and shared community health files for Pick Your AI, a PCPartPicker-inspired AI stack builder.**
<!-- showcase:tagline:end -->

</div>

---

## About

This repository maintains the public [Pick Your AI organization profile](https://github.com/Pick-Your-AI) and shared community guidance.

| File | Purpose |
| --- | --- |
| [profile/README.md](profile/README.md) | Public organization profile |
| [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) | Community standards, reporting, and enforcement |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Organization-wide access, branch, review and merge rules |
| [docs/NAMING.md](docs/NAMING.md) | Canonical team, repository and Project names |
| [Escalation guidance](docs/governance/ESCALATION.md) | Governed routing, live lookup and public directory generation |
| [Generated routing directory](docs/directory/README.md) | Dated team destinations; rerun the resolver before relying on them |
| [Governance disposition](docs/governance/DECISIONS.md) | Selected policy scope, pending decisions and activation boundaries |
| [Research refresh proposal](docs/governance/RESEARCH_REFRESH.md) | Proposed evidence refresh procedure and intervals |

Web application work belongs in [pick-your-ai-website](https://github.com/Pick-Your-AI/pick-your-ai-website). Research, evidence, and shared contracts belong in [pick-your-ai-research](https://github.com/Pick-Your-AI/pick-your-ai-research). The Android and Apple/iOS planning clients live in [pick-your-ai-android](https://github.com/Pick-Your-AI/pick-your-ai-android) and [pick-your-ai-apple](https://github.com/Pick-Your-AI/pick-your-ai-apple), and funding and sustainability work lives in [pick-your-ai-sustainability](https://github.com/Pick-Your-AI/pick-your-ai-sustainability). Follow each repository's contribution guide for its workflow and required checks.

Contributor recognition and leaderboard delivery planning belong in [pick-your-ai-leaderboard](https://github.com/Pick-Your-AI/pick-your-ai-leaderboard), with the [delivery project](https://github.com/orgs/Pick-Your-AI/projects/6) and [program](https://github.com/Pick-Your-AI/pick-your-ai-leaderboard/issues/1) tracking the work. The repository and project describe planned capabilities; their creation does not establish a deployed leaderboard. Link to the leaderboard repository for current metric definitions and workflow.

## Files

| File | Purpose |
|---|---|
| `profile/README.md` | Organization profile shown at github.com/Pick-Your-AI |

## Notes

### Updating these files

Submit changes through a branch and pull request against main. Check Markdown rendering and link destinations, and verify product-status claims against the current application and research documentation. Keep the preview's synthetic-data disclosure visible. Link to repository guidance instead of duplicating changing ownership, Project fields, or validation commands here.

The Code of Conduct can serve as a default for organization repositories without their own copy. Changes to it affect shared community guidance and should be reviewed with that scope in mind.

### Assets

[`assets/`](assets/) contains the light and dark hero illustrations, editable SVG banners, seven transparent tier icons, six repository social-preview cards with half-size WebP thumbnails for the profile grid (`repo-cards/thumbs/`), a 500×500 organization avatar made from the kit's `mark-1024.png` (`avatar-500.png`, full-bleed teal so it crops cleanly), the brand kit's `favicon.svg` and `mark.svg` copied unchanged, and a hand-built divider. These are illustrations, not screenshots or evidence of product capabilities. [`assets/PROMPTS.md`](assets/PROMPTS.md) records the exact generation prompts, tool/model disclosure, date and selected variants. [`assets/build_assets.py`](assets/build_assets.py) resizes the original generations, and [`assets/recolour_assets.py`](assets/recolour_assets.py) then maps them onto the [brand kit](https://github.com/Pick-Your-AI/pick-your-ai-brand-kit)'s palette and sets the text in the kit's Space Grotesk and DM Sans. The banners embed compact WebP versions of the matching heroes and place the kit's horizontal lockup unchanged. [`assets/review/`](assets/review/) holds verification evidence and clearly labelled before/after profile screenshots.

Colours, type and the mark come from the [Pick Your AI brand kit](https://github.com/Pick-Your-AI/pick-your-ai-brand-kit) (see `AGENTS.md`). These assets use its brand colours: brand teal `#0f766e` with the teal scale (`#f0fdfa` to `#042f2e`) for illustrations, and signature amber `#fbbf24` only as the logo dot or one small accent ([decision 0001](https://github.com/Pick-Your-AI/pick-your-ai-brand-kit/blob/main/decisions/0001-palette.md)). New text uses the kit's fonts (Space Grotesk, DM Sans, IBM Plex Mono); the current banners and cards are still set in Segoe UI / system sans, and moving them to the kit is tracked in [#54](https://github.com/Pick-Your-AI/.github/issues/54). The mark is the kit's logo file at [v1.0.0](https://github.com/Pick-Your-AI/pick-your-ai-brand-kit/tree/v1.0.0/logo): `favicon.svg` and `mark.svg` are copies whose SHA-256 matches `logo/checksums.txt`. Copy them unchanged and never regenerate the mark with an image model. The remaining differences from the kit's [imagery rules](https://github.com/Pick-Your-AI/pick-your-ai-brand-kit/blob/v1.0.0/imagery.md) are listed in [#54](https://github.com/Pick-Your-AI/.github/issues/54).

Maintainer-only follow-ups, outside the files in this repository:

- Upload `assets/avatar-500.png` as the organization avatar in organization settings (GitHub has no API for this).
- Upload each matching `assets/repo-cards/*.png` under that repository's **Settings → Social preview** (`github.png` belongs to `.github`).
- Review the organization website (`https://pickyour.ai`) and description in organization settings. Keep the preview and synthetic-data qualifications in any description.

No avatar, social preview, repository metadata or organization setting is changed by committing these files.

See [current organization operation and mapping](docs/ORGANIZATION.md) for the shared directory, refresh status, unresolved responsibility and proposed mapping changes. Published artifact observations and latest refresh checks are separate timestamps.
