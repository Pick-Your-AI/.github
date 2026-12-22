# Contributing to Pick Your AI

**Branded copies:** [PDF, Word and web page](https://github.com/Pick-Your-AI/Knowledge-Base/tree/main/documents/community/contributing)

This page sets the access, branch, review and merge rules for every Pick-Your-AI repository. Each repository's own CONTRIBUTING.md adds its workflow, checks and evidence rules, and links back here.

## Roles

| Role | Who | What you can do |
| --- | --- | --- |
| Contributor | Anyone with a GitHub account | Fork a repository, open issues, and open pull requests from your fork. |
| Early contributor | Members of the `early-contributors` team | Write access to `pick-your-ai-research`, `pick-your-ai-website`, `pick-your-ai-leaderboard`, `pick-your-ai-android` and `pick-your-ai-apple`; read access to `.github`. You can push branches under `contrib/`, open issues and pull requests, and review pull requests. You cannot push to `main` or to other branches, create or move tags, or merge. |
| Maintainer | The repository's maintainer team | Push any branch, and merge approved pull requests. |
| Organization admin | Organization owners | Everything above. Admins can also bypass the review requirement. Reserve this for emergencies and explain the bypass in the pull request. |

Repository access is normally granted through teams. The separately authorized `.github` Write grant recorded in [#16](https://github.com/Pick-Your-AI/.github/issues/16) is an exception, not delegated governance authority. Access changes require the applicable owner decision.

## Resolve responsibility before escalation

Use the [escalation guide](docs/governance/ESCALATION.md) and [governed mapping](governance/escalation-policy.json), with a fresh read of GitHub identities, rather than a copied contact list. The order is repository team → repository maintainer → repository lead maintainer → applicable parent teams → CompleteDotTech. Keep a disposition for unfilled, undefined or inaccessible roles; skip duplicate people and owner placeholders until the final level. An unfilled stage may have an [approved interim fallback](docs/governance/DECISIONS.md#interim-fallbacks); contact it and still record the vacancy.

Team management, repository access and accepted operational responsibility are separate. The [research refresh proposal](docs/governance/RESEARCH_REFRESH.md) does not activate recurring work, and the [scope selected for #14](docs/governance/DECISIONS.md) does not change current review enforcement. Preserve each repository's evidence, legal, security, validation and runtime acceptance rules.

## Teams and access

Current area, specialist and lead-team names are listed in the [organization naming register](docs/NAMING.md). The top-level team is `Organization Maintainers`; its area teams include `Research`, `Mobile Apps`, `Websites` and `Education`. Repository teams include `AI Builder`, `Main Website`, `Contributor Leaderboard`, `AI Applications`, `Android` and `Apple/iOS`. Lead-team names use `Lead Maintainers - <Area>`.

GitHub team/repository grants remain authoritative for access. Parent Triage, repository Write and lead-team Admin are distinct grants; a team name does not itself grant permissions. The naming alignment preserves memberships, team-manager roles, parent relationships and repository/Project grants, including existing exceptions and interim coverage. `Early Contributors`, `Review Leads` and `Research Maintainers` retain their separate roles.

Team membership and settings are managed by organization owners and the relevant team's designated GitHub maintainers. The [accepted delegation record](https://github.com/Pick-Your-AI/.github/issues/18) distinguishes that role from repository Admin access and operational ownership. Do not infer an assignment from a name or membership. Organization-file changes still require a pull request and the applicable review rules; naming changes do not expand anyone's access.

The `.github` repository retains its owner-control exception: no team has Write or Admin access here. Organization owners control governance decisions; the separately authorized individual Write grant recorded in [#16](https://github.com/Pick-Your-AI/.github/issues/16) permits contributions within its granted scope. All changes still go through a pull request and the applicable review rules. Write access does not delegate governance authority.

## Workflow for early contributors

You do not need a fork.

```sh
gh auth login                                    # or add an SSH key to your GitHub account
git clone git@github.com:Pick-Your-AI/<repo>.git
cd <repo>
git switch -c contrib/<your-login>/<topic> origin/main
# commit your changes
git push -u origin HEAD
gh pr create --base main
```

- Push only to branches that start with `contrib/`. Pushes to other branches are rejected. Maintainers and Dependabot use their own branch names.
- Other contributors can also push to `contrib/` branches. Only push to your own branches.
- Follow the repository's CONTRIBUTING.md for issue linking, checks and evidence.

If you are not an early contributor, fork the repository, push your branch to the fork, and open the pull request from there.

## Reviews and merging

Each push can start another CI run and Pullfrog review. To reduce repeat runs, group related fixes locally and push them together. You can keep separate commits in a single push. Before pushing, run the repository’s documented checks, including any configured secret scan, and verify any required commit signatures.

- Every pull request into `main` needs one approval from someone other than its author.
- If anyone pushes after the approval, someone other than the person who pushed must approve again.
- Any approval from someone with write access counts. Only maintainers and admins can merge.
- Maintainers merge with **Merge without waiting for requirements to be met (bypass rules)**, or `gh pr merge --admin`. This skips only the branch restrictions; the approval is still required, as are the required checks where a repository enforces them (`ci-required` in `pick-your-ai-website`).
- Nobody except an organization admin can push directly to `main`.

## Volunteer participation

The volunteer hub is [pick-your-ai-volunteers](https://github.com/Pick-Your-AI/pick-your-ai-volunteers). Its [volunteer guide](https://github.com/Pick-Your-AI/pick-your-ai-volunteers/blob/main/docs/volunteer-guide.md) describes applying, onboarding and leaving. Recruiting, review and onboarding capacity are not yet confirmed: an application does not promise acceptance, and acceptance does not grant GitHub access or change the review rules above. Continue contributing through the existing repository workflows; research submissions continue through their existing repository workflow.

## Credentials

- Use your own account through `gh auth login` or an SSH key. Never share keys or tokens, and never paste them into issues, pull requests or logs.
- The organization allows only approved OAuth apps.
- Fine-grained personal access tokens need admin approval. Request only what you need: the specific repositories, **Metadata: read**, and **Contents**, **Issues** or **Pull requests: write** as required. Do not request organization permissions. Requests outside this policy are denied.

## Actions and deployments

- Workflows can use GitHub-owned actions (`actions/*`). Public repositories may also use Pullfrog for advisory reviews through Coral Bricks:
  - Repositories that restrict actions allow both `pullfrog/pullfrog@v0` and the pinned `pullfrog/pullfrog@5925b5b60b78ecc44c906da3128ba015806694a8`, so a `pullfrog.yml` using either one starts.
  - Where a repository requires every action pinned to a full commit SHA (`pick-your-ai-catalog-pipeline`), use the pinned form.
  - When you move to a new pinned revision, add it to the allowlist of every restricted repository in the same change, or Pullfrog fails to start there.
  - Pullfrog's Coral key is stored in the Pullfrog console, not as a repository or organization secret.
  - The Pullfrog GitHub App uses **Only select repositories**, never **All repositories**. Select every active public repository. A private repository is selected only after an organization owner records an exception. Those exceptions are kept in a private owner record, not here. A new private repository is never enrolled by default, and a successful Pullfrog run is not an approval.
  - After any change to the App's repository access, an owner runs `python governance/pullfrog_scope.py check --exceptions <private record> --private-report <path outside Git>`. It fails on **All repositories**, on a public repository or recorded exception that is missing from the selection or has no active Pullfrog workflow, on a private repository selected or running Pullfrog without an exception, and on a Pullfrog workflow whose actions the repository's allowlist would block. A new public repository therefore needs its `pullfrog.yml` before the check passes. Its console output never names a private repository. GitHub refuses the `gh` login's token for the selected-repository list, so either use a classic personal access token in `GH_TOKEN` or pass the list read from the App's settings page with `--enrolled-readout`. Exit status 3 means everything else matched but that list was not compared.
- Workflows on contributor branches run without access to deployment secrets. The `pick-your-ai-website` `production` environment accepts only `main`.
- `pick-your-ai-website` deploys automatically when a pull request merges into `main`. Manual redeploys, rollbacks and re-runs of old deploys run only for logins in the admin-managed `DEPLOY_DISPATCHERS` repository variable.

Specialist reviews use the pinned Pullfrog action revision `4aeccc0c8870c753276f7abe6a646b3cec818780`. Keep this revision in the repository Actions allowlist alongside any pins in active workflows. Once the quiet review workflow is active, findings appear on the PR and provider-capacity diagnostics appear in Actions. For a final review, a maintainer dispatches `pullfrog-final.yml` from the default branch with the PR number after ordinary CI passes. The `Pullfrog / Final merge review` check is advisory. An enforceable gate needs independently verified workflow identity or a dedicated trusted issuer. Existing merge approvals and CI continue to apply.

## Where the rules are enforced

The following rulesets describe the established control pattern; they are not a claim that every current repository has every rule. The [configuration disposition](docs/governance/DECISIONS.md) records the outstanding alignment work, including Market and Cloud Agents, and Education's completed bootstrap. If an authorized change updates enforcement, update this page in the same change.

| Ruleset | Effect |
| --- | --- |
| Contributor boundary: default branch | Only maintainers and admins can update, delete or force-push `main`. |
| Contributor boundary: branches | Branches outside `contrib/` and `dependabot/` are maintainer-only. |
| Contributor boundary: tags | Only maintainers and admins can create, move or delete tags. |
| Review required: default branch | One approval, and approval of the most recent push, before merging into `main`. Only organization admins can bypass it. |

`pick-your-ai-website` and `pick-your-ai-research` also keep their earlier `main` rulesets, which require a pull request and block deletion and force pushes. `pick-your-ai-website` also requires the `ci-required` check.

See [current organization operation and mapping](docs/ORGANIZATION.md) for the shared directory, refresh status, unresolved responsibility and proposed mapping changes. Published artifact observations and latest refresh checks are separate timestamps.
