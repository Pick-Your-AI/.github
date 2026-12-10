"""Synthetic integration regressions for organization/router cache coordination.

Callbacks enter the other public operations at collection and persistence
boundaries. No sleeps, services, GitHub calls, or implementation helper mocks.
"""
import contextlib
import copy
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

from governance import organization as org
from test_organization import fake_exporter, fixture
from test_router import seal


PRIVATE_ERROR = "synthetic-private-storage-detail"
BUSY = {"error": "refresh_busy_or_reconciliation_required"}


class OrganizationRoutingTransactionTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.state, self.output = self.root / "state", self.root / "public"
        self.config, self.mapping, self.model = fixture()
        self.policy_path = self.root / "policy.json"
        self.policy_path.write_text(org.router.dump(self.config))
        self.path = self.state / "routing-snapshot.json"
        self.status = self.state / "routing-status.json"
        with mock.patch.object(org, "collect", return_value=copy.deepcopy(self.model)):
            org.refresh(self.config, self.mapping, self.state, self.output, "abc", exporter=fake_exporter)
        # Preserve noncanonical bytes and distinct private modes through rollback.
        for name, mode in (("model.json", 0o400), ("routing-snapshot.json", 0o640)):
            path = self.state / name
            path.write_text(json.dumps(json.loads(path.read_text()), indent=1) + "\n\n")
            path.chmod(mode)
        self.private_before = self.private_files()
        self.public_before = self.public_files()
        self.updated = copy.deepcopy(self.model)
        self.updated["projects"][0]["title"] = "Changed synthetic project"
        self.updated["observation"]["completed_at"] = "2026-01-01T12:00:31Z"
        self.updated["routing"]["collection"].update(
            started_at="2026-01-01T12:00:30Z", completed_at="2026-01-01T12:00:31Z",
            content_verified_at="2026-01-01T12:00:31Z")
        seal(self.updated["routing"], self.config)

    def refresh(self):
        return org.refresh(self.config, self.mapping, self.state, self.output, "abc", exporter=fake_exporter)

    def private_files(self):
        return {p.name: (p.read_bytes(), p.stat().st_mode & 0o777)
                for p in self.state.iterdir() if p.is_file()}

    def public_files(self):
        return {p.name: p.read_bytes() for p in self.output.iterdir()}

    def invoke(self, command):
        args = [command, "--policy", str(self.policy_path), "--snapshot", str(self.path),
                "--status", str(self.status)]
        if command != "refresh":
            args += ["--max-age-seconds", "10000000000"]
        if command == "resolve":
            args += ["--repo", "ExampleOrg/example"]
        if command == "directory":
            args += ["--format", "json", "--output", str(self.root / "directory.json")]
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = org.router.main(args)
        return code, stdout.getvalue(), stderr.getvalue()

    def assert_busy(self, result):
        code, stdout, stderr = result
        self.assertEqual(code, 1)
        self.assertEqual(stdout, "")
        self.assertEqual(json.loads(stderr), BUSY)
        self.assertNotIn(PRIVATE_ERROR, stderr)

    def assert_locks_released(self):
        for path in (self.path, self.state / "model.json"):
            self.assertFalse(org.router.refresh_lock_path(path).exists())

    def assert_original_data(self):
        for name in ("model.json", "hierarchy.mmd", "routing-snapshot.json"):
            path = self.state / name
            self.assertEqual(path.read_bytes(), self.private_before[name][0])
            if os.name == "posix":
                self.assertEqual(path.stat().st_mode & 0o777, self.private_before[name][1])
        self.assertEqual(self.public_files(), self.public_before)

    def assert_original_backups_retained(self):
        # Layout is deliberately unconstrained: original bytes may be held in
        # either private lock or another private recovery directory.
        active = {self.state / name for name in self.private_before}
        candidates = [p for p in self.state.rglob("*") if p.is_file() and p not in active]
        for name in ("model.json", "hierarchy.mmd", "routing-snapshot.json"):
            content = self.private_before[name][0]
            matches = [p for p in candidates if p.read_bytes() == content]
            self.assertTrue(matches, "Missing retained original bytes for " + name)
            if os.name == "posix":
                for path in matches:
                    self.assertEqual(path.parent.stat().st_mode & 0o777, 0o700)

    def assert_retained_blocks_all_operations(self):
        for path in (self.path, self.state / "model.json"):
            self.assertTrue(org.router.refresh_lock_path(path).is_dir())
        for command in ("resolve", "directory", "check", "refresh"):
            with self.subTest(command=command), mock.patch.object(org.router, "collect") as collect:
                self.assert_busy(self.invoke(command))
                collect.assert_not_called()
        before = self.private_files(), self.public_files()
        with mock.patch.object(org, "collect") as collect:
            with self.assertRaisesRegex(org.router.RoutingError, "refresh_busy_or_reconciliation_required"):
                self.refresh()
            collect.assert_not_called()
        self.assertEqual((self.private_files(), self.public_files()), before)

    def test_existing_routing_lock_rejects_before_collection_or_any_file_change(self):
        for retained in (False, True):
            with self.subTest(retained=retained):
                lock = org.router.refresh_lock_path(self.path)
                with org.router.snapshot_lock(self.path):
                    if retained:
                        # An arbitrarily old receipt is still a reconciliation
                        # boundary; PID and wall-clock age do not authorize reuse.
                        receipt = lock / "owner.json"
                        owner = org.router.read_json(receipt)
                        owner.update(pid=1, created_at="1900-01-01T00:00:00Z")
                        receipt.write_text(org.router.dump(owner))
                    receipt_before = (lock / "owner.json").read_bytes()
                    with mock.patch.object(org, "collect", return_value=copy.deepcopy(self.updated)) as collect:
                        with self.assertRaisesRegex(org.router.RoutingError, "refresh_busy_or_reconciliation_required"):
                            self.refresh()
                        collect.assert_not_called()
                    self.assertEqual(self.private_files(), self.private_before)
                    self.assertEqual(self.public_files(), self.public_before)
                    self.assertEqual((lock / "owner.json").read_bytes(), receipt_before)

    def exercise_in_progress_boundary(self, boundary):
        observations, manual_collection = [], []
        inspected = False
        directory = self.root / "directory.json"
        directory.write_bytes(b"prior directory output")

        def inspect():
            before = self.private_files(), self.public_files()
            observed_locks = [org.router.refresh_lock_path(p).is_dir()
                              for p in (self.path, self.state / "model.json")]
            results = [(command, self.invoke(command)) for command in ("resolve", "directory", "check")]
            with mock.patch.object(org.router, "collect", side_effect=lambda *_: (
                    manual_collection.append(True) or copy.deepcopy(self.updated["routing"]))):
                results.append(("refresh", self.invoke("refresh")))
            observations.append((observed_locks, results, before == (self.private_files(), self.public_files()),
                                 directory.read_bytes()))

        atomic_write = org.router.atomic_write

        def write(path, content, **kwargs):
            nonlocal inspected
            if Path(path) == self.status and not inspected:
                inspected = True
                inspect()
            return atomic_write(path, content, **kwargs)

        def collect(*_):
            if boundary == "collection":
                inspect()
            return copy.deepcopy(self.updated)

        with mock.patch.object(org, "collect", side_effect=collect):
            if boundary == "persistence":
                with mock.patch.object(org.router, "atomic_write", side_effect=write):
                    self.refresh()
            else:
                self.refresh()
        self.assertEqual(len(observations), 1)
        locks, results, unchanged, directory_bytes = observations[0]
        for command, result in results:
            with self.subTest(command=command):
                self.assert_busy(result)
        self.assertEqual(locks, [True, True])
        self.assertEqual(manual_collection, [])
        self.assertTrue(unchanged)
        self.assertEqual(directory_bytes, b"prior directory output")
        self.assert_locks_released()

    def test_cached_commands_and_manual_refresh_refuse_during_collection(self):
        self.exercise_in_progress_boundary("collection")

    def test_cached_commands_and_manual_refresh_refuse_before_routing_status_commit(self):
        self.exercise_in_progress_boundary("persistence")

    def test_success_commits_pair_and_releases_both_locks(self):
        with mock.patch.object(org, "collect", return_value=copy.deepcopy(self.updated)):
            self.assertTrue(self.refresh())
        self.assert_locks_released()
        cached = org.router.read_cached_snapshot(self.path, self.status)
        self.assertEqual(cached["collection"]["completed_at"], "2026-01-01T12:00:31Z")
        self.assertEqual(org.router.read_json(self.status)["status"], "complete")
        route = org.router.resolve(self.config, cached, "ExampleOrg/example", max_age_seconds=10000000000)
        self.assertEqual(route["freshness"]["status"], "current")
        self.assertTrue(any(stage["recipients"] for stage in route["levels"]))

    def test_existing_model_lock_rejects_without_touching_routing_or_public_state(self):
        with org.router.snapshot_lock(self.state / "model.json"):
            with mock.patch.object(org, "collect") as collect:
                with self.assertRaisesRegex(org.router.RoutingError, "refresh_busy_or_reconciliation_required"):
                    self.refresh()
                collect.assert_not_called()
            self.assertEqual(self.private_files(), self.private_before)
            self.assertEqual(self.public_files(), self.public_before)
            self.assertFalse(org.router.refresh_lock_path(self.path).exists())
        self.assert_locks_released()

    def test_failed_routing_sidecar_identifies_routing_success_when_model_completed_later(self):
        # Organization collection can finish after its embedded routing read.
        # Its completion timestamp cannot identify the retained routing bytes.
        model = org.router.read_json(self.state / "model.json")
        model["observation"]["completed_at"] = "2026-01-01T12:00:02Z"
        model.pop("integrity_sha256")
        org.validate_model(model, self.config, self.mapping)
        model["integrity_sha256"] = org.router.digest(model)
        (self.state / "model.json").chmod(0o600)
        (self.state / "model.json").write_text(org.router.dump(model))
        with mock.patch.object(org, "collect", side_effect=org.router.APIError("synthetic-endpoint", "access_denied", 403)):
            with self.assertRaises(org.router.APIError):
                self.refresh()
        failure = org.router.read_json(self.status)
        self.assertEqual(failure["status"], "failed")
        self.assertEqual(failure["last_success_at"], "2026-01-01T12:00:01Z")
        self.assertEqual(org.router.read_json(self.state / "status.json")["last_success_at"],
                         "2026-01-01T12:00:02Z")
        self.assert_locks_released()

    def test_confirmed_rollback_records_failure_and_releases_both_locks(self):
        error = OSError(PRIVATE_ERROR)
        atomic_write = org.router.atomic_write
        injected = []

        def write(path, content, **kwargs):
            if Path(path) == self.status and not injected:
                injected.append(True)
                # Failure after destination replacement also requires rollback.
                atomic_write(path, content, **kwargs)
                raise error
            return atomic_write(path, content, **kwargs)

        with mock.patch.object(org, "collect", return_value=copy.deepcopy(self.updated)), \
                mock.patch.object(org.router, "atomic_write", side_effect=write):
            with self.assertRaises(OSError) as raised:
                self.refresh()
        self.assertIs(raised.exception, error)
        self.assertEqual(injected, [True])
        self.assert_original_data()
        self.assert_locks_released()
        self.assertEqual(org.router.read_json(self.status)["status"], "failed")
        self.assertNotIn(PRIVATE_ERROR, self.status.read_text())
        cached = org.router.read_cached_snapshot(self.path, self.status)
        route = org.router.resolve(self.config, cached, "ExampleOrg/example", max_age_seconds=10000000000)
        self.assertEqual(route["freshness"]["status"], "refresh_failed")
        self.assertTrue(all(not stage["recipients"] for stage in route["levels"]))

    def test_failed_failure_sidecars_retain_locks_originals_and_safe_cli_diagnostic(self):
        error = OSError(PRIVATE_ERROR)
        atomic_write = org.router.atomic_write
        attempts = []

        def write(path, content, **kwargs):
            if Path(path) in (self.status, self.state / "status.json"):
                if json.loads(content)["status"] == "complete":
                    raise error
                attempts.append(Path(path).name)
                raise OSError(PRIVATE_ERROR)
            return atomic_write(path, content, **kwargs)

        with mock.patch.object(org, "collect", return_value=copy.deepcopy(self.updated)), \
                mock.patch.object(org.router, "atomic_write", side_effect=write):
            with self.assertRaises(Exception) as raised:
                self.refresh()
        # The original failure must remain available through identity/cause/
        # exception-group traversal rather than being replaced by an I/O error.
        self.assertTrue(self.contains_error(raised.exception, error))
        self.assertCountEqual(attempts, ["status.json", "routing-status.json"])
        self.assert_original_data()
        self.assert_retained_blocks_all_operations()
        self.assert_original_backups_retained()

    def test_cli_status_persistence_failure_keeps_recovery_boundary_and_hides_private_error(self):
        atomic_write = org.router.atomic_write
        mapping_path = self.root / "mapping.json"
        mapping_path.write_text(org.router.dump(self.mapping))
        argv = ["organization.py", "--policy", str(self.policy_path), "--mapping", str(mapping_path),
                "--state", str(self.state), "--output", str(self.output), "--source-revision", "abc"]

        def write(path, content, **kwargs):
            if Path(path) in (self.status, self.state / "status.json"):
                raise OSError(PRIVATE_ERROR)
            return atomic_write(path, content, **kwargs)

        stdout, stderr = io.StringIO(), io.StringIO()
        with mock.patch.object(sys, "argv", argv), \
                mock.patch.object(org, "collect", side_effect=org.router.APIError("synthetic-private-endpoint", "access_denied", 403)), \
                mock.patch.object(org, "mermaid_exporter", fake_exporter), \
                mock.patch.object(org.router, "atomic_write", side_effect=write), \
                contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            self.assertEqual(org.main(), 1)
        self.assertEqual(stdout.getvalue(), "")
        self.assertEqual(stderr.getvalue(), "Refresh failed. Inspect private status and logs; verify public output and reconcile any retained backups before retrying.\n")
        self.assertNotIn(PRIVATE_ERROR, stderr.getvalue())
        self.assertNotIn("synthetic-private-endpoint", stderr.getvalue())
        self.assert_original_data()
        self.assert_retained_blocks_all_operations()

    @staticmethod
    def contains_error(actual, expected):
        if actual is expected:
            return True
        children = list(getattr(actual, "exceptions", ()))
        children += [e for e in (actual.__cause__, actual.__context__) if e is not None]
        return any(OrganizationRoutingTransactionTests.contains_error(e, expected) for e in children)

    def test_persistent_private_rollback_failure_retains_all_originals_and_blocks_reads(self):
        error = OSError(PRIVATE_ERROR)
        atomic_write, replace = org.router.atomic_write, org.os.replace
        original_routing = self.private_before["routing-snapshot.json"][0]
        rollback_attempts = []

        def write(path, content, **kwargs):
            if Path(path) == self.status and json.loads(content)["status"] == "complete":
                raise error
            return atomic_write(path, content, **kwargs)

        def replace_file(source, target):
            # Reject every attempt to reinstall the original routing bytes,
            # independent of the backup name or restore strategy.
            source = Path(source)
            if Path(target) == self.path and source.is_file() and source.read_bytes() == original_routing:
                rollback_attempts.append(True)
                raise PermissionError("synthetic persistent restore failure")
            return replace(source, target)

        with mock.patch.object(org, "collect", return_value=copy.deepcopy(self.updated)), \
                mock.patch.object(org.router, "atomic_write", side_effect=write), \
                mock.patch.object(org.os, "replace", side_effect=replace_file):
            with self.assertRaises(Exception) as raised:
                self.refresh()
        self.assertTrue(self.contains_error(raised.exception, error))
        self.assertTrue(rollback_attempts)
        self.assertEqual(self.public_files(), self.public_before)
        self.assert_retained_blocks_all_operations()
        self.assert_original_backups_retained()

    def test_interrupt_after_routing_install_retains_locks_and_originals(self):
        atomic_write = org.router.atomic_write
        interrupt = KeyboardInterrupt()
        installed = []

        def write(path, content, **kwargs):
            result = atomic_write(path, content, **kwargs)
            if Path(path) == self.path and not installed:
                installed.append(True)
                raise interrupt
            return result

        with mock.patch.object(org, "collect", return_value=copy.deepcopy(self.updated)), \
                mock.patch.object(org.router, "atomic_write", side_effect=write):
            with self.assertRaises(KeyboardInterrupt) as raised:
                self.refresh()
        self.assertIs(raised.exception, interrupt)
        self.assertEqual(installed, [True])
        self.assert_retained_blocks_all_operations()
        self.assert_original_backups_retained()

    def advance_routing_cache_independently(self, path=None, status=None):
        path = path if path is not None else self.path
        status = status if status is not None else self.status
        newer = copy.deepcopy(self.updated["routing"])
        newer["teams"][0]["name"] = "Independent manual routing observation B"
        seal(newer, self.config)
        # Exercise the actual manual writer, with only its collector replaced.
        with mock.patch.object(org.router, "collect", return_value=newer):
            org.router.refresh(self.config, path, status)
        path.chmod(0o640)
        self.assertEqual(org.router.read_json(status)["status"], "complete")
        self.assertFalse(org.router.refresh_lock_path(path).exists())
        return org.router.read_json(path), path.read_bytes(), path.stat().st_mode & 0o777

    def assert_cached_failure_or_refusal(self, path=None, status=None):
        path = path if path is not None else self.path
        status = status if status is not None else self.status
        try:
            cached = org.router.read_cached_snapshot(path, status)
            result = org.router.resolve(self.config, cached, "ExampleOrg/example", max_age_seconds=10000000000)
        except org.router.RoutingError:
            return
        self.assertEqual(result["freshness"]["status"], "refresh_failed")
        self.assertTrue(all(not stage["recipients"] for stage in result["levels"]))

    def assert_failure_identifies_retained_routing(self, routing, status=None):
        status = status if status is not None else self.status
        failure = org.router.read_json(status)
        self.assertEqual(failure["status"], "failed")
        self.assertEqual(failure["last_success_at"], routing["collection"]["completed_at"])
        if "snapshot_generation" in failure:
            self.assertEqual(failure["snapshot_generation"], {
                "completed_at": routing["collection"]["completed_at"],
                "content_sha256": routing["collection"]["content_sha256"]})

    def test_failed_organization_refresh_marks_independently_advanced_routing_cache(self):
        # setUp used the real organization writer to establish model/routing A.
        # A subsequent manual refresh advances routing to B without changing A.
        routing, before, mode = self.advance_routing_cache_independently()
        embedded = org.router.read_json(self.state / "model.json")["routing"]
        self.assertNotEqual(embedded["collection"]["completed_at"], routing["collection"]["completed_at"])
        self.assertNotEqual(embedded["collection"]["content_sha256"], routing["collection"]["content_sha256"])
        error = org.router.APIError("synthetic-private-endpoint", "access_denied", 403)
        with mock.patch.object(org, "collect", side_effect=error):
            with self.assertRaises(Exception) as raised:
                self.refresh()
        self.assertTrue(self.contains_error(raised.exception, error))
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.path.stat().st_mode & 0o777, mode)
        self.assertEqual(self.public_files(), self.public_before)
        self.assert_cached_failure_or_refusal()
        self.assert_failure_identifies_retained_routing(routing)

    def test_failed_first_organization_collection_marks_existing_manual_routing_cache(self):
        state, output = self.root / "manual-state", self.root / "first-public"
        path, status = state / "routing-snapshot.json", state / "routing-status.json"
        routing, before, mode = self.advance_routing_cache_independently(path, status)
        self.assertFalse((state / "model.json").exists())
        error = org.router.APIError("synthetic-private-endpoint", "access_denied", 403)
        with mock.patch.object(org, "collect", side_effect=error):
            with self.assertRaises(Exception) as raised:
                org.refresh(self.config, self.mapping, state, output, "abc", exporter=fake_exporter)
        self.assertTrue(self.contains_error(raised.exception, error))
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(path.stat().st_mode & 0o777, mode)
        self.assertFalse((state / "model.json").exists())
        self.assertFalse(output.exists())
        self.assert_cached_failure_or_refusal(path, status)
        self.assert_failure_identifies_retained_routing(routing, status)

    def test_transient_prior_routing_read_failure_keeps_locks_and_cannot_invent_absent_generation(self):
        _, before, mode = self.advance_routing_cache_independently()
        read_text = Path.read_text
        read_faults = []
        collection_started = []

        def read(path, *args, **kwargs):
            if Path(path) == self.path and not read_faults and not collection_started:
                read_faults.append(True)
                raise OSError(PRIVATE_ERROR)
            return read_text(path, *args, **kwargs)

        def collect(*_):
            collection_started.append(True)
            return copy.deepcopy(self.updated)

        # Fail one actual filesystem read, not a generation-selection helper.
        # Once this transient fault is removed, the retained cache is readable.
        with mock.patch.object(Path, "read_text", autospec=True, side_effect=read), \
                mock.patch.object(org, "collect", side_effect=collect):
            with self.assertRaises(Exception):
                self.refresh()
        self.assertEqual(read_faults, [True])
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.path.stat().st_mode & 0o777, mode)
        self.assertEqual(self.public_files(), self.public_before)
        self.assert_retained_blocks_all_operations()

    def test_corrupt_organization_model_cannot_leave_valid_routing_cache_current(self):
        _, before, mode = self.advance_routing_cache_independently()
        model_path = self.state / "model.json"
        model = org.router.read_json(model_path)
        model["projects"][0]["title"] = "Synthetic checksum corruption"
        model_path.chmod(0o600)
        model_path.write_text(org.router.dump(model))
        model_path.chmod(0o400)
        corrupt_bytes = model_path.read_bytes()
        with mock.patch.object(org, "collect") as collect:
            with self.assertRaises(org.router.RoutingError):
                self.refresh()
            collect.assert_not_called()
        self.assertEqual(model_path.read_bytes(), corrupt_bytes)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.path.stat().st_mode & 0o777, mode)
        self.assertEqual(self.public_files(), self.public_before)
        self.assert_cached_failure_or_refusal()


if __name__ == "__main__":
    unittest.main()
