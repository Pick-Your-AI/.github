"""Offline refresh-entry recovery regressions using only synthetic contacts."""
import contextlib
import copy
import io
import json
import os
from pathlib import Path
import stat
import tempfile
import unittest
from unittest import mock

from test_router import policy, router, seal, snapshot


PRIVATE_ERROR = "synthetic-private-storage-detail"


class RefreshEntryRecoveryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.path = self.root / "snapshot.json"
        self.status = self.root / "status.json"
        self.config_path = self.root / "policy.json"
        self.config = policy()
        self.config_path.write_text(router.dump(self.config), encoding="utf-8")
        self.old = snapshot(self.config)
        self.old_bytes = (json.dumps(self.old, indent=1) + "\n\n").encode("utf-8")
        self.path.write_bytes(self.old_bytes)
        self.path.chmod(0o400)
        self.status.write_text(router.dump({
            "schema_version": 1, "status": "complete",
            "attempted_at": self.old["collection"]["completed_at"],
            "last_success_at": self.old["collection"]["completed_at"],
            "content_sha256": self.old["collection"]["content_sha256"],
        }), encoding="utf-8")
        self.status.chmod(0o600)
        self.status_bytes = self.status.read_bytes()
        self.lock = router.refresh_lock_path(self.path)

    def invoke(self, command):
        arguments = [command, "--policy", str(self.config_path),
                     "--snapshot", str(self.path), "--status", str(self.status)]
        if command != "refresh":
            # A generous explicit tolerance makes an erroneous current result
            # observable without depending on when these offline tests run.
            arguments.extend(["--max-age-seconds", "10000000000"])
        if command == "resolve":
            arguments.extend(["--repo", "ExampleOrg/example"])
        elif command == "directory":
            arguments.extend(["--format", "json"])
        output, error = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(error):
            code = router.main(arguments)
        return code, output.getvalue(), error.getvalue()

    def assert_original_snapshot(self):
        self.assertEqual(self.path.read_bytes(), self.old_bytes)
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o400)
        retained = json.loads(self.path.read_bytes())
        for field in ("completed_at", "content_verified_at"):
            self.assertEqual(retained["collection"][field], self.old["collection"][field])

    def assert_error(self, result, category):
        code, output, error = result
        self.assertEqual((code, output), (1, ""))
        self.assertEqual(json.loads(error), {"error": category})
        self.assertNotIn(PRIVATE_ERROR, error)

    def fail_first_snapshot_read(self, error):
        original_read = Path.read_text
        failures = []

        def read(path, *args, **kwargs):
            if path == self.path and not failures:
                failures.append(True)
                raise error
            return original_read(path, *args, **kwargs)

        with mock.patch.object(Path, "read_text", new=read), \
                mock.patch.object(router, "collect") as collect:
            result = self.invoke("refresh")
        self.assertEqual(failures, [True])
        collect.assert_not_called()
        return result

    def assert_unknown_generation_recovery(self, result):
        # Keep these checks independent: the original defect both fabricated a
        # null-generation marker and released the lock after a transient read.
        with self.subTest(contract="sanitized_recovery_error"):
            self.assert_error(result, "refresh_recovery_required")
        with self.subTest(contract="snapshot_preserved"):
            self.assert_original_snapshot()
        with self.subTest(contract="existing_status_preserved"):
            self.assertEqual(self.status.read_bytes(), self.status_bytes)
            self.assertEqual(stat.S_IMODE(self.status.stat().st_mode), 0o600)
        with self.subTest(contract="recovery_lock_retained"):
            self.assertTrue(self.lock.is_dir())

    def assert_cached_refuses(self):
        with self.subTest(command="read_cached_snapshot"):
            with self.assertRaises(router.RoutingError) as raised:
                router.read_cached_snapshot(self.path, self.status)
            self.assertEqual(str(raised.exception), "refresh_busy_or_reconciliation_required")
        for command in ("resolve", "directory", "check"):
            with self.subTest(command=command):
                self.assert_error(self.invoke(command), "refresh_busy_or_reconciliation_required")

    def assert_failed_known_generation(self):
        self.assert_original_snapshot()
        failure = router.read_json(self.status)
        self.assertEqual(failure["status"], "failed")
        self.assertEqual(failure["last_success_at"], self.old["collection"]["completed_at"])
        self.assertEqual(failure["snapshot_generation"], {
            field: self.old["collection"][field]
            for field in ("completed_at", "content_sha256")})
        self.assertNotIn(PRIVATE_ERROR, self.status.read_text(encoding="utf-8"))
        self.assertFalse(self.lock.exists())
        cached = router.read_cached_snapshot(self.path, self.status)
        route = router.resolve(self.config, cached, "ExampleOrg/example",
                               max_age_seconds=10000000000)
        self.assertEqual(route["freshness"]["status"], "refresh_failed")
        self.assertTrue(all(not level["recipients"] for level in route["levels"]))
        for command in ("resolve", "directory", "check"):
            with self.subTest(command=command):
                code, output, error = self.invoke(command)
                self.assertEqual((code, error), (2, ""))
                value = json.loads(output)
                freshness = value["status"] if command == "directory" else value["freshness"]["status"]
                self.assertEqual(freshness, "refresh_failed")

    def test_initial_read_failure_preserves_originals_and_requires_recovery(self):
        result = self.fail_first_snapshot_read(OSError(PRIVATE_ERROR))
        self.assert_unknown_generation_recovery(result)

    def test_transient_initial_read_failure_blocks_subsequent_cached_contacts(self):
        self.fail_first_snapshot_read(OSError(PRIVATE_ERROR))
        # The injection is gone: a later successful read must still refuse the
        # uncertain transaction, even though the retained snapshot is valid.
        self.assert_cached_refuses()

    def test_initial_file_not_found_error_on_existing_snapshot_is_not_absence(self):
        result = self.fail_first_snapshot_read(FileNotFoundError(PRIVATE_ERROR))
        self.assert_unknown_generation_recovery(result)
        self.assert_cached_refuses()

    def test_invalid_prior_data_preserves_status_and_requires_recovery(self):
        missing = copy.deepcopy(self.old)
        del missing["collection"]["completed_at"]
        invalid_time = copy.deepcopy(self.old)
        invalid_time["collection"]["completed_at"] = "invalid-synthetic-time"
        invalid_digest = copy.deepcopy(self.old)
        invalid_digest["collection"]["content_sha256"] = "invalid-synthetic-digest"
        utc_underflow = copy.deepcopy(self.old)
        utc_underflow["collection"]["completed_at"] = "0001-01-01T00:00:00+01:00"
        utc_overflow = copy.deepcopy(self.old)
        utc_overflow["collection"]["completed_at"] = "9999-12-31T23:59:59-01:00"
        cases = {
            "malformed_json": b'{"synthetic-invalid-json":',
            "json_null": b"null\n",
            "missing_generation_field": router.dump(missing).encode("utf-8"),
            "invalid_generation_time": router.dump(invalid_time).encode("utf-8"),
            "invalid_generation_digest": router.dump(invalid_digest).encode("utf-8"),
            "generation_time_utc_underflow": router.dump(utc_underflow).encode("utf-8"),
            "generation_time_utc_overflow": router.dump(utc_overflow).encode("utf-8"),
        }
        for label, original in cases.items():
            with self.subTest(prior_data=label):
                case = self.root / label
                case.mkdir()
                self.path, self.status = case / "snapshot.json", case / "status.json"
                self.lock = router.refresh_lock_path(self.path)
                self.path.write_bytes(original)
                self.path.chmod(0o400)
                self.status.write_bytes(self.status_bytes)
                self.status.chmod(0o600)
                with mock.patch.object(router, "collect", side_effect=router.APIError(
                        PRIVATE_ERROR, "access_denied", 403)) as collect:
                    result = self.invoke("refresh")
                with self.subTest(contract="no_collection"):
                    collect.assert_not_called()
                with self.subTest(contract="sanitized_recovery_error"):
                    self.assert_error(result, "refresh_recovery_required")
                with self.subTest(contract="snapshot_preserved"):
                    self.assertEqual(self.path.read_bytes(), original)
                    self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o400)
                with self.subTest(contract="existing_status_preserved"):
                    self.assertEqual(self.status.read_bytes(), self.status_bytes)
                    self.assertEqual(stat.S_IMODE(self.status.stat().st_mode), 0o600)
                with self.subTest(contract="recovery_lock_retained"):
                    self.assertTrue(self.lock.is_dir())
                self.assert_cached_refuses()

    def test_confirmed_absence_on_failed_first_refresh_allows_null_generation(self):
        self.path.unlink()
        self.status.unlink()
        failure = router.APIError(PRIVATE_ERROR, "access_denied", 403)
        with mock.patch.object(router, "collect", side_effect=failure) as collect:
            with self.assertRaises(router.APIError) as raised:
                router.refresh(self.config, self.path, self.status)
        self.assertIs(raised.exception, failure)
        collect.assert_called_once()
        self.assertFalse(self.path.exists())
        marker = router.read_json(self.status)
        self.assertEqual(marker["status"], "failed")
        self.assertIsNone(marker["last_success_at"])
        self.assertIn("snapshot_generation", marker)
        self.assertIsNone(marker["snapshot_generation"])
        self.assertNotIn(PRIVATE_ERROR, self.status.read_text(encoding="utf-8"))
        self.assertFalse(self.lock.exists())

    def test_known_generation_backup_creation_failure_records_failed_state(self):
        original_open = router.os.open
        failures = []

        def open_file(path, flags, *args, **kwargs):
            if Path(path).parent == self.lock and flags & os.O_CREAT:
                failures.append(True)
                raise OSError(PRIVATE_ERROR)
            return original_open(path, flags, *args, **kwargs)

        with mock.patch.object(router.os, "open", side_effect=open_file), \
                mock.patch.object(router, "collect") as collect:
            result = self.invoke("refresh")
        self.assertEqual(failures, [True])
        collect.assert_not_called()
        self.assert_error(result, "local_io_failure")
        self.assert_failed_known_generation()

    def test_known_generation_backup_read_failure_records_failed_state(self):
        original_read = Path.read_bytes
        failures = []

        def read(path):
            if path == self.path:
                failures.append(True)
                raise OSError(PRIVATE_ERROR)
            return original_read(path)

        with mock.patch.object(Path, "read_bytes", new=read), \
                mock.patch.object(router, "collect") as collect:
            result = self.invoke("refresh")
        self.assertEqual(failures, [True])
        collect.assert_not_called()
        self.assert_error(result, "local_io_failure")
        self.assert_failed_known_generation()

    def test_existing_busy_lock_refusal_does_not_touch_transaction_files(self):
        self.lock.mkdir(mode=0o700)
        receipt = self.lock / "owner.json"
        receipt.write_bytes(b'{"token":"synthetic-other-transaction"}\n')
        backup = self.lock / "synthetic-retained-original"
        backup.write_bytes(self.old_bytes)
        before = {path: (path.read_bytes(), stat.S_IMODE(path.stat().st_mode))
                  for path in (self.path, self.status, receipt, backup)}
        identity = self.lock.stat()
        with mock.patch.object(router, "collect") as collect:
            self.assert_error(self.invoke("refresh"), "refresh_busy_or_reconciliation_required")
        collect.assert_not_called()
        self.assert_cached_refuses()
        self.assertEqual({path: (path.read_bytes(), stat.S_IMODE(path.stat().st_mode))
                          for path in before}, before)
        self.assertEqual(set(self.lock.iterdir()), {receipt, backup})
        current = self.lock.stat()
        self.assertEqual((current.st_dev, current.st_ino), (identity.st_dev, identity.st_ino))

    def test_ordinary_success_releases_lock_and_keeps_cached_commands_usable(self):
        later = copy.deepcopy(self.old)
        later["teams"][0]["name"] = "Later synthetic observation"
        later["collection"].update(started_at="2026-01-01T12:00:10Z",
                                   completed_at="2026-01-01T12:00:11Z",
                                   content_verified_at="2026-01-01T12:00:11Z")
        seal(later, self.config)
        with mock.patch.object(router, "collect", return_value=later) as collect:
            result = router.refresh(self.config, self.path, self.status)
        collect.assert_called_once()
        self.assertEqual(result, router.read_json(self.path))
        self.assertEqual(router.read_json(self.status)["status"], "complete")
        self.assertFalse(self.lock.exists())
        cached = router.read_cached_snapshot(self.path, self.status)
        self.assertEqual(cached["collection"]["completed_at"], later["collection"]["completed_at"])
        for command in ("resolve", "directory", "check"):
            with self.subTest(command=command):
                code, output, error = self.invoke(command)
                self.assertEqual(error, "")
                value = json.loads(output)
                freshness = value["status"] if command == "directory" else value["freshness"]["status"]
                self.assertEqual(freshness, "current")
                if command != "check":
                    self.assertEqual(code, 0)
        self.assertFalse(self.lock.exists())


if __name__ == "__main__":
    unittest.main()
