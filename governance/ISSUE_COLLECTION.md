# Read-only issue collection

`governance.issue_collection.Collection(api=None, max_requests=500, max_nodes=500, max_pages=100).collect(roots)` collects native issue parents, sub-issues and blocked-by links through the existing `governance.router.GitHub` transport. `roots` is a list of dictionaries with `owner`, `repository`, and positive integer `number`; an optional `expected_id` is an independently established GitHub issue node ID. For example:

```python
from governance.issue_collection import Collection
result = Collection().collect([{"owner": "example", "repository": "project", "number": 1}])
```

The result contains `complete`, `items` and `repositories` keyed by node ID, `edges` (`from`, `to`, `type`, `source`), `unknown` (`resource`, `reason`) and the request count. Observations preserve aliases, states and collection provenance. `parent` points from child to parent; `subIssues` points from parent to child; `blockedBy` points from the blocked issue to its blocker. These are observations, not a reconciliation of equivalent edges or a plan. Each call has independent request, retention and per-connection page budgets. `max_nodes` bounds the combined retained nodes, repositories, observations, aliases, edges and ordinary unknowns; one additional truncation marker records exhaustion. It also bounds processed roots and relationship observations. The adapter requires a `router.GitHub` instance and uses a shallow no-retry copy so `requests` counts actual attempts without changing the caller’s retry settings. An unavailable or malformed node/page, cursor problem, duplicate, rate limit or exhausted budget makes the result incomplete; a rate-limited response stops collection immediately without making further requests. Consumers must not interpret partial data as missing or completed work.

A changed returned location is an unresolved alias unless `expected_id` matches the independently known issue node ID. Do not infer identity across a transfer merely from a changed name or number. This adapter does not establish transfer equivalence from transfer events. `complete` describes the responses and bounds of this read; it does not prove that GitHub disclosed relationships hidden by access controls or that a concurrent edit did not occur. Callers must retain an unknown disposition wherever visibility cannot be established.

**Treat the entire result as private.** It can contain names and URLs of readable private resources. Unknown diagnostics omit names and URLs, but they are not a public report. Public reporting requires a separate, reviewed visibility-aware projection; never publish identifiers or paths for inaccessible resources. Pilot validation of real cross-repository transfers and access boundaries is deferred to #88/#89. Synthetic fixtures do not establish live GitHub behavior.

Run the offline adapter fixtures with `python3 -m unittest discover -s tests -p test_issue_collection.py -v`. They exercise `Collection.collect` and the existing transport using a synthetic process runner; no credentials or live GitHub calls are needed.
