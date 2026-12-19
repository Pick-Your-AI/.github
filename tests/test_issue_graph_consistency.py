import copy
import json
from pathlib import Path
import subprocess
import unittest

from governance.issue_collection import Collection
from governance.issue_graph_consistency import check_consistency
from governance.router import GitHub

ROOT = Path(__file__).resolve().parents[1]


def make_item(
    ident,
    *,
    state="OPEN",
    repo="org/alpha",
    repo_id="R_ALPHA",
    number=1,
    title=None,
    source=None,
    requested_aliases=None,
):
    obs = {
        "state": state,
        "repository_id": repo_id,
        "repository": repo,
        "number": number,
        "url": f"https://github.com/{repo}/issues/{number}",
        "source": source or f"issue:{ident}",
    }
    if title is not None:
        obs["title"] = title
    item = {"id": ident, "observations": [obs]}
    if title is not None:
        item["title"] = title
    if requested_aliases is not None:
        item["requested_aliases"] = list(requested_aliases)
    return item


def make_snapshot(items=None, edges=None, *, complete=True, unknown=None, checklists=None):
    item_map = {}
    repos = {}
    for item in items or ():
        item_map[item["id"]] = item
        for obs in item.get("observations", ()):
            rid = obs.get("repository_id")
            rname = obs.get("repository")
            if rid and rname:
                repos.setdefault(rid, {"id": rid, "aliases": []})
                alias = {"name": rname, "source": obs.get("source", "fixture")}
                if alias not in repos[rid]["aliases"]:
                    repos[rid]["aliases"].append(alias)
    snap = {
        "complete": complete,
        "items": item_map,
        "repositories": repos,
        "edges": list(edges or ()),
        "unknown": list(unknown or ()),
        "requests": 1,
    }
    if checklists is not None:
        snap["checklists"] = list(checklists)
    return snap


def make_relation(
    subject_id,
    target_id,
    rel_type="parent",
    disposition="required",
    *,
    subject_alias=None,
    target_alias=None,
    provenance="https://github.com/org/alpha/issues/1",
    decision="https://github.com/org/alpha/issues/2",
):
    return {
        "subject": {"id": subject_id, "alias": subject_alias or f"org/alpha#{subject_id}"},
        "target": {"id": target_id, "alias": target_alias or f"org/alpha#{target_id}"},
        "type": rel_type,
        "disposition": disposition,
        "provenance": provenance,
        "decision": decision,
    }


def make_config(sources):
    return {"schema_version": 1, "sources": list(sources)}


def make_source(
    relations=(),
    *,
    repository="org/alpha",
    repository_id="R_ALPHA",
    kind="plan",
    location="https://github.com/org/alpha/issues/1",
    decision="https://github.com/org/alpha/issues/2",
    status="accepted",
    section=None,
):
    src = {
        "repository": repository,
        "repository_id": repository_id,
        "kind": kind,
        "location": location,
        "decision": decision,
        "status": status,
        "relations": list(relations),
    }
    if section is not None:
        src["section"] = section
    return src


def finding_kinds(result):
    return [f["kind"] for f in result["findings"]]


class IssueGraphConsistencyTests(unittest.TestCase):
    def test_valid_multi_epic_independent_siblings_and_optional_open_child_pass(self):
        items = [
            make_item("I_E1", state="CLOSED", number=1, title="Epic 1"),
            make_item("I_E2", state="OPEN", number=2, title="Epic 2"),
            make_item("I_C1", state="CLOSED", number=3, title="Required child 1"),
            make_item("I_C2", state="OPEN", number=4, title="Optional open child"),
            make_item("I_C3", state="OPEN", number=5, title="Deferred open child"),
            make_item("I_C4", state="OPEN", number=6, title="Independent sibling"),
        ]
        edges = [
            {"from": "I_E1", "to": "I_C1", "type": "subIssues", "source": "issue:I_E1:subIssues:page:1"},
            {"from": "I_C1", "to": "I_E1", "type": "parent", "source": "issue:I_C1"},
            {"from": "I_E1", "to": "I_C2", "type": "subIssues", "source": "issue:I_E1:subIssues:page:1"},
            {"from": "I_E1", "to": "I_C3", "type": "subIssues", "source": "issue:I_E1:subIssues:page:1"},
            {"from": "I_E2", "to": "I_C4", "type": "subIssues", "source": "issue:I_E2:subIssues:page:1"},
        ]
        config = make_config([
            make_source([
                make_relation("I_E1", "I_C1", "parent", "required"),
                make_relation("I_E1", "I_C2", "parent", "optional"),
                make_relation("I_E1", "I_C3", "parent", "deferred"),
                make_relation("I_E2", "I_C4", "parent", "required"),
            ])
        ])
        snap = make_snapshot(items, edges)
        snap_copy = copy.deepcopy(snap)
        cfg_copy = copy.deepcopy(config)

        result = check_consistency(snap, config)
        self.assertEqual(snap, snap_copy)
        self.assertEqual(config, cfg_copy)
        self.assertEqual(result["status"], "consistent")
        self.assertTrue(result["complete"])
        self.assertEqual(result["findings"], [])
        self.assertEqual(len(result["dispositions"]["optional"]), 1)
        self.assertEqual(result["dispositions"]["optional"][0]["target_id"], "I_C2")
        self.assertEqual(result["dispositions"]["optional"][0]["target_state"], "OPEN")
        self.assertEqual(len(result["dispositions"]["deferred"]), 1)
        self.assertEqual(result["dispositions"]["deferred"][0]["target_id"], "I_C3")

    def test_equivalent_native_and_declared_facts_do_not_produce_duplicates(self):
        items = [
            make_item("I_E", number=1, title="Epic"),
            make_item("I_C", number=2, title="Child"),
            make_item("I_B", number=3, title="Blocker"),
        ]
        edges = [
            {"from": "I_E", "to": "I_C", "type": "subIssues", "source": "issue:I_E:subIssues:page:1"},
            {"from": "I_C", "to": "I_E", "type": "parent", "source": "issue:I_C"},
            {"from": "I_C", "to": "I_B", "type": "blockedBy", "source": "issue:I_C:blockedBy:page:1"},
        ]
        config = make_config([
            make_source([
                make_relation("I_E", "I_C", "parent", "required"),
                make_relation("I_C", "I_B", "blocked_by", "required"),
            ]),
        ])
        checklists = [{
            "source_id": "I_E",
            "location": "https://github.com/org/alpha/issues/1",
            "section": "Work",
            "rows": [{
                "row_index": 1,
                "raw_text": "- [ ] #2 Child",
                "checked": False,
                "referenced_alias": "org/alpha#2",
                "target_id": "I_C",
                "expected_id": "I_C",
                "expected_title": "Child",
                "disposition": "required",
            }],
        }]
        result = check_consistency(make_snapshot(items, edges), config, checklists=checklists)
        self.assertEqual(result["status"], "consistent")
        self.assertEqual(result["findings"], [])
        parent_rels = [r for r in result["relations"] if r["type"] == "parent"]
        self.assertEqual(len(parent_rels), 1)
        origins = {p["origin"] for p in parent_rels[0]["provenance"]}
        self.assertEqual(origins, {"native", "declared", "checklist"})

    def test_self_links_reported_separately_from_cycles(self):
        for rel_type, native_edge in (
            ("parent", {"from": "I_1", "to": "I_1", "type": "parent", "source": "issue:I_1"}),
            ("blocked_by", {"from": "I_1", "to": "I_1", "type": "blockedBy", "source": "issue:I_1:blockedBy:page:1"}),
        ):
            with self.subTest(rel_type=rel_type):
                snap = make_snapshot([make_item("I_1")], [native_edge])
                result = check_consistency(snap)
                self.assertEqual(finding_kinds(result), ["self_link"])
                self.assertEqual(result["findings"][0]["nodes"], ["I_1"])
                self.assertEqual(result["findings"][0]["details"]["relation_type"], rel_type)

    def test_deterministic_two_node_and_cross_repository_cycles(self):
        items = [
            make_item("I_C", repo="org/gamma", repo_id="R_GAMMA", number=3),
            make_item("I_A", repo="org/alpha", repo_id="R_ALPHA", number=1),
            make_item("I_B", repo="org/beta", repo_id="R_BETA", number=2),
        ]
        edges = [
            {"from": "I_C", "to": "I_A", "type": "blockedBy", "source": "issue:I_C:blockedBy:page:1"},
            {"from": "I_A", "to": "I_B", "type": "blockedBy", "source": "issue:I_A:blockedBy:page:1"},
            {"from": "I_B", "to": "I_C", "type": "blockedBy", "source": "issue:I_B:blockedBy:page:1"},
        ]
        res1 = check_consistency(make_snapshot(items, edges))
        res2 = check_consistency(make_snapshot(list(reversed(items)), list(reversed(edges))))
        self.assertEqual(json.dumps(res1, sort_keys=True), json.dumps(res2, sort_keys=True))
        self.assertEqual(finding_kinds(res1), ["cycle"])
        details = res1["findings"][0]["details"]
        self.assertEqual(details["relation_type"], "blocked_by")
        self.assertEqual(details["chain"], ["I_A", "I_B", "I_C", "I_A"])
        self.assertTrue(details["cross_repository"])
        self.assertEqual(details["repositories"], ["R_ALPHA", "R_BETA", "R_GAMMA"])

        # Two-node parent cycle plus figure-8 blocked_by cycles and superseded exclusion.
        items2 = [make_item("I_1"), make_item("I_2"), make_item("I_3")]
        edges2 = [
            {"from": "I_2", "to": "I_1", "type": "parent", "source": "issue:I_2"},
            {"from": "I_1", "to": "I_2", "type": "parent", "source": "issue:I_1"},
            {"from": "I_1", "to": "I_2", "type": "blockedBy", "source": "s1"},
            {"from": "I_2", "to": "I_1", "type": "blockedBy", "source": "s2"},
            {"from": "I_2", "to": "I_3", "type": "blockedBy", "source": "s3"},
            {"from": "I_3", "to": "I_2", "type": "blockedBy", "source": "s4"},
        ]
        res_multi = check_consistency(make_snapshot(items2, edges2))
        chains = [(f["details"]["relation_type"], f["details"]["chain"]) for f in res_multi["findings"] if f["kind"] == "cycle"]
        self.assertEqual(sorted(chains), [
            ("blocked_by", ["I_1", "I_2", "I_1"]),
            ("blocked_by", ["I_2", "I_3", "I_2"]),
            ("parent", ["I_1", "I_2", "I_1"]),
        ])

        # Superseded declared-only edge does not form a cycle.
        sup_cfg = make_config([
            make_source([
                make_relation("I_1", "I_2", "blocked_by", "required"),
                make_relation("I_2", "I_1", "blocked_by", "superseded"),
            ])
        ])
        res_sup = check_consistency(
            make_snapshot([make_item("I_1"), make_item("I_2")], [{"from": "I_1", "to": "I_2", "type": "blockedBy", "source": "s1"}]),
            sup_cfg,
        )
        self.assertEqual(res_sup["findings"], [])
        self.assertEqual(len(res_sup["dispositions"]["superseded"]), 1)

    def test_deep_graph_cycle_detection_is_iterative(self):
        n = 1150
        items = [make_item(f"I_{i:04d}", number=i + 1) for i in range(n)]
        edges = [
            {"from": f"I_{i:04d}", "to": f"I_{(i + 1) % n:04d}", "type": "blockedBy", "source": f"s:{i}"}
            for i in range(n)
        ]
        result = check_consistency(make_snapshot(items, edges))
        self.assertEqual(finding_kinds(result), ["cycle"])
        chain = result["findings"][0]["details"]["chain"]
        self.assertEqual(len(chain), n + 1)
        self.assertEqual(chain[0], "I_0000")
        self.assertEqual(chain[-1], "I_0000")

    def test_duplicate_edges_within_single_source_or_checklist(self):
        items = [make_item("I_E", number=1), make_item("I_C", number=2)]
        edges = [{"from": "I_E", "to": "I_C", "type": "subIssues", "source": "s1"}]
        dup_cfg = make_config([
            make_source([
                make_relation("I_E", "I_C", "parent", "required"),
                make_relation("I_E", "I_C", "parent", "required"),
            ])
        ])
        result = check_consistency(make_snapshot(items, edges), dup_cfg)
        self.assertEqual(finding_kinds(result), ["duplicate_edge"])
        self.assertEqual(result["findings"][0]["details"]["occurrences"], 2)

        # Duplicate row inside one checklist section.
        checklists = [{
            "source_id": "I_E",
            "location": "https://github.com/org/alpha/issues/1",
            "section": "Tasks",
            "rows": [
                {"row_index": 1, "raw_text": "- [ ] #2 Child", "checked": False, "target_id": "I_C"},
                {"row_index": 2, "raw_text": "- [ ] #2 Child again", "checked": False, "target_id": "I_C"},
            ],
        }]
        cl_res = check_consistency(make_snapshot(items, edges), checklists=checklists)
        self.assertEqual(finding_kinds(cl_res), ["duplicate_edge"])
        self.assertEqual(cl_res["findings"][0]["details"]["occurrences"], 2)

    def test_missing_required_edge_vs_optional_and_deferred_absent(self):
        items = [
            make_item("I_E", number=1),
            make_item("I_C1", number=2),
            make_item("I_C2", number=3),
            make_item("I_B", number=4),
        ]
        config = make_config([
            make_source([
                make_relation("I_E", "I_C1", "parent", "required"),
                make_relation("I_E", "I_C2", "parent", "optional"),
                make_relation("I_C1", "I_B", "blocked_by", "required"),
                make_relation("I_C2", "I_B", "blocked_by", "deferred"),
            ])
        ])
        result = check_consistency(make_snapshot(items, []), config)
        self.assertEqual(finding_kinds(result), ["missing_required_edge", "missing_required_edge"])
        missing_pairs = {
            (f["details"]["relation_type"], f["details"]["subject_id"], f["details"]["target_id"])
            for f in result["findings"]
        }
        self.assertEqual(missing_pairs, {("parent", "I_E", "I_C1"), ("blocked_by", "I_C1", "I_B")})
        self.assertEqual(len(result["dispositions"]["optional"]), 1)
        self.assertEqual(len(result["dispositions"]["deferred"]), 1)

    def test_wrong_parent_reports_both_parent_references_without_duplicate_missing_edge(self):
        items = [
            make_item("I_E1", number=1),
            make_item("I_E2", number=2),
            make_item("I_C", number=3),
        ]
        edges = [{"from": "I_C", "to": "I_E2", "type": "parent", "source": "issue:I_C"}]
        config = make_config([make_source([make_relation("I_E1", "I_C", "parent", "required")])])
        result = check_consistency(make_snapshot(items, edges), config)
        self.assertEqual(finding_kinds(result), ["wrong_parent"])
        details = result["findings"][0]["details"]
        self.assertEqual(details["reason"], "parent_mismatch")
        self.assertEqual(details["child_id"], "I_C")
        self.assertEqual(details["expected_parent_id"], "I_E1")
        self.assertEqual(details["observed_parent_id"], "I_E2")

        # Multiple observed native parents also produce wrong_parent.
        edges_multi = [
            {"from": "I_C", "to": "I_E1", "type": "parent", "source": "issue:I_C"},
            {"from": "I_E2", "to": "I_C", "type": "subIssues", "source": "issue:I_E2:subIssues:page:1"},
        ]
        res_multi = check_consistency(make_snapshot(items, edges_multi))
        self.assertEqual(finding_kinds(res_multi), ["wrong_parent"])
        self.assertEqual(res_multi["findings"][0]["details"]["observed_parent_ids"], ["I_E1", "I_E2"])

    def test_checklist_wrong_link_state_mismatches_and_moved_issue(self):
        items = [
            make_item("I_E", number=1, title="Epic"),
            make_item("I_REOPENED", number=2, state="OPEN", title="Reopened task"),
            make_item("I_DONE", number=3, state="CLOSED", title="Finished task"),
            make_item("I_WRONG", number=99, state="CLOSED", title="Unrelated README typo"),
            make_item(
                "I_MOVED",
                repo="org/new",
                repo_id="R_NEW",
                number=42,
                state="OPEN",
                title="Moved task",
                requested_aliases=[{"repository": "org/old", "number": 7, "evidence": "matching_node_id"}],
            ),
        ]
        edges = [
            {"from": "I_E", "to": "I_REOPENED", "type": "subIssues", "source": "s1"},
            {"from": "I_E", "to": "I_DONE", "type": "subIssues", "source": "s1"},
            {"from": "I_E", "to": "I_MOVED", "type": "subIssues", "source": "s1"},
        ]
        checklists = [{
            "source_id": "I_E",
            "location": "https://github.com/org/alpha/issues/1",
            "section": "Child checklist",
            "rows": [
                {
                    "row_index": 1,
                    "line": 10,
                    "raw_text": "- [x] #2 Reopened task",
                    "checked": True,
                    "referenced_alias": "org/alpha#2",
                    "target_id": "I_REOPENED",
                    "expected_id": "I_REOPENED",
                    "expected_title": "Reopened task",
                },
                {
                    "row_index": 2,
                    "line": 11,
                    "raw_text": "- [ ] #3 Finished task",
                    "checked": False,
                    "referenced_alias": "org/alpha#3",
                    "target_id": "I_DONE",
                    "expected_id": "I_DONE",
                    "expected_title": "Finished task",
                },
                {
                    "row_index": 3,
                    "line": 12,
                    "raw_text": "- [ ] #99 Real task title",
                    "checked": False,
                    "referenced_alias": "org/alpha#99",
                    "target_id": "I_WRONG",
                    "expected_title": "Real task title",
                },
                {
                    "row_index": 4,
                    "line": 13,
                    "raw_text": "- [ ] org/old#7 Moved task",
                    "checked": False,
                    "referenced_alias": "org/old#7",
                    "target_id": "I_MOVED",
                    "expected_id": "I_MOVED",
                    "expected_title": "Moved task",
                },
            ],
        }]
        result = check_consistency(make_snapshot(items, edges), checklists=checklists)
        by_kind = {f["kind"]: [x for x in result["findings"] if x["kind"] == f["kind"]] for f in result["findings"]}
        self.assertEqual(set(by_kind), {"checklist_state_mismatch", "wrong_checklist_link"})
        directions = {f["details"]["direction"] for f in by_kind["checklist_state_mismatch"]}
        self.assertEqual(directions, {"checked_but_open", "unchecked_but_closed"})
        self.assertEqual(len(by_kind["wrong_checklist_link"]), 1)
        wrong = by_kind["wrong_checklist_link"][0]["details"]
        self.assertEqual(wrong["row_index"], 3)
        self.assertEqual(wrong["line"], 12)
        self.assertEqual(wrong["reason"], "title_mismatch")
        # Moved issue row (row 4) produces no finding.
        self.assertFalse(any("I_MOVED" in f["nodes"] for f in result["findings"]))

    def test_closed_epic_with_open_or_unknown_required_child(self):
        # Closed epic + open required child -> closed_epic_unfinished_required_work.
        items = [make_item("I_E", state="CLOSED", number=1), make_item("I_C", state="OPEN", number=2)]
        edges = [{"from": "I_E", "to": "I_C", "type": "subIssues", "source": "s1"}]
        res_open = check_consistency(make_snapshot(items, edges))
        self.assertEqual(finding_kinds(res_open), ["closed_epic_unfinished_required_work"])
        self.assertEqual(res_open["findings"][0]["details"]["child_state"], "OPEN")

        # Closed epic + inaccessible required child -> closed_epic_unknown_required_child (not treated as completed!).
        cfg = make_config([make_source([make_relation("I_E", "I_PRIV", "parent", "required")])])
        res_unk = check_consistency(
            make_snapshot([make_item("I_E", state="CLOSED", number=1)], [], complete=False, unknown=[{"resource": "root:1", "reason": "access_denied"}]),
            cfg,
        )
        self.assertEqual(finding_kinds(res_unk), ["closed_epic_unknown_required_child"])
        self.assertIn("I_PRIV", res_unk["coverage"]["inaccessible_nodes"])
        self.assertNotIn("missing_required_edge", finding_kinds(res_unk))

    def test_inaccessible_nodes_partial_collection_and_candidate_sources(self):
        items = [make_item("I_1", state="OPEN", number=1)]
        cfg = make_config([
            make_source([
                make_relation("I_1", "I_PRIV", "blocked_by", "required"),
                make_relation("I_PRIV", "I_1", "blocked_by", "required"),
            ]),
            make_source(
                [make_relation("I_1", "I_CAND", "parent", "required")],
                status="candidate",
                location="https://github.com/org/alpha/issues/99",
            ),
        ])
        snap = make_snapshot(
            items,
            [],
            complete=False,
            unknown=[{"resource": "root:1", "reason": "access_denied"}],
        )
        result = check_consistency(snap, cfg)
        self.assertEqual(result["status"], "incomplete")
        self.assertFalse(result["complete"])
        # Inaccessible node cannot trigger missing_required_edge or cycle; candidate source is ignored.
        self.assertEqual(result["findings"], [])
        self.assertEqual(result["coverage"]["inaccessible_nodes"], ["I_PRIV"])
        self.assertEqual(len(result["coverage"]["unknown_edges"]), 2)
        self.assertEqual(len(result["coverage"]["ignored_candidate_sources"]), 1)

        # Missing checklist heading is unknown, not an empty checklist.
        cl_res = check_consistency(
            make_snapshot(items, []),
            checklists=[{
                "source_id": "I_1",
                "location": "https://github.com/org/alpha/issues/1",
                "section": "Work",
                "section_status": "missing",
                "rows": [],
            }],
        )
        self.assertEqual(cl_res["status"], "incomplete")
        self.assertEqual(cl_res["findings"], [])
        self.assertEqual(cl_res["coverage"]["unknown_checklists"][0]["reason"], "checklist_section_missing")

        # Partial subIssues pagination prevents false missing_required_edge even when both nodes exist.
        items2 = [make_item("I_E", number=1), make_item("I_C", number=2)]
        cfg2 = make_config([make_source([make_relation("I_E", "I_C", "parent", "required")])])
        snap_partial = make_snapshot(
            items2,
            [],
            complete=False,
            unknown=[{"resource": "issue:I_E:subIssues:page:2", "reason": "rate_limited"}],
        )
        res_partial = check_consistency(snap_partial, cfg2)
        self.assertEqual(res_partial["status"], "incomplete")
        self.assertEqual(res_partial["findings"], [])
        self.assertEqual(len(res_partial["coverage"]["unknown_edges"]), 1)

    def test_isolated_correction_clears_only_fixed_finding_and_preserves_other_keys(self):
        items = [
            make_item("I_E1", state="CLOSED", number=1),
            make_item("I_C1", state="OPEN", number=2),
            make_item("I_E2", state="OPEN", number=3),
            make_item("I_C2", state="OPEN", number=4),
            make_item("I_SELF", state="OPEN", number=5),
        ]
        edges = [
            {"from": "I_E1", "to": "I_C1", "type": "subIssues", "source": "s1"},
            {"from": "I_SELF", "to": "I_SELF", "type": "blockedBy", "source": "s2"},
        ]
        cfg = make_config([
            make_source([
                make_relation("I_E1", "I_C1", "parent", "required"),
                make_relation("I_E2", "I_C2", "parent", "required"),
            ])
        ])
        before = check_consistency(make_snapshot(items, edges), cfg)
        before_repeat = check_consistency(make_snapshot(list(reversed(items)), list(reversed(edges))), cfg)
        self.assertEqual(json.dumps(before, sort_keys=True), json.dumps(before_repeat, sort_keys=True))
        self.assertEqual(sorted(finding_kinds(before)), [
            "closed_epic_unfinished_required_work",
            "missing_required_edge",
            "self_link",
        ])
        before_by_key = {f["key"]: f for f in before["findings"]}
        missing_key = next(f["key"] for f in before["findings"] if f["kind"] == "missing_required_edge")

        # Fix only the missing required edge (I_E2 -> I_C2); leave all other issues intact.
        fixed_edges = edges + [{"from": "I_E2", "to": "I_C2", "type": "subIssues", "source": "s3"}]
        after = check_consistency(make_snapshot(items, fixed_edges), cfg)
        after_by_key = {f["key"]: f for f in after["findings"]}

        self.assertNotIn(missing_key, after_by_key)
        self.assertEqual(set(after_by_key), set(before_by_key) - {missing_key})
        for key, finding in after_by_key.items():
            self.assertEqual(finding, before_by_key[key])

    def test_integration_with_issue_84_fixture_and_issue_85_collector(self):
        config = json.loads((ROOT / "tests/fixtures/issue-graph/source-config.json").read_text())

        def gql_issue(ident, number, state="OPEN"):
            return {
                "id": ident,
                "number": number,
                "state": state,
                "url": f"https://github.com/example/project/issues/{number}",
                "repository": {"id": "R_synthetic", "nameWithOwner": "example/project"},
            }

        i_sub = gql_issue("I_subject", 1)
        i_t0 = gql_issue("I_target0", 3)
        i_t1 = gql_issue("I_target1", 4)
        responses = iter([
            {"data": {"repository": {"id": "R_synthetic", "nameWithOwner": "example/project", "issue": i_sub}}},
            {"data": {"node": {**i_sub, "parent": None}}},
            {"data": {"node": {"id": "I_subject", "subIssues": {"nodes": [i_t0], "pageInfo": {"hasNextPage": False, "endCursor": None}}}}},
            {"data": {"node": {"id": "I_subject", "blockedBy": {"nodes": [], "pageInfo": {"hasNextPage": False, "endCursor": None}}}}},
            {"data": {"node": {**i_t0, "parent": i_sub}}},
            {"data": {"node": {"id": "I_target0", "subIssues": {"nodes": [], "pageInfo": {"hasNextPage": False, "endCursor": None}}}}},
            {"data": {"node": {"id": "I_target0", "blockedBy": {"nodes": [i_t1], "pageInfo": {"hasNextPage": False, "endCursor": None}}}}},
            {"data": {"node": {**i_t1, "parent": None}}},
            {"data": {"node": {"id": "I_target1", "subIssues": {"nodes": [], "pageInfo": {"hasNextPage": False, "endCursor": None}}}}},
            {"data": {"node": {"id": "I_target1", "blockedBy": {"nodes": [], "pageInfo": {"hasNextPage": False, "endCursor": None}}}}},
        ])

        def runner(args, **kwargs):
            return subprocess.CompletedProcess(args, 0, json.dumps(next(responses)), "")

        snapshot = Collection(GitHub(runner=runner, retries=0)).collect([
            {"owner": "example", "repository": "project", "number": 1, "expected_id": "I_subject"}
        ])
        result = check_consistency(snapshot, config)
        self.assertEqual(result["status"], "consistent")
        self.assertTrue(result["complete"])
        self.assertEqual(result["findings"], [])
        self.assertEqual(len(result["dispositions"]["deferred"]), 1)
        self.assertEqual(result["dispositions"]["deferred"][0]["subject_id"], "I_target0")
        self.assertEqual(result["dispositions"]["deferred"][0]["target_id"], "I_target1")

    def test_invalid_inputs_fail_closed(self):
        with self.assertRaises(ValueError):
            check_consistency("not-a-dict")
        with self.assertRaises(ValueError):
            check_consistency({"complete": "yes", "items": {}, "edges": [], "unknown": []})
        with self.assertRaises(ValueError):
            check_consistency(make_snapshot(), {"schema_version": 2, "sources": []})
        with self.assertRaises(ValueError):
            check_consistency(
                make_snapshot([make_item("I_1")], [{"from": "I_1", "to": "I_1", "type": "mentions", "source": "s"}])
            )


if __name__ == "__main__":
    unittest.main()
