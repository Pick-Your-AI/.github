import json
import subprocess
import unittest

from governance.issue_collection import Collection
from governance.router import GitHub


def issue(ident="I1", name="org/new", number=2, repo_id="R1"):
    return {"id": ident, "number": number, "state": "OPEN", "url": f"https://github.com/{name}/issues/{number}",
            "repository": {"id": repo_id, "nameWithOwner": name}}


class Runner:
    def __init__(self, responses):
        self.responses = iter(responses)
        self.calls = []

    def __call__(self, args, **kwargs):
        self.calls.append(args)
        value = next(self.responses)
        if isinstance(value, int):
            return subprocess.CompletedProcess(args, 1, "", f"HTTP {value}")
        return subprocess.CompletedProcess(args, 0, json.dumps(value), "")


def lookup(node):
    return {"data": {"repository": {"id": "R1", "nameWithOwner": "org/new", "issue": node}}}


def node(value, parent=None):
    return {"data": {"node": {**value, "parent": parent}}}


def page(relation, nodes=(), more=False, cursor=None, ident="I1"):
    return {"data": {"node": {"id": ident, relation: {"nodes": list(nodes), "pageInfo": {"hasNextPage": more, "endCursor": cursor}}}}}


class CollectionTests(unittest.TestCase):
    root = [{"owner": "org", "repository": "old", "number": 1, "expected_id": "I1"}]

    def collect(self, responses, **kwargs):
        runner = Runner(responses)
        result = Collection(GitHub(runner=runner, retries=0), **kwargs).collect(self.root)
        return result, runner

    def test_lookup_transfer_and_complete_pages(self):
        item = issue()
        result, runner = self.collect([lookup(item), node(item), page("subIssues", more=True, cursor="c1"),
                                       page("subIssues"), page("blockedBy")])
        self.assertTrue(result["complete"])
        self.assertEqual(result["items"]["I1"]["requested_aliases"][0]["repository"], "org/old")
        self.assertEqual(result["items"]["I1"]["observations"][0]["repository"], "org/new")
        self.assertEqual(result["repositories"]["R1"]["id"], "R1")
        self.assertTrue(any("cursor=c1" in arg for arg in runner.calls[3]))
        self.assertTrue(all("--method" in call and "POST" in call and "graphql" in call for call in runner.calls))

    def test_ambiguous_transfer_is_unknown_without_alias_or_names(self):
        runner = Runner([lookup(issue())])
        roots = [{"owner": "private", "repository": "old", "number": 1}]
        result = Collection(GitHub(runner=runner, retries=0)).collect(roots)
        self.assertFalse(result["complete"])
        self.assertEqual(result["unknown"], [{"resource": "root:0", "reason": "unresolved_alias"}])
        self.assertEqual(result["items"], {})
        self.assertNotIn("private", json.dumps(result))
        self.assertNotIn("https://", json.dumps(result))

    def test_unavailable_relationship_does_not_expose_name(self):
        item = issue()
        result, _ = self.collect([lookup(item), node(item), 403, page("blockedBy")])
        self.assertFalse(result["complete"])
        self.assertEqual(result["unknown"][0]["reason"], "access_denied")
        self.assertNotIn("org/new", json.dumps(result["unknown"]))
        self.assertNotIn("https://", json.dumps(result["unknown"]))

    def test_retention_stops_high_fanout(self):
        item = issue()
        children = [issue("I" + str(i), number=i) for i in range(2, 40)]
        result, runner = self.collect([lookup(item), node(item), page("subIssues", children)], max_nodes=12)
        self.assertFalse(result["complete"])
        self.assertEqual(result["unknown"][-1]["reason"], "retention_budget")
        self.assertEqual(len(result["items"]), 2)
        self.assertEqual(len(result["edges"]), 1)
        self.assertEqual(len(runner.calls), 3)

    def test_retention_boundary_keeps_entries_complete(self):
        item = issue()
        for budget in range(1, 6):
            with self.subTest(budget=budget):
                result, _ = self.collect([lookup(item)], max_nodes=budget, max_requests=1)
                self.assertFalse(result["complete"])
                expected = 0 if budget < 4 else 1
                self.assertEqual(len(result["items"]), expected)
                self.assertEqual(len(result["repositories"]), expected)
                if budget >= 4:
                    self.assertEqual(len(result["items"]["I1"].get("requested_aliases", [])), budget - 4)
                if budget == 4:
                    self.assertEqual(len(result["items"]["I1"]["observations"]), 1)
                    self.assertEqual(len(result["repositories"]["R1"]["aliases"]), 1)
                self.assertTrue(all(v["observations"] for v in result["items"].values()))
                self.assertTrue(all(v["aliases"] for v in result["repositories"].values()))
                self.assertTrue(all(v.get("requested_aliases", [True]) for v in result["items"].values()))
                self.assertEqual(bool(result["items"]), bool(result["repositories"]))

    def test_many_roots_stop(self):
        runner = Runner([lookup(None)] * 10)
        roots = [{"owner": "x", "repository": "y", "number": 1}] * 100
        result = Collection(GitHub(runner=runner, retries=0), max_nodes=3).collect(roots)
        self.assertFalse(result["complete"])
        self.assertEqual(result["unknown"][-1]["reason"], "retention_budget")
        self.assertLessEqual(len(runner.calls), 3)

    def test_transport_retries_are_disabled_without_changing_caller(self):
        runner = Runner([429])
        api = GitHub(runner=runner, retries=2, sleeper=lambda _: None)
        result = Collection(api, max_requests=1).collect(self.root)
        self.assertEqual(api.retries, 2)
        self.assertEqual(len(runner.calls), 1)
        self.assertEqual(result["requests"], 1)
        self.assertFalse(result["complete"])

    def test_rate_limit_and_partial_are_unknown(self):
        item = issue()
        result, runner = self.collect([lookup(item), node(item), page("subIssues", more=True, cursor="c1"), 429, page("blockedBy")])
        self.assertFalse(result["complete"])
        self.assertEqual(result["unknown"], [{"resource": "issue:I1:subIssues:page:2", "reason": "rate_limited"}])
        self.assertEqual(len(runner.calls), 4)
        self.assertEqual(result["requests"], 4)

    def test_inaccessible_node_and_budget_are_unknown(self):
        result, _ = self.collect([lookup(None)])
        self.assertFalse(result["complete"])
        self.assertEqual(result["unknown"][0]["reason"], "inaccessible_or_invalid_node")
        item = issue()
        result, _ = self.collect([lookup(item)], max_requests=1)
        self.assertEqual(result["unknown"][0]["reason"], "request_budget")

    def test_cursor_and_page_budget_fail_closed(self):
        item = issue()
        result, _ = self.collect([lookup(item), node(item), page("subIssues", more=True, cursor="c"), page("blockedBy")], max_pages=1)
        self.assertIn("page_budget", [x["reason"] for x in result["unknown"]])
        result, _ = self.collect([lookup(item), node(item), page("subIssues", more=True), page("blockedBy")])
        self.assertIn("invalid_cursor", [x["reason"] for x in result["unknown"]])

    def test_null_related_node_is_unknown(self):
        item = issue()
        result, _ = self.collect([lookup(item), node(item), page("subIssues", [None]), page("blockedBy")])
        self.assertFalse(result["complete"])
        self.assertEqual(result["unknown"][0]["reason"], "inaccessible_or_invalid_node")

    def test_null_data_responses_are_invalid_and_incomplete(self):
        item = issue()
        result, _ = self.collect([{"data": None}])
        self.assertFalse(result["complete"])
        self.assertEqual(result["unknown"], [{"resource": "root:0", "reason": "invalid_response"}])

        result, _ = self.collect([lookup(item), {"data": None}])
        self.assertFalse(result["complete"])
        self.assertEqual(result["unknown"], [{"resource": "issue:I1", "reason": "invalid_response"}])
        self.assertIn("I1", result["items"])

        result, _ = self.collect([lookup(item), node(item), {"data": None, "errors": []}, page("blockedBy")])
        self.assertFalse(result["complete"])
        self.assertEqual(result["unknown"], [{"resource": "issue:I1:subIssues:page:1", "reason": "invalid_response"}])

    def test_malformed_repository_name_fails_closed(self):
        good = issue("I1", "org/new", 2)
        for bad_name in (None, 123, ""):
            with self.subTest(bad_name=bad_name):
                bad = {**issue("I2", "org/new", 3), "repository": {"id": "R1", "nameWithOwner": bad_name}}
                runner = Runner([lookup(good), lookup(bad), node(good), page("subIssues"), page("blockedBy")])
                roots = [
                    {"owner": "org", "repository": "new", "number": 2},
                    {"owner": "org", "repository": "new", "number": 3},
                ]
                result = Collection(GitHub(runner=runner, retries=0)).collect(roots)
                self.assertFalse(result["complete"])
                self.assertEqual(result["unknown"], [{"resource": "root:1", "reason": "inaccessible_or_invalid_node"}])
                self.assertIn("I1", result["items"])

    def test_invalid_expected_id_rejected_before_lookup(self):
        for bad_expected in ("", 123):
            with self.subTest(bad_expected=bad_expected):
                runner = Runner([403])
                roots = [{"owner": "org", "repository": "old", "number": 1, "expected_id": bad_expected}]
                with self.assertRaises(ValueError):
                    Collection(GitHub(runner=runner, retries=0)).collect(roots)
                self.assertEqual(runner.calls, [])

    def test_populated_graph_edges_parent_and_second_page(self):
        root_item = issue("I1", "org/new", 2, repo_id="R1")
        parent_item = issue("I_P", "org/other", 10, repo_id="R2")
        child1 = issue("I_C1", "org/new", 3, repo_id="R1")
        child2 = issue("I_C2", "org/new", 4, repo_id="R1")
        blocker = issue("I_B", "org/other", 11, repo_id="R2")
        responses = [
            lookup(root_item),
            node(root_item, parent=parent_item),
            page("subIssues", [child1], more=True, cursor="c1", ident="I1"),
            page("subIssues", [child2], more=False, ident="I1"),
            page("blockedBy", [blocker], ident="I1"),
            node(parent_item),
            page("subIssues", ident="I_P"),
            page("blockedBy", ident="I_P"),
            node(child1),
            page("subIssues", ident="I_C1"),
            page("blockedBy", [blocker], ident="I_C1"),
            node(child2),
            page("subIssues", ident="I_C2"),
            page("blockedBy", ident="I_C2"),
            node(blocker),
            page("subIssues", ident="I_B"),
            page("blockedBy", ident="I_B"),
        ]
        result, _ = self.collect(responses)
        self.assertTrue(result["complete"])
        self.assertEqual(set(result["items"]), {"I1", "I_P", "I_C1", "I_C2", "I_B"})
        self.assertEqual(set(result["repositories"]), {"R1", "R2"})
        self.assertEqual(result["edges"], [
            {"from": "I1", "to": "I_P", "type": "parent", "source": "issue:I1"},
            {"from": "I1", "to": "I_C1", "type": "subIssues", "source": "issue:I1:subIssues:page:1"},
            {"from": "I1", "to": "I_C2", "type": "subIssues", "source": "issue:I1:subIssues:page:2"},
            {"from": "I1", "to": "I_B", "type": "blockedBy", "source": "issue:I1:blockedBy:page:1"},
            {"from": "I_C1", "to": "I_B", "type": "blockedBy", "source": "issue:I_C1:blockedBy:page:1"},
        ])

    def test_duplicate_identity_is_unknown(self):
        root_item = issue("I1")
        child = issue("I2", number=3)
        responses = [
            lookup(root_item),
            node(root_item),
            page("subIssues", [child], more=True, cursor="c1", ident="I1"),
            page("subIssues", [child], more=False, ident="I1"),
            page("blockedBy", ident="I1"),
            node(child),
            page("subIssues", ident="I2"),
            page("blockedBy", ident="I2"),
        ]
        result, _ = self.collect(responses)
        self.assertFalse(result["complete"])
        self.assertEqual(result["unknown"], [{"resource": "issue:I1:subIssues:page:2", "reason": "duplicate_identity"}])
        self.assertEqual(result["edges"], [
            {"from": "I1", "to": "I2", "type": "subIssues", "source": "issue:I1:subIssues:page:1"},
        ])

    def test_request_budget_exhausted_mid_pagination(self):
        root_item = issue("I1")
        child = issue("I2", number=3)
        responses = [
            lookup(root_item),
            node(root_item),
            page("subIssues", [child], more=True, cursor="c1", ident="I1"),
        ]
        result, runner = self.collect(responses, max_requests=3)
        self.assertFalse(result["complete"])
        self.assertEqual(len(runner.calls), 3)
        self.assertIn("I2", result["items"])
        self.assertIn({"resource": "issue:I1:subIssues:page:2", "reason": "request_budget"}, result["unknown"])
        self.assertNotIn("page_budget", [x["reason"] for x in result["unknown"]])

    def test_title_collected_on_observations_and_malformed_title_fails_closed(self):
        titled = {**issue("I1"), "title": "Track dependency graph"}
        result, _ = self.collect([lookup(titled), node(titled), page("subIssues"), page("blockedBy")])
        self.assertTrue(result["complete"])
        self.assertEqual(result["items"]["I1"]["observations"][0]["title"], "Track dependency graph")

        bad_title = {**issue("I1"), "title": 42}
        result_bad, _ = self.collect([lookup(bad_title)])
        self.assertFalse(result_bad["complete"])
        self.assertEqual(result_bad["unknown"], [{"resource": "root:0", "reason": "inaccessible_or_invalid_node"}])


if __name__ == "__main__":
    unittest.main()
