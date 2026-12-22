# Epic and dependency consistency checks

`governance.issue_graph_consistency.check_consistency(snapshot, config=None, *, checklists=None)` validates epic hierarchy and dependency relationships purely offline on normalized snapshots produced by `governance.issue_collection.Collection.collect(...)` (#85) and version-1 source configurations matching `governance/issue-graph.schema.json` (#84).

## Canonical relationship normalization

Every observed and declared relationship is canonicalized by immutable GitHub issue node IDs before duplicate detection or graph checks:

- `parent` (`("parent", parent_id, child_id)`): native `parent` (`child -> parent`), native `subIssues` (`parent -> child`), declared `type == "parent"` (`subject` = parent/epic, `target` = child), and accepted checklist rows collapse to one canonical edge with combined provenance. Equivalent native and declared observations never produce duplicate findings.
- `blocked_by` (`("blocked_by", blocked_id, blocker_id)`): native `blockedBy` (`blocked -> blocker`) and declared `type == "blocked_by"` (`subject` = blocked, `target` = blocker) collapse to one canonical edge.

Only `status == "accepted"` sources and checklists are enforced. Candidate sources (`status == "candidate"`) are recorded in `coverage["ignored_candidate_sources"]`.

## Findings and three-state coverage

The returned dictionary (`schema_version: 1`) carries `status` (`"consistent"` | `"inconsistent"` | `"incomplete"`), `complete`, `findings`, `relations`, `dispositions`, and `coverage`:

- `self_link`: a node linked to itself via `parent` or `blocked_by`.
- `cycle`: deterministic elementary cycle chains (`chain` rotated to start at its smallest immutable node ID), spanning one or multiple repositories, found iteratively without recursion limits.
- `duplicate_edge`: repeated declaration of the same canonical edge inside one source/checklist or duplicate raw native edge entries of the same `raw_type`.
- `missing_required_edge`: an accepted `required` edge definitely absent from complete native observations (requiring node expansion evidence for the queried endpoint(s) and no rate-limit/retention truncation). Missing edges touching inaccessible, unexpanded, or incomplete/truncated resources remain in `coverage["unknown_edges"]`, never false-reported as missing.
- `wrong_parent`: child's observed native parent disagrees with an accepted expected parent (reporting both parent references), or multiple conflicting observed/declared parents exist.
- `wrong_checklist_link`: a checklist row whose resolved target disagrees with `expected_id` or whose `expected_title` disagrees with the resolved item's title (`Collection.collect()` records `title` on observations when returned by GitHub). When `expected_title` is set and the observed title is unavailable or ambiguous across observations, the row is recorded in `coverage["unknown_checklist_rows"]` (`unavailable_title` / `ambiguous_title`) rather than silently passing. Legitimately moved issues with matching node IDs are not flagged.
- `checklist_state_mismatch`: an active checklist row checked `[x]` while observed `OPEN` (`checked_but_open`) or unchecked `[ ]` while observed `CLOSED` (`unchecked_but_closed`).
- `closed_epic_unfinished_required_work`: a `CLOSED` epic with an `OPEN` required child. Optional, deferred, superseded, withdrawn, and untracked children are never flagged and remain explicit in `relations` and `dispositions`.
- `closed_epic_unknown_required_child`: a `CLOSED` epic with a required child whose state is `UNKNOWN` or inaccessible (missing read access cannot convert required work into completed work).
- `conflicting_disposition`: multiple accepted sources declare conflicting dispositions for the same canonical edge.

Every finding carries a deterministic SHA-256 `key` derived from its kind and canonical endpoints/source key, sorted by `(kind, key)`, so repeated scans are byte-identical and correcting one relationship clears only that finding's key. Missing or ambiguous checklist headings are recorded in `coverage["unknown_checklists"]` rather than treated as empty checklists.

**Privacy boundary:** Like `issue_collection.py`, treat the raw result as private; downstream reporting (#87) owns public redaction and last-complete-result persistence.

Run the offline fixture suite with:

```sh
python3 -m unittest discover -s tests -p test_issue_graph_consistency.py -v
```
