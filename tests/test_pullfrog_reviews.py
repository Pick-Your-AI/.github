"""Offline regression tests for the organization review controllers."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
import yaml
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / ".github" / "scripts"
REPO, HEAD, BASE = "example/review-fixture", "1" * 40, "2" * 40
ENV = {"REPO": REPO, "GITHUB_RUN_ID": "42", "GITHUB_RUN_ATTEMPT": "1", "PR": "7"}

with patch.object(sys, "path", [str(SCRIPTS), *sys.path]), patch.dict(os.environ, ENV):
    import pullfrog_context as context
    import pullfrog_final as final
    import pullfrog_routine as routine


class FinalReviewTests(unittest.TestCase):
    def test_publish_accepts_the_actions_check_link_for_its_own_registration(self):
        candidate = {"pr": 7, "head_sha": HEAD, "base_sha": BASE}
        environment = ENV | {"EXPECTED_HEAD": HEAD, "EXPECTED_BASE": BASE, "CHECK_ID": "50"}
        check = {"id": 50, "name": final.CHECK_NAME, "app": {"id": final.ACTIONS_APP_ID},
                 "head_sha": HEAD, "external_id": final.check_key(candidate),
                 "details_url": f"https://github.com/{REPO}/runs/50", "output": {"text": None}}
        locator = {"text": f"Workflow run: {final.RUN_URL}"}
        for fields, registration_ok, should_publish, should_read_log in (
            ({}, True, True, True),
            ({}, False, False, True),
            ({"output": locator}, True, True, True),
            ({"output": locator}, False, False, True),
            ({"details_url": final.RUN_URL}, False, True, False),
            ({"output": {"text": "Workflow run: " + final.RUN_URL + "0"}}, True, False, False),
            ({"output": {"text": "tampered"}}, True, False, False),
            ({"details_url": f"https://github.com/{REPO}/runs/51"}, True, False, False),
            ({"id": 51}, True, False, False),
            ({"external_id": "different candidate"}, True, False, False),
            ({"app": {"id": -1}}, True, False, False),
        ):
            record = check | fields
            with self.subTest(fields=fields, logged=registration_ok), patch.dict(os.environ, environment), patch.object(
                final, "request", side_effect=[record, {}]
            ) as requests, patch.object(final, "verified_previous_check", return_value=registration_ok) as logged, patch.object(
                final, "load_packet", return_value=candidate
            ), patch.object(final, "render", return_value=("success", "Final review passed", "Verified")), patch.object(
                final, "verify_current"
            ) as fresh:
                if should_publish:
                    final.finish()
                    fresh.assert_called_once()
                    self.assertEqual(requests.call_args.args[:2], ("PATCH", "check-runs/50"))
                    self.assertEqual(requests.call_args.args[2]["output"]["text"], locator["text"])
                else:
                    with self.assertRaises(ValueError):
                        final.finish()
                    requests.assert_called_once_with("GET", "check-runs/50")
                self.assertEqual(logged.called, should_read_log)

    def test_publish_passes_and_verifies_nonempty_review_focus_on_canonical_check(self):
        workflow_path = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "pullfrog-final-reusable.yml"
        workflow = yaml.safe_load(workflow_path.read_text())
        publish_steps = {s["name"]: s for s in workflow["jobs"]["publish"]["steps"]}
        self.assertEqual(
            publish_steps["Publish the verdict for the exact candidate"]["env"]["PULLFROG_REVIEW_FOCUS"],
            "${{ vars.PULLFROG_REVIEW_FOCUS }}",
        )
        focus = "Prioritize concurrency and token checks."
        candidate = {"pr": 7, "head_sha": HEAD, "base_sha": BASE}
        environment = ENV | {
            "EXPECTED_HEAD": HEAD,
            "EXPECTED_BASE": BASE,
            "CHECK_ID": "50",
            "PULLFROG_REVIEW_FOCUS": focus,
        }
        check = {
            "id": 50,
            "name": final.CHECK_NAME,
            "app": {"id": final.ACTIONS_APP_ID},
            "head_sha": HEAD,
            "external_id": final.check_key(candidate),
            "details_url": f"https://github.com/{REPO}/runs/50",
            "output": {"text": f"Workflow run: {final.RUN_URL}"},
        }
        seen_candidates = []

        def fake_verified(record, run_id, c):
            seen_candidates.append(dict(c))
            return c.get("repository_review_focus") == focus

        with patch.dict(os.environ, environment), patch.object(
            final, "request", side_effect=[check, {}]
        ) as requests, patch.object(
            final, "verified_previous_check", side_effect=fake_verified
        ), patch.object(
            final, "load_packet", return_value=candidate
        ), patch.object(
            final, "render", return_value=("success", "Final review passed", "Verified")
        ), patch.object(
            final, "verify_current"
        ):
            final.finish()
        self.assertEqual(seen_candidates[0]["repository_review_focus"], focus)
        self.assertEqual(requests.call_args.args[:2], ("PATCH", "check-runs/50"))

        with patch.dict(os.environ, environment), patch.object(
            final, "request", return_value=check
        ), patch.object(
            final, "verified_previous_check", return_value=False
        ):
            with self.assertRaises(ValueError):
                final.finish()

    def test_cache_locator_requires_the_exact_repository_and_canonical_check(self):
        url = f"https://github.com/{REPO}/runs/50"
        source = {"id": 50, "details_url": url, "output": {"text": "Workflow run: " + final.RUN_URL}}
        self.assertEqual(final.producer_run(source), final.RUN)
        self.assertIsNone(final.producer_run(source | {"output": {}}))
        self.assertIsNone(final.producer_run(source | {"details_url": url + "0"}))
        self.assertIsNone(final.producer_run(source | {"output": {"text": "Workflow run: https://github.com/other/repo/actions/runs/42"}}))

    def test_manifest_and_shards_are_bound_to_the_candidate(self):
        candidate = {"repository": REPO, "pr": 7, "head_sha": HEAD, "base_sha": BASE}
        with TemporaryDirectory() as folder:
            manifest = Path(folder) / "context.json"
            manifest.write_text(json.dumps(candidate))
            shard = manifest.with_name("evidence-0001.txt")
            shard.write_text("original evidence")
            with patch.object(final, "CONTEXT", manifest):
                env = ENV | {"EXPECTED_PACKET": final.packet_digest(), "EXPECTED_HEAD": HEAD,
                             "EXPECTED_BASE": BASE}
                with patch.dict(os.environ, env):
                    self.assertEqual(final.load_packet(), candidate)
                    with patch.dict(os.environ, {"EXPECTED_BASE": HEAD}), self.assertRaises(ValueError):
                        final.load_packet()
                    shard.write_text("replaced after registration")
                    with self.assertRaises(ValueError):
                        final.load_packet()

    def test_both_independent_specialist_receipts_are_required(self):
        candidate = {"head_sha": HEAD, "base_sha": BASE, "file_inventory": []}
        result = {"head_sha": HEAD, "base_sha": BASE, "verdict": "clear", "findings": []}
        astra = {"role": "astra", "model": "openai/gpt-6.3-astra", "packet_digest": "checked",
                 "result": result}
        opus = astra | {"role": "opus", "model": "anthropic/claude-opus-5-5"}
        env = {"EXPECTED_PACKET": "checked", "ASTRA_RESULT": json.dumps(astra),
               "OPUS_RESULT": json.dumps(opus)}
        with patch.dict(os.environ, env):
            reports, findings = final.combined(candidate)
            self.assertEqual(set(reports), {"astra", "opus"})
            self.assertFalse(findings)
            for label, wrong in {
                "missing": "",
                "other model": json.dumps(opus | {"model": "anthropic/claude-sonnet-5-5"}),
                "wrong lane": json.dumps(astra),
                "different evidence": json.dumps(opus | {"packet_digest": "other"}),
                "stale head": json.dumps(opus | {"result": result | {"head_sha": BASE}}),
                "incomplete": json.dumps(opus | {"result": result | {"verdict": "incomplete"}}),
            }.items():
                with self.subTest(label), patch.dict(os.environ, {"OPUS_RESULT": wrong}):
                    with self.assertRaises(ValueError):
                        final.combined(candidate)

    def test_receipt_requires_selected_model_tool_scope_and_evidence_coverage(self):
        result = {"verdict": "clear", "findings": []}
        actual = "openai/gpt-6.3-astra"
        receipt = {"model": actual, "result": result, "tools": ["pullfrog_set_output", "read"],
                   "pages": 3, "covered": 3}
        with TemporaryDirectory() as folder, patch.object(final, "stage_directory", return_value=Path(folder)):
            path = Path(folder) / "receipt.json"
            path.write_text(json.dumps(receipt))
            expected = final.JOBS["astra"][1]
            self.assertEqual(final.verify_guard_receipt(result, expected), actual)
            for mutation in ({"covered": 2}, {"model": "openai/gpt-6-luna"},
                             {"result": {"verdict": "block"}}, {"tools": ["read", "shell"]}):
                with self.subTest(mutation):
                    path.write_text(json.dumps(receipt | mutation))
                    with self.assertRaises(ValueError):
                        final.verify_guard_receipt(result, expected)


class RoutineReviewTests(unittest.TestCase):
    def test_quota_notices_stay_off_pr_while_a_real_429_handling_bug_can_be_reported(self):
        def finding(impact):
            return {"path": "client.py", "line": 5, "severity": "P1", "impact": impact}

        findings = [finding(msg) for msg in (
            "The provider quota has been reached.", "Monthly allowance is exhausted.",
            "Could not complete the review.", "HTTP 429 Too Many Requests.",
        )]
        self.assertEqual(routine.render_findings(findings, "", REPO, HEAD), "")
        bug = finding("The HTTP 429 handling branch drops a pending retry.")
        body = routine.render_findings([*findings, bug], "", REPO, HEAD)
        self.assertIn(bug["impact"], body)
        self.assertNotIn("allowance", body)
        self.assertEqual(routine.render_findings([bug], body, REPO, HEAD), "")

    def test_deletion_only_findings_link_to_an_existing_file_without_inventing_a_line(self):
        previous = "3" * 40
        packet = {
            "head_sha": HEAD, "base_sha": BASE, "diff_base": previous,
            "file_inventory": [
                {"path": "deleted.py", "status": "D", "changed_lines": []},
                {"path": "edited.py", "status": "M", "changed_lines": []},
                {"path": "added.py", "status": "A", "changed_lines": [[1, 4]]},
            ],
        }
        finding = {"line": 0, "severity": "P1", "impact": "Removing the guard permits duplicate writes."}
        for filename, sha in (("deleted.py", previous), ("edited.py", HEAD)):
            with self.subTest(filename):
                findings = routine.anchored_findings([finding | {"path": filename}], packet)
                body = routine.render_findings(findings, "", REPO, HEAD)
                self.assertIn(f"https://github.com/{REPO}/blob/{sha}/{filename}", body)
                self.assertNotIn("#L0", body)
        for filename, line in (("added.py", 0), ("deleted.py", 4), ("missing.py", 0)):
            with self.subTest(filename=filename, line=line), self.assertRaises(ValueError):
                routine.anchored_findings([finding | {"path": filename, "line": line}], packet)

    def test_stale_head_is_never_published(self):
        with patch.dict(os.environ, ENV | {"REVIEW_HEAD": HEAD, "REVIEW_BASE": BASE}), patch.object(
            routine, "api", return_value={"state": "open", "draft": False, "head": {"sha": BASE}}
        ) as api:
            routine.publish()
        api.assert_called_once_with(f"repos/{REPO}/pulls/7")


class CandidateEvidenceTests(unittest.TestCase):
    def test_review_focus_is_bounded_and_cache_only_accepts_the_same_focus(self):
        with patch.dict(os.environ, {"PULLFROG_REVIEW_FOCUS": "Check\nmodel\x1b coverage. " + "x" * 1400}):
            focus = context.repository_review_focus()
        self.assertEqual(len(focus), 1200)
        self.assertTrue(focus.startswith("Check model coverage. "))
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(context.repository_review_focus(), "")
        receipt = "Final candidate evidence: 50 pf-final-v1:7:base:head"
        stamp = "2026-01-01T00:00:00.000Z "
        legacy = (stamp + receipt + "\n").encode()
        log = legacy + (stamp + "Repository review focus ID: " + context.focus_digest(focus)).encode()
        self.assertTrue(context.logged_review(log, receipt, focus))
        self.assertFalse(context.logged_review(log, receipt, "Changed guidance"))
        self.assertFalse(context.logged_review(log, receipt, ""))
        self.assertFalse(context.logged_review(legacy, receipt, ""))
        self.assertFalse(context.logged_review(log, "Different candidate", focus))

    def test_specialists_and_leads_receive_frozen_focus_as_readable_evidence(self):
        focus = "Check that the changed client handles disconnected state."
        candidate = {
            "repository": REPO, "pr": 7, "head_sha": HEAD, "base_sha": BASE, "diff_base": BASE,
            "title": "Client retry", "body": "", "issues": [], "related_sources": [], "evidence_limits": [],
            "files": ["client.py"], "file_inventory": [{"path": "client.py"}], "evidence_files": [],
            "diff": "diff --git a/client.py b/client.py\n+retry()\n", "diff_parts": [],
            "repository_review_focus": focus,
        }
        for lane in ("behavior", "lead", "astra", "opus", "final-lead"):
            with self.subTest(lane), TemporaryDirectory() as tmp:
                root = Path(tmp)
                manifest = root / "review" / "context.json"
                manifest.parent.mkdir()
                manifest.write_text(json.dumps(candidate))
                stage = root / "stage"
                with patch.object(final, "CONTEXT", manifest), patch.object(routine, "CONTEXT", manifest), patch.object(
                    final, "stage_directory", return_value=stage
                ), patch.dict(os.environ, ENV | {"EXPECTED_HEAD": HEAD, "EXPECTED_BASE": BASE,
                                                 "EXPECTED_PACKET": final.packet_digest(),
                                                 "PULLFROG_REVIEW_FOCUS": "New setting after capture"}):
                    if lane in ("behavior", "lead"):
                        with patch.dict(os.environ, {"REVIEW_LANE": lane, "REVIEW_MODEL": routine.ROLES[lane][0]}), patch.object(
                            routine.subprocess, "run"
                        ):
                            routine.prepare()
                    else:
                        role = "lead" if lane == "final-lead" else lane
                        with patch.dict(os.environ, {"ROLE": role}), patch.object(final, "verify_current"), patch.object(
                            final, "combined", return_value=({}, {})
                        ):
                            final.prepare()
                pages = (stage / "index.txt").read_text().splitlines()[1:]
                evidence = "".join((stage / page).read_text() for page in pages)
                self.assertIn(focus, evidence)
                self.assertNotIn("New setting after capture", evidence)

    def test_final_diff_and_consumer_evidence_use_the_test_merge_tree(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            env = os.environ | {"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}

            def git(*args):
                return subprocess.check_output(
                    ["git", "-C", folder, *args], env=env, text=True, stderr=subprocess.PIPE
                ).strip()

            git("init", "-q", "-b", "main")
            git("config", "user.name", "Test")
            git("config", "user.email", "test@example.invalid")
            # The initial fetch must omit blobs, as it does on GitHub.
            git("config", "uploadpack.allowFilter", "true")
            (root / "test_billing.py").write_text("from billing import calculate_charge\nassert calculate_charge() > 0\n")
            (root / "billing.py").write_text("def calculate_charge():\n    return 1\n")
            git("add", ".")
            git("commit", "-qm", "ancestor")
            git("switch", "-qc", "feature")
            (root / "billing.py").write_text("def calculate_charge():\n    return 2\n")
            git("commit", "-qam", "candidate change")
            head = git("rev-parse", "HEAD")
            git("switch", "-q", "main")
            (root / "billing_client.py").write_text("from billing import calculate_charge\nresult = calculate_charge()\n")
            git("add", ".")
            git("commit", "-qm", "new caller on base")
            base = git("rev-parse", "HEAD")
            git("switch", "-qc", "candidate")
            git("merge", "--no-ff", "-qm", "synthetic merge", "feature")
            merged = git("rev-parse", "HEAD")
            git("update-ref", "refs/pull/7/head", head)
            git("update-ref", "refs/pull/7/merge", merged)
            pr = {"head": {"sha": head}, "base": {"ref": "main", "sha": base}, "merge_commit_sha": merged}
            client = SimpleNamespace(repository=REPO, number=7, token="local-fixture")
            run = subprocess.run

            def local_remote(argv, **kwargs):
                if argv[:1] == ["git"] and argv[-4:-1] == ["remote", "add", "origin"]:
                    argv = [*argv[:-1], root.as_uri()]
                # Two generations leave this tiny repository shallow while keeping the merge base.
                if "--depth=128" in argv:
                    argv = ["--depth=2" if arg == "--depth=128" else arg for arg in argv]
                return run(argv, **kwargs)

            with patch.object(context.subprocess, "run", side_effect=local_remote):
                _, _, _, _, sources, _, _ = context.evidence_diff(client, pr)
                self.assertEqual([source["path"] for source in sources], ["test_billing.py"])
                inventory, _, _, start, sources, _, _ = context.evidence_diff(client, pr, final=True)
                self.assertEqual(start, base)
                self.assertEqual([entry["path"] for entry in inventory], ["billing.py"])
                self.assertIn("billing_client.py", [source["path"] for source in sources])
                with self.assertRaises(context.Unready):
                    context.evidence_diff(client, pr | {"merge_commit_sha": head}, final=True)


if __name__ == "__main__":
    unittest.main()
