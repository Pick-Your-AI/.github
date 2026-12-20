# Organization governance work

Read [CONTRIBUTING.md](CONTRIBUTING.md), the [naming register](docs/NAMING.md), and [escalation guidance](docs/governance/ESCALATION.md) before changing organization policy or shared entrypoints.

Resolve current recipients through `governance/router.py` and the governed `governance/escalation-policy.json` before escalation. Keep private snapshots outside Git. Start with the repository team, then repository maintainer, repository lead maintainer, applicable parents, and finally CompleteDotTech. Report undefined, vacant, inaccessible or stale stages; do not silently skip them or treat the owner's placeholder membership as the first destination.

Preserve issue assignees, accepted decisions, explicit deferrals, contributor ownership and local repository requirements. Team membership, team-management authority, effective access and accepted operational responsibility are different facts. Review Leads is a pending-acceptance coordination role, not a replacement owner.

A new, renamed, archived, transferred or re-scoped repository needs its lifecycle record updated by immutable ID: see [docs/governance/REPOSITORY_LIFECYCLE.md](docs/governance/REPOSITORY_LIFECYCLE.md). Keep private repository records in the private register, never in this public repository.

Policy/role changes require the applicable owner decision. Do not change memberships, permissions, protections or recurring activation because a resolver observes drift. Keep Internal Discussion's accepted exception private; do not publish membership snapshots or invitees. Education's bootstrap is complete as recorded in [the decision log](docs/governance/DECISIONS.md#education-bootstrap-reconciliation); follow its current repository guidance. Initial bootstrap of an empty repository still requires owner authorization.

Run `python -m unittest discover -s tests -v`, `python governance/router.py validate-policy --policy governance/escalation-policy.json`, `python governance/repository_lifecycle.py validate`, and `git diff --check`. When reviewing committed work, also run `git diff --check <base>...HEAD`; a clean checkout alone checks no patch. A passing fixture test does not prove source truth, human acceptance, active automation or live GitHub enforcement. Record fresh-VM evidence and checks not run. Do not merge under an implementation-only request.

See [current organization operation and mapping](docs/ORGANIZATION.md) for the shared directory, refresh status, unresolved responsibility and proposed mapping changes. Published artifact observations and latest refresh checks are separate timestamps.

## Brand and styling

Pick Your AI's look is defined once, in the [brand kit](https://github.com/Pick-Your-AI/pick-your-ai-brand-kit). Follow it instead of inventing styles:

- **Colours:** use the kit's design tokens (`--color-*` from a vendored `tokens/tokens.css` that keeps its version header). Never add a colour that is not in the [palette](https://github.com/Pick-Your-AI/pick-your-ai-brand-kit/blob/main/colours.md); for a tint, `color-mix()` a token.
- **Type:** Space Grotesk, DM Sans and IBM Plex Mono through `--font-display`, `--font-body` and `--font-mono`, self-hosted. No Google Fonts or other font CDNs.
- **Logo and name:** copy logo files from the kit's [`logo/`](https://github.com/Pick-Your-AI/pick-your-ai-brand-kit/tree/main/logo) unchanged; never redraw, recolour or regenerate them. Write the name **Pick Your AI**, not "PickYour.AI" or "PickYourAI".
- **Accessibility:** light and dark themes, WCAG 2.2 AA contrast in both, a visible focus ring, and never colour alone for status.
- **Images:** follow the kit's [imagery rules](https://github.com/Pick-Your-AI/pick-your-ai-brand-kit/blob/main/imagery.md) and record provenance for every generated image.
- **Changes:** a new colour, font or logo variant starts as a Decision issue in the brand kit repository, not as a local edit. The `brand-check` CI job reports drift.
