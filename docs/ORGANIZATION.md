# Current organization: operation and maintenance

Canonical implementation: `governance/organization.py`. Inputs are deliberately separate:

- `governance/escalation-policy.json`: existing #17 role policy, stable IDs, accepted exceptions, role-selection rules and decision references. No membership lookup changes policy.
- `governance/organization-mapping.json`: versioned public-entity allowlist and display areas, with owner and decision provenance. Area membership is display grouping, not a new operational assignment. The initial 13 Project/area/repository associations come from #22; all responsibility edges come from the existing resolver policy.
- Private `model.json`: observed GitHub entities, direct and inherited membership, managers, grants, Projects and explicit Project/repository links, coverage and source identity. Never commit or upload it. `routing-snapshot.json` is the #17 resolver projection from the same collection transaction.

Private `hierarchy.mmd` contains every observed team and its exact parent edge. Public hierarchy exports contain only approved teams; keep that distinction when sharing diagrams.

The current proposed publication path is [docs/organization/current](organization/current/README.md) on the default branch. Its HTML directory is an artifact until an approved host serves it. The existing approved website host is the static Apache/GoDaddy deployment at `https://pickyour.ai`, behind Cloudflare. Its operations-owned deployment is in `pick-your-ai-website/.github/workflows/deploy-production.yml`; this task does not bypass that pipeline or copy credentials into `.github`. There is no existing GitHub Pages site; this implementation does not silently create one. GitHub's Markdown view supports the JSON/Mermaid sources and downloadable exports; GitHub does not render the HTML directory as a website. A public URL for the interactive directory remains a hosting decision.

## Discord categories and channels

Display areas are the Discord server's categories, and each team node links to its Discord channels. The layout is not hand-written: `pick-your-ai-discord-github-bridge` builds the server, and its `sync.py --export-layout` writes `governance/discord-layout.json` using the same rules (categories, channel names, lead channels). The export contains no members, Discord IDs, private bot channels (owners-desk, opt-in-log, inactivity-review, opt-in-channels) or hand-made channels. Only channels of approved public teams are published.

When the Discord layout changes:

```sh
# in pick-your-ai-discord-github-bridge (GitHub read access only; changes nothing)
python bridge/sync.py --export-layout ../.github/governance/discord-layout.json
# here
python automation/discord_areas.py          # areas follow the categories; --check to verify only
```

When a reviewed issue or pull request approves a regrouping, pass it with `--ref URL`. The script adds it to every area, and keeps the mapping's top-level `decision_refs` as the union of every area's references, so both describe the mapping as it currently is. The directory page links each area's decisions beside its chart.

`discord_areas.py` never approves a team. It lists teams that have a Discord channel but are not on the public allowlist, which still needs a reviewed change. Refresh fails closed if the layout names a team slug GitHub no longer reports (re-export), or if the areas and categories disagree (rerun the script). Pass `--discord-layout ''` to `organization.py` to render without the Discord layer.

## Manual refresh

Use Python 3.12, Node 22 and Mermaid CLI 12.0.0 with Chromium available:

```sh
npm install --global @mermaid-js/mermaid-cli@12.0.0
python -m unittest discover -s tests -v
python governance/router.py validate-policy --policy governance/escalation-policy.json
python governance/organization.py --state /PRIVATE/organization-state \
  --source-revision "$(git rev-parse HEAD:governance)"
```

`gh` supplies the current authenticated identity. Set `PUPPETEER_EXECUTABLE_PATH` for an existing Chromium installation if needed. Keep private state outside the repository and outside the public directory. The CLI never pushes or contacts role holders. A failed collection or export retains the last complete public directory and records private failure sidecars. Before collection or state writes, organization refresh acquires `routing-snapshot.json.refresh.lock`, then `model.json.refresh.lock`. The routing lock is shared with manual/event routing refreshes and cached resolver reads. An active or retained lock rejects a competing operation with `refresh_busy_or_reconciliation_required`; it does not collect or change cached data. Reconcile a crashed process and its state before removing a surviving lock.

For routing from the exact same observation:

```sh
python governance/router.py resolve --policy governance/escalation-policy.json \
  --snapshot /PRIVATE/organization-state/routing-snapshot.json \
  --status /PRIVATE/organization-state/routing-status.json \
  --repo Pick-Your-AI/pick-your-ai-research --max-age-seconds 10800
```

10800 seconds is the three-hour freshness limit the owner approved on [#100](https://github.com/Pick-Your-AI/.github/issues/100) on 2026-12-17. A snapshot may be stale while an unchanged hourly check is successful: the published timestamp describes that artifact's observation, and the workflow run describes the later check. Always compare both. An open publication PR can also contain newer observations than the merged directory. No route sends messages, mentions people, assigns issues or changes permissions.

## Scheduled reconciliation (hourly)

`.github/workflows/organization-refresh.yml` runs hourly at minute 23 and on manual dispatch. The owner approved the hourly interval and the three-hour freshness limit on [#100](https://github.com/Pick-Your-AI/.github/issues/100) on 2026-12-17. Every run is skipped unless `ORG_DIRECTORY_ACTIVATION_APPROVED=true`, so setting that variable to anything else stops collection without a code change. Scheduled and manual runs share one concurrency group and never overlap; GitHub keeps at most one queued run, so a missed or delayed hour is covered by the next run rather than replayed. There is no source-push trigger. A run with no meaningful change still records its collection time in the public-safe status artifact (the freshness receipt) and creates no commit or PR. A failed run leaves the last merged output in place. Preserve separate workflow failure and last-good artifact timestamps. Activation evidence is tracked on [#99](https://github.com/Pick-Your-AI/.github/issues/99).

The workflow generates only from default-branch code; PR workflows run fixture tests without organization secrets. Collection uses the `organization-collector` environment, restricted to branch `main`; never put the collector key in repository or organization secrets where other branch workflows could request it. Each run verifies the App and installation identity and exact read-only permission set before issuing a short-lived collection token, revoked after the job. Publication uses a separate job-scoped `GITHUB_TOKEN`. Never reuse the membership-writing Early Contributors App.

Required setup (currently absent):

| Setting | Minimum purpose |
| --- | --- |
| `ORG_DIRECTORY_APP_ID` repository variable | Dedicated collector App identity |
| `ORG_DIRECTORY_APP_KEY` protected environment secret | Key for a short-lived installation token, available only through `organization-collector` on `main` |
| Organization Members: read | Teams, hierarchy, memberships and team-management roles |
| Organization Projects: read | Project identity, status and explicit repository associations |
| Repository Metadata: read; Administration: read; access to intended repositories | Repository identity, team grants and effective-permission probes; Administration read is required for listing repository teams |
| Job `contents: write`, `pull-requests: write`, `actions: write` | Generated branch/PR and explicit credential-free validation dispatch only; never a default-branch bypass |

The current credential verifier requires an all-repository installation with exactly Members, Projects, Metadata and Administration read. That new installation remains an explicit owner decision. The model limits completeness to collector-visible inventory. Missing expected access is failure/unknown, never an empty result. Verify all read endpoints with the proposed App before activating. This change does not authorize or perform permission expansion. See [the activation receipt](ORGANIZATION_ACTIVATION.md) for configuration and owner gates.

Publication uses the single `contrib/automation/current-organization` branch and one open PR. The branch sits under `contrib/` because the "Contributor boundary: branches" ruleset only lets the workflow token create branches there. That ruleset doesn't protect `contrib/` branches, so anyone who can push a `contrib/` branch can also change or delete this one. Before merging, a reviewer must check the whole artifact diff, including any unexpected file under `docs/organization/current/`; the publisher only rejects changes outside that directory. Policy, mappings, source and publication rules require independent review; generated observations also follow the current protected PR path. Every run reconstructs the complete bundle with trusted code and a deterministic renderer; unchanged valid bytes create no new commit, PR or notification. Damaged or injected artifacts cannot be accepted merely because the model is unchanged. Observation success is logged in the run summary and public-safe 30-day status artifact; private model/cache files remain ephemeral and are never uploaded. Failed PR creation is retried even if data is unchanged. Failed validation requeues the same exact-head run up to three total attempts, preserving history; after that a maintainer must investigate. Unexpected branch contents or divergent history require reconciliation rather than force-pushing. No automatic merge or deployment bypass is implemented.

GitHub Actions repository workflows do not directly receive all organization team or Projects v2 events. See [workflow events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows) and [organization webhook events](https://docs.github.com/en/webhooks/webhook-events-and-payloads). No receiver is deployed here. A future approved receiver needs signed organization deliveries (`team`, `membership`, `repository`, `projects_v2`), delivery-ID deduplication, and a narrowly authorized dispatch to this default-branch workflow. Existing `automation/refresh_trigger.py` is an inactive membership-event adapter; it does not become a comprehensive chart-event receiver through this change. Real delivery testing needs a disposable authorized organization, not mutations of production teams. Periodic reconciliation remains independent of such infrastructure.

## Mapping and privacy review

Propose changes to the existing mapping file with decision references; do not edit generated outputs by hand. New entities are discovered in the private inventory automatically. Approved public entities without area mappings are visibly marked unmapped. Unapproved entities remain withheld; their absence is not evidence they do not exist. Expand the public allowlist only through explicit review. A private or secret entity stays excluded even when its ID is mistakenly allowlisted. Personal roster/contact disclosure is not enabled in this version.

Projects have stable node IDs and can link to multiple repositories; areas can contain multiple teams, repositories and Projects. `project_responsibilities` is a separate many-to-many reviewed mapping (Project ID, accepted/unresolved state, team IDs and decision references). It is initially empty: the naming register establishes display associations, not accepted operational Project ownership. Each public Project therefore explicitly reports its operational assignment as unresolved until a responsibility decision is accepted. Explicit API Project/repository associations are inventory facts, not proof of responsibility. Project contents, names and repository permissions never create ownership. The actual GitHub hierarchy and display groups are separate graph edges. The public graph is the induced graph of approved teams, not a claim to show hidden parents or the full private hierarchy.

The #21 snapshot is not reused as a public roster approval. Its pending invitees and membership labels are unsuitable for automatic republication. Its blue/teal visual palette and editable Mermaid approach are retained, with strict escaping and HTML labels disabled. Existing dated evidence is untouched. Routine refresh replaces the current directory only; historical snapshots are deliberate reviewed releases, not hourly copies. Keep existing history; retain at most 12 future deliberately published monthly snapshots unless an owner documents an exception.

## Failure and rollback

Inspect the latest workflow summary, its source revision, pending artifact PR, private `status.json`, and the public observation time separately. Auth/permission failure, partial or repeated pages, malformed JSON, cycles, invalid mappings, inconsistent double observations, rendering failure and publication failure fail closed. Cached state has an integrity checksum; archive corrupt state privately and reconcile before retrying. Do not replace inaccessible data with `[]`.

Both organization locks remain held throughout collection, rendering, the public
directory swap and all private writes. Cached routing reads therefore cannot
observe a new routing snapshot with an old complete status, and a manual routing
refresh cannot overwrite an in-flight organization transaction. A successful
transaction releases its own locks. A failed transaction releases them only after
confirmed rollback and durable writes of **both** failure sidecars. Routing
`last_success_at` identifies the retained routing snapshot's collection completion;
organization `last_success_at` identifies the model's observation completion.
These times can differ and neither becomes the failed attempt time.
Routing failure sidecars also record the retained `snapshot_generation` completion
time and content digest (or null when no previous snapshot existed). The cached
reader uses that explicit identity even across clock adjustments. A marker from a
different explicit generation cannot suppress a later successful observation;
legacy markers retain the conservative behavior documented in the escalation guide.
The retained routing identity is read from the actual locked routing cache before
reading the model: manual or event refreshes may have advanced that cache since the
model was collected. An absent or corrupt model never substitutes its older embedded
routing observation for the current file. If the prior routing cache cannot be read,
both locks remain held for reconciliation rather than recording a false absence.

Before replacing data, refresh persists exact private originals as `0600` files
in a `0700` `.refresh-*` directory under private state. Its `originals.json` records
original modes and absent files. Rollback restores bytes and modes using copies,
preserving the originals until recovery and failure-status persistence finish.
The previous public bundle is retained as `last-good` inside a private temporary
directory beside the output. Public originals are never placed inside the new
public bundle. A first refresh has no last-good bundle: confirmed rollback removes
newly installed data instead of inventing a prior observation.

An unconfirmed rollback, unwritable failure sidecar or interrupt retains both
locks and any remaining recovery originals. The original error remains available;
rollback errors are grouped with it and failure-marker errors add a diagnostic
note. Stop organization, manual and event refreshes before an authorized operator
privately inspects both lock receipts, backup manifest, retained originals, current
private state and the public bundle. Restore or verify the last-good bytes and
modes (including recorded absence), synchronize files/directories, and durably
record failed-attempt status before clearing the locks. Do not expire locks by age
or PID, delete backups prematurely, or use a complete sidecar alone as evidence of
a committed transaction. An interrupt after successful persistence may leave locks
after backups have been removed; verify the whole bundle and its matching model,
routing snapshot and completion statuses before accepting that state. Missing
backups alone do not prove either success or a first refresh. Keep reads blocked
when the last-good state cannot be established.

Disable the workflow through GitHub Actions to stop publication. Revert a faulty generator through the normal reviewed PR path, retain private failure evidence, then manually refresh and verify. Revert a faulty published artifact commit if necessary. Never rewrite the historical snapshot branch or delete audit evidence. The last merged directory stays available when a new observation or artifact PR fails.

## Verification boundary

Tests and the [acceptance ledger](ORGANIZATION_ACCEPTANCE.md) distinguish fixtures, live authenticated reads, fresh-VM tests, independent code review, hosted checks, merge, actual scheduled execution and visible publication. Do not close #17 based on this chart extension: cross-repository flows, real event delivery, activation and its other acceptance criteria remain separately tracked.

Synthetic local persistence, interruption and lock-contention tests establish
behavior under their injected failures only. They do not establish production
filesystem crash durability, live collection, active scheduling, deployed event
delivery or operator recovery on a real persistent store.

## Prepared handoff to the existing website host

The website's current `AGENTS.md` reserves deployment workflows, `.htaccess` and `scripts/deploy/**` to its operations workstream and requires requesting those changes. The repository is a static Vite SPA, not a Node server. The minimal hosting integration is:

1. Website/operations owner accepts `/organization/` as the public path on the existing host.
2. In the website build, copy only the reviewed `.github` revision's `docs/organization/current/*` into `public/organization/`. Pin the full approved commit SHA, not a moving branch. Keep the generated directory, scripts, stylesheets, fonts, logos, JSON and all paired exports together. The Vite build already copies `public/` into `dist/`.
3. Run the website's existing quality, unit, contract, build, accessibility, browser and `ci-required` gates. Deployment must consume that run's exact `site-dist`, validate the release, activate and read back through Cloudflare, retaining the existing restore behavior.
4. Agree how subsequent reviewed artifact commits update that source pin through the website's own PR gate. `.github`'s token cannot write another repository; use an already authorized narrowly scoped publication identity or let the responsible website team perform the pin update. Do not broaden the collector credential.
5. Verify `/organization/index.html`, `/organization/directory.js`, JSON, CSS, WOFF2, SVG and PNG MIME types, cache revalidation and CSP under Apache, then record the deployed website SHA and publication time. Until then the interactive directory URL is pending, not live.

This precise integration request belongs on canonical #17 and the existing website owner/review lane, not a duplicate organization automation issue. Existing hosting is identified; operations acceptance and cross-repository publication authority remain the dependency.
