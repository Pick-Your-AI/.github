"""Offline persistence regressions; every identity and snapshot is synthetic."""
import contextlib
import copy
import io
import json
from pathlib import Path
import stat
import tempfile
import unittest
from unittest import mock

from test_router import policy, router, seal, snapshot


PRIVATE_ERROR = "private-storage-path/synthetic-sensitive-detail"


class RefreshTransactionTests(unittest.TestCase):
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
        # Rollback must preserve the actual file, including noncanonical JSON.
        self.old_bytes = (json.dumps(self.old, ensure_ascii=False, indent=1) + "\n\n").encode("utf-8")
        self.path.write_bytes(self.old_bytes)
        self.path.chmod(0o600)
        self.old_status = {
            "schema_version": 1, "status": "complete",
            "attempted_at": self.old["collection"]["completed_at"],
            "last_success_at": self.old["collection"]["completed_at"],
            "content_sha256": self.old["collection"]["content_sha256"],
        }
        self.status.write_text(router.dump(self.old_status), encoding="utf-8")
        self.status.chmod(0o600)
        self.new = snapshot(self.config)
        self.new["collection"].update(
            started_at="2026-01-01T12:00:20Z", completed_at="2026-01-01T12:00:30Z",
            content_verified_at="2026-01-01T12:00:30Z")
        self.new["teams"][0]["name"] = "Changed synthetic team"
        seal(self.new, self.config)

    def invoke(self, command, **options):
        args = [command, "--policy", str(self.config_path), "--snapshot", str(self.path),
                "--status", str(self.status)]
        if command != "refresh":
            # Deliberately select a large caller tolerance so a safety failure
            # cannot be hidden by the synthetic snapshot becoming stale.
            args.extend(["--max-age-seconds", "10000000000"])
        if command == "resolve":
            args.extend(["--repo", "ExampleOrg/example"])
        if command == "directory":
            args.extend(["--format", "json"])
        for name, value in options.items():
            args.extend(["--" + name.replace("_", "-"), str(value)])
        output, error = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(error):
            code = router.main(args)
        return code, output.getvalue(), error.getvalue()

    def assert_old_snapshot(self):
        self.assertEqual(self.path.read_bytes(), self.old_bytes)
        restored = json.loads(self.path.read_bytes())
        for field in ("completed_at", "content_verified_at"):
            self.assertEqual(restored["collection"][field], self.old["collection"][field])
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)

    def assert_cached_refuses(self):
        for command in ("resolve", "directory", "check"):
            with self.subTest(command=command):
                code, output, error = self.invoke(command)
                self.assertEqual(code, 1)
                self.assertEqual(output, "")
                self.assertEqual(json.loads(error), {"error": "refresh_busy_or_reconciliation_required"})

    def assert_safe_failure(self, result, code):
        exit_code, output, error = result
        self.assertEqual(exit_code, 1)
        self.assertEqual(output, "")
        self.assertEqual(json.loads(error), {"error": code})
        self.assertNotIn(PRIVATE_ERROR, error)
        self.assertNotIn(PRIVATE_ERROR, self.status.read_text(encoding="utf-8"))

    def fail_complete_status(self, persistent=False):
        original_replace = router.os.replace
        calls = []

        def replace(source, target):
            if Path(target) == self.status:
                value = json.loads(Path(source).read_text(encoding="utf-8"))
                calls.append(value["status"])
                if persistent or value["status"] == "complete":
                    raise OSError(PRIVATE_ERROR)
            return original_replace(source, target)

        return replace, calls

    def test_complete_status_failure_restores_exact_last_good_snapshot(self):
        replace, status_attempts = self.fail_complete_status()
        with mock.patch.object(router, "collect", return_value=copy.deepcopy(self.new)), \
                mock.patch.object(router.os, "replace", side_effect=replace):
            result = self.invoke("refresh")
        self.assert_safe_failure(result, "local_io_failure")
        self.assertEqual(status_attempts, ["complete", "failed"])
        self.assert_old_snapshot()
        failure = router.read_json(self.status)
        self.assertEqual(failure["status"], "failed")
        self.assertEqual(failure["last_success_at"], self.old["collection"]["completed_at"])
        self.assertFalse(router.refresh_lock_path(self.path).exists())
        code, output, error = self.invoke("resolve")
        self.assertEqual((code, error), (2, ""))
        value = json.loads(output)
        self.assertEqual(value["freshness"]["status"], "refresh_failed")
        self.assertTrue(all(not stage["recipients"] for stage in value["levels"]))

    def test_both_status_writes_failing_preserves_snapshot_and_blocks_cached_cli(self):
        replace, status_attempts = self.fail_complete_status(persistent=True)
        with mock.patch.object(router, "collect", return_value=copy.deepcopy(self.new)), \
                mock.patch.object(router.os, "replace", side_effect=replace):
            result = self.invoke("refresh")
        self.assert_safe_failure(result, "refresh_recovery_required")
        self.assertEqual(status_attempts, ["complete", "failed"])
        self.assert_old_snapshot()
        self.assertEqual(router.read_json(self.status), self.old_status)
        self.assertTrue(router.refresh_lock_path(self.path).is_dir())
        self.assert_cached_refuses()

    def test_snapshot_failure_after_destination_replace_restores_exact_old_bytes(self):
        original_replace = router.os.replace
        injected = []

        def replace(source, target):
            original_replace(source, target)
            if Path(target) == self.path and not injected:
                injected.append(True)
                # Model a failure after rename, e.g. directory durability sync.
                raise OSError(PRIVATE_ERROR)

        with mock.patch.object(router, "collect", return_value=copy.deepcopy(self.new)), \
                mock.patch.object(router.os, "replace", side_effect=replace):
            with self.assertRaises(OSError):
                router.refresh(self.config, self.path, self.status)
        self.assertEqual(injected, [True])
        self.assert_old_snapshot()
        self.assertEqual(router.read_json(self.status)["status"], "failed")
        self.assertFalse(router.refresh_lock_path(self.path).exists())

    def test_first_refresh_failure_removes_uncommitted_snapshot(self):
        self.path.unlink()
        self.status.unlink()
        replace, status_attempts = self.fail_complete_status()
        with mock.patch.object(router, "collect", return_value=copy.deepcopy(self.new)), \
                mock.patch.object(router.os, "replace", side_effect=replace):
            result = self.invoke("refresh")
        self.assert_safe_failure(result, "local_io_failure")
        self.assertEqual(status_attempts, ["complete", "failed"])
        self.assertFalse(self.path.exists())
        failure = router.read_json(self.status)
        self.assertEqual(failure["status"], "failed")
        self.assertIsNone(failure["last_success_at"])
        self.assertFalse(router.refresh_lock_path(self.path).exists())

    def test_rollback_failure_retains_durable_private_backup_and_blocks_cached_cli(self):
        original_replace = router.os.replace
        original_fsync = router.os.fsync
        published = []
        rollback_attempts = []
        synced = set()

        def replace(source, target):
            if Path(target) == self.status:
                value = json.loads(Path(source).read_text(encoding="utf-8"))
                if value["status"] == "complete":
                    raise OSError(PRIVATE_ERROR)
            if Path(target) == self.path:
                if published:
                    rollback_attempts.append(True)
                    raise OSError(PRIVATE_ERROR)
                original_replace(source, target)
                published.append(True)
                return None
            return original_replace(source, target)

        def fsync(fd):
            info = router.os.fstat(fd)
            original_fsync(fd)
            synced.add((info.st_dev, info.st_ino))

        with mock.patch.object(router, "collect", return_value=copy.deepcopy(self.new)), \
                mock.patch.object(router.os, "replace", side_effect=replace), \
                mock.patch.object(router.os, "fsync", side_effect=fsync):
            result = self.invoke("refresh")
        self.assert_safe_failure(result, "refresh_recovery_required")
        self.assertTrue(rollback_attempts)
        lock = router.refresh_lock_path(self.path)
        self.assertTrue(lock.is_dir())
        self.assertEqual(stat.S_IMODE(lock.stat().st_mode), 0o700)
        backups = [p for p in lock.rglob("*") if p.is_file() and p.read_bytes() == self.old_bytes]
        self.assertTrue(backups, "Unconfirmed rollback must retain an exact private last-good backup")
        for backup in backups:
            self.assertEqual(stat.S_IMODE(backup.stat().st_mode), 0o600)
            self.assertIn((backup.stat().st_dev, backup.stat().st_ino), synced)
            self.assertIn((backup.parent.stat().st_dev, backup.parent.stat().st_ino), synced)
        self.assert_cached_refuses()

    def test_cached_cli_refuses_active_snapshot_lock_without_writing_output(self):
        before = (self.path.read_bytes(), self.status.read_bytes())
        with router.snapshot_lock(self.path):
            self.assert_cached_refuses()
            destination = self.root / "public-directory.json"
            code, output, error = self.invoke("directory", output=destination)
            self.assertEqual((code, output), (1, ""))
            self.assertEqual(json.loads(error), {"error": "refresh_busy_or_reconciliation_required"})
            self.assertFalse(destination.exists())
        self.assertEqual((self.path.read_bytes(), self.status.read_bytes()), before)

    def test_successful_refresh_commits_new_snapshot_and_complete_status(self):
        with mock.patch.object(router, "collect", return_value=copy.deepcopy(self.new)):
            result = router.refresh(self.config, self.path, self.status)
        installed = router.read_json(self.path)
        self.assertEqual(result, installed)
        self.assertEqual(installed["collection"]["completed_at"], self.new["collection"]["completed_at"])
        self.assertEqual(installed["teams"][0]["name"], "Changed synthetic team")
        status = router.read_json(self.status)
        self.assertEqual(status["status"], "complete")
        self.assertEqual(status["last_success_at"], installed["collection"]["completed_at"])
        self.assertEqual(status["content_sha256"], installed["collection"]["content_sha256"])
        self.assertFalse(router.refresh_lock_path(self.path).exists())
        for command in ("resolve", "directory", "check"):
            with self.subTest(command=command):
                code, output, error = self.invoke(command)
                self.assertEqual(error, "")
                value = json.loads(output)
                state = value["status"] if command == "directory" else value["freshness"]["status"]
                self.assertEqual(state, "current")
                if command != "check":
                    self.assertEqual(code, 0)


    def test_symlink_snapshot_keeps_original_lock_and_alias_coherent_on_status_failure(self):
        actual = self.root / "actual.json"
        self.path.rename(actual)
        self.path.symlink_to(actual.name)
        initial_lock = router.refresh_lock_path(self.path)
        replace, status_attempts = self.fail_complete_status(persistent=True)
        with mock.patch.object(router, "collect", return_value=copy.deepcopy(self.new)), \
                mock.patch.object(router.os, "replace", side_effect=replace):
            result = self.invoke("refresh")
        self.assert_safe_failure(result, "refresh_recovery_required")
        self.assertEqual(status_attempts, ["complete", "failed"])
        self.assertTrue(initial_lock.is_dir())
        self.assertEqual(router.refresh_lock_path(self.path), initial_lock)
        self.assertTrue(self.path.is_symlink())
        self.assertEqual(self.path.resolve(), actual)
        self.assert_old_snapshot()
        self.assertEqual(actual.read_bytes(), self.old_bytes)
        self.assert_cached_refuses()

    def test_first_refresh_interrupt_after_snapshot_install_retains_lock(self):
        self.path.unlink()
        self.status.unlink()
        initial_lock = router.refresh_lock_path(self.path)
        original_replace = router.os.replace
        interrupted = []

        def replace(source, target):
            if Path(target) == self.status:
                value = json.loads(Path(source).read_text(encoding="utf-8"))
                if value["status"] == "complete":
                    installed = json.loads(self.path.read_bytes())
                    self.assertEqual(installed["collection"]["completed_at"],
                                     self.new["collection"]["completed_at"])
                    interrupted.append(True)
                    raise KeyboardInterrupt()
            return original_replace(source, target)

        with mock.patch.object(router, "collect", return_value=copy.deepcopy(self.new)), \
                mock.patch.object(router.os, "replace", side_effect=replace):
            with self.assertRaises(KeyboardInterrupt):
                router.refresh(self.config, self.path, self.status)
        self.assertEqual(interrupted, [True])
        self.assertTrue(initial_lock.is_dir())
        self.assert_cached_refuses()


if __name__ == "__main__":
    unittest.main()
