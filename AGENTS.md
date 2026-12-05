# Organization governance work

Read [CONTRIBUTING.md](CONTRIBUTING.md), the [naming register](docs/NAMING.md), and [escalation guidance](docs/governance/ESCALATION.md) before changing organization policy or shared entrypoints.

Resolve current recipients through `governance/router.py` and the governed `governance/escalation-policy.json` before escalation. Keep private snapshots outside Git. Start with the repository team, then repository maintainer, repository lead maintainer, applicable parents, and finally CompleteDotTech. Report undefined, vacant, inaccessible or stale stages; do not silently skip them or treat the owner's placeholder membership as the first destination.

Preserve issue assignees, accepted decisions, explicit deferrals, contributor ownership and local repository requirements. Team membership, team-management authority, effective access and accepted operational responsibility are different facts. Review Leads is a pending-acceptance coordination role, not a replacement owner.

Policy/role changes require the applicable owner decision. Do not change memberships, permissions, protections or recurring activation because a resolver observes drift. Keep Internal Discussion's accepted exception private; do not publish membership snapshots or invitees. Education requires owner bootstrap before any branch is pushed.

Run `python -m unittest discover -s tests -v`, `python governance/router.py validate-policy --policy governance/escalation-policy.json`, and `git diff --check`. When reviewing committed work, also run `git diff --check <base>...HEAD`; a clean checkout alone checks no patch. A passing fixture test does not prove source truth, human acceptance, active automation or live GitHub enforcement. Record fresh-VM evidence and checks not run. Do not merge under an implementation-only request.

## Automated review

Pullfrog reviews every pull request and every new issue in this repo, running
`deepseek-v4.1-flash-fast` through the Coral Bricks gateway. Two workflows:
`.github/workflows/pullfrog-review.yml` for pull requests and
`.github/workflows/pullfrog-issue-review.yml` for issues. Both post as `pullfrog[bot]`.

**Both reviewers are advisory.** Neither is a required check and neither blocks a merge.
Their threads still get resolved, but nobody waits on them and nobody has to act on a
finding.

Add the `no-review` label to a pull request or an issue to skip it. Pullfrog reviews a
pull request once, when it opens or becomes ready for review, so pushing a fix does not
trigger another round.

### Handling review feedback

1. Poll the pull request for new reviewer comments.
2. For each finding, decide whether it is real and in scope. Fix it if so. If it is not,
   say why in a reply (wrong, out of scope, or already handled) and move on.
3. Commit the fix and push.
4. Reply on the thread naming what changed (for example `fixed in <sha>`), or give the
   reason you are declining, then resolve the thread either way.

On issues, Pullfrog posts at most one comment, and only when something would change what
a maintainer does next. Most issues get no comment at all. It never labels, closes or
edits an issue, so there is nothing to resolve there.
