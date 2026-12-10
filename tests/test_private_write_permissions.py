"""Offline private-write contract tests using real temporary filesystem writes.

Collectors/exporters and storage failures are synthetic. Exact permission checks
are POSIX-specific; these fixtures do not establish live or crash durability.
"""
import copy
import json
import os
from pathlib import Path
import stat
import tempfile
import unittest
from unittest import mock

from governance import organization as org
from test_organization import fake_exporter, fixture
from test_router import policy, seal, snapshot


router = org.router
CONTENT = '{"observed_at":"2026-01-01T12:00:01Z","label":"caf\u00e9"}\n'


@unittest.skipUnless(os.name == "posix", "Exact 0600 permissions are a POSIX contract")
class PrivateWritePermissionsTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def existing(self, name, content=CONTENT, mode=0o644):
        path = self.root / name
        path.write_bytes(content.encode("utf-8"))
        path.chmod(mode)
        # A deterministic old mtime makes an accidental rewrite observable.
        os.utime(path, ns=(1_600_000_000_000_000_000, 1_600_000_000_000_000_000))
        return path

    def assert_mode(self, path, mode):
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), mode)

    def test_same_content_private_write_repairs_each_nonprivate_mode(self):
        for mode in (0o644, 0o640, 0o400, 0o700, 0o1600, 0o2600, 0o4600):
            with self.subTest(mode=oct(mode)):
                path = self.existing("private-" + oct(mode), mode=mode)
                self.assert_mode(path, mode)
                self.assertTrue(router.atomic_write(path, CONTENT, private=True),
                                "Repairing private permissions is a file update")
                self.assertEqual(path.read_bytes(), CONTENT.encode("utf-8"))
                self.assert_mode(path, 0o600)

    def test_secure_same_content_private_write_is_a_true_noop(self):
        path = self.existing("secure.json", mode=0o600)
        before = path.stat()
        self.assertFalse(router.atomic_write(path, CONTENT, private=True))
        after = path.stat()
        self.assertEqual((after.st_ino, after.st_mtime_ns),
                         (before.st_ino, before.st_mtime_ns))
        self.assertEqual(path.read_bytes(), CONTENT.encode("utf-8"))
        self.assert_mode(path, 0o600)

    def test_public_same_content_write_preserves_permissions_and_identity(self):
        path = self.existing("public.json", mode=0o640)
        before = path.stat()
        self.assertFalse(router.atomic_write(path, CONTENT))
        after = path.stat()
        self.assertEqual((after.st_ino, after.st_mtime_ns),
                         (before.st_ino, before.st_mtime_ns))
        self.assertEqual(path.read_bytes(), CONTENT.encode("utf-8"))
        self.assert_mode(path, 0o640)

    def test_content_changing_private_write_preserves_requested_bytes_and_secures_mode(self):
        path = self.existing("changed.json", mode=0o400)
        replacement = CONTENT.replace("caf\u00e9", "new synthetic observation")
        self.assertTrue(router.atomic_write(path, replacement, private=True))
        self.assertEqual(path.read_bytes(), replacement.encode("utf-8"))
        self.assert_mode(path, 0o600)

    def test_new_private_file_has_exact_requested_bytes_and_mode(self):
        path = self.root / "new.json"
        self.assertTrue(router.atomic_write(path, CONTENT, private=True))
        self.assertEqual(path.read_bytes(), CONTENT.encode("utf-8"))
        self.assert_mode(path, 0o600)

    def test_pre_replacement_storage_failure_cannot_report_success_or_damage_original(self):
        # Same-content repair and ordinary changed-content writes have the same
        # safety obligation if installation fails before replacing the target.
        replace = router.os.replace
        for same_content in (True, False):
            with self.subTest(same_content=same_content):
                path = self.existing("fault-" + str(same_content), mode=0o644)
                before = path.stat()
                entries_before = set(self.root.iterdir())
                requested = CONTENT if same_content else CONTENT + "new synthetic line\n"
                attempted = []

                def fail_install(source, destination):
                    if Path(destination) == path:
                        attempted.append(True)
                        raise OSError("synthetic pre-replacement failure")
                    return replace(source, destination)

                with mock.patch.object(router.os, "replace", side_effect=fail_install):
                    with self.assertRaisesRegex(OSError, "synthetic pre-replacement failure"):
                        router.atomic_write(path, requested, private=True)
                self.assertTrue(attempted)
                after = path.stat()
                self.assertEqual((after.st_ino, after.st_mtime_ns),
                                 (before.st_ino, before.st_mtime_ns))
                self.assertEqual(path.read_bytes(), CONTENT.encode("utf-8"))
                self.assert_mode(path, 0o644)
                self.assertEqual(set(self.root.iterdir()), entries_before)

    def test_manual_router_sidecar_failure_restores_full_original_permission_bits(self):
        replace = router.os.replace
        # Each special bit is exercised on an owned, non-executable temporary
        # data file. No privileged process or real host is involved.
        for mode in (0o1644, 0o2644, 0o4644, 0o7644):
            with self.subTest(original_mode=oct(mode)):
                config = policy()
                previous = snapshot(config)
                original_bytes = (json.dumps(previous, indent=1) + "\n\n").encode("utf-8")
                path = self.existing("manual-" + oct(mode), original_bytes.decode("utf-8"), mode)
                self.assert_mode(path, mode)
                sidecar = self.root / (path.name + "-status.json")
                updated = copy.deepcopy(previous)
                updated["teams"][0]["name"] = "Changed synthetic team"
                updated["collection"].update(
                    started_at="2026-01-01T12:00:30Z", completed_at="2026-01-01T12:00:31Z",
                    content_verified_at="2026-01-01T12:00:31Z")
                seal(updated, config)
                installed = []
                backup_observations = []
                status_attempts = []

                def fail_complete_sidecar(source, destination):
                    if Path(destination) == sidecar:
                        value = json.loads(Path(source).read_bytes())
                        status_attempts.append(value["status"])
                        if value["status"] == "complete":
                            installed.append((json.loads(path.read_bytes()),
                                              stat.S_IMODE(path.stat().st_mode)))
                            lock = router.refresh_lock_path(path)
                            backup = lock / "snapshot-before.json"
                            backup_observations.append((backup.read_bytes(),
                                                        stat.S_IMODE(backup.stat().st_mode),
                                                        stat.S_IMODE(lock.stat().st_mode)))
                            raise OSError("synthetic complete-sidecar persistence failure")
                    return replace(source, destination)

                with mock.patch.object(router, "collect", return_value=updated), \
                        mock.patch.object(router.os, "replace", side_effect=fail_complete_sidecar):
                    with self.assertRaisesRegex(OSError, "synthetic complete-sidecar persistence failure"):
                        router.refresh(config, path, sidecar)
                self.assertEqual(status_attempts, ["complete", "failed"])
                self.assertEqual(len(installed), 1)
                self.assertEqual(installed[0][0]["collection"]["completed_at"],
                                 updated["collection"]["completed_at"])
                self.assertEqual(installed[0][0]["teams"][0]["name"], "Changed synthetic team")
                self.assertEqual(installed[0][1], 0o600)
                self.assertEqual(backup_observations, [(original_bytes, 0o600, 0o700)])
                self.assertEqual(path.read_bytes(), original_bytes)
                failure = json.loads(sidecar.read_bytes())
                self.assertEqual(failure["status"], "failed")
                self.assertEqual(failure["last_success_at"], previous["collection"]["completed_at"])
                self.assertFalse(router.refresh_lock_path(path).exists())
                # S_IMODE includes sticky/setgid/setuid; masking with 0777
                # would hide exactly the regression this rollback must catch.
                self.assert_mode(path, mode)

    def initialize_organization(self, directory):
        config, mapping, model = fixture()
        state, output = directory / "state", directory / "public"
        with mock.patch.object(org, "collect", return_value=copy.deepcopy(model)):
            self.assertTrue(org.refresh(config, mapping, state, output, "abc", exporter=fake_exporter))
        return config, mapping, model, state, output

    def test_real_organization_refresh_repairs_stable_hierarchy_without_retimestamping_observations(self):
        config, mapping, model, state, output = self.initialize_organization(self.root)
        hierarchy = state / "hierarchy.mmd"
        hierarchy.chmod(0o644)
        private_before = {p.name: p.read_bytes() for p in state.iterdir()
                          if p.is_file() and p.name != "status.json"}
        status_before = json.loads((state / "status.json").read_bytes())
        public_before = {p.name: p.read_bytes() for p in output.iterdir()}
        with mock.patch.object(org, "collect", return_value=copy.deepcopy(model)):
            # The return value describes public artifact changes; private mode
            # repair must also happen when that public bundle is unchanged.
            self.assertFalse(org.refresh(config, mapping, state, output, "abc", exporter=fake_exporter))
        self.assertEqual({p.name: p.read_bytes() for p in state.iterdir()
                          if p.is_file() and p.name != "status.json"},
                         private_before)
        status_after = json.loads((state / "status.json").read_bytes())
        self.assertEqual(status_after, {**status_before, "changed": False})
        self.assertEqual({p.name: p.read_bytes() for p in output.iterdir()}, public_before)
        self.assert_mode(hierarchy, 0o600)
        for name in ("model.json", "routing-snapshot.json"):
            self.assertFalse(router.refresh_lock_path(state / name).exists())

    def test_later_organization_storage_failure_restores_original_bytes_and_modes(self):
        replace = router.os.replace
        for mode in (0o400, 0o644, 0o1644):
            with self.subTest(original_hierarchy_mode=oct(mode)):
                directory = self.root / oct(mode)
                config, mapping, model, state, output = self.initialize_organization(directory)
                (state / "model.json").chmod(0o400)
                (state / "hierarchy.mmd").chmod(mode)
                (state / "routing-snapshot.json").chmod(0o640)
                names = ("model.json", "hierarchy.mmd", "routing-snapshot.json")
                originals = {name: ((state / name).read_bytes(),
                                    stat.S_IMODE((state / name).stat().st_mode)) for name in names}
                public_before = {p.name: p.read_bytes() for p in output.iterdir()}
                updated = copy.deepcopy(model)
                updated["observation"]["completed_at"] = "2026-01-01T12:00:31Z"
                updated["routing"]["collection"].update(
                    started_at="2026-01-01T12:00:30Z", completed_at="2026-01-01T12:00:31Z",
                    content_verified_at="2026-01-01T12:00:31Z")
                seal(updated["routing"], config)
                injected = []
                backups_seen = []

                def fail_later_install(source, destination):
                    if Path(destination) == state / "routing-snapshot.json" and not injected:
                        injected.append(True)
                        # Confirm exact originals remain privately recoverable
                        # after the stable hierarchy write and before rollback.
                        for name in names:
                            for backup in state.glob(".refresh-*/" + name):
                                backups_seen.append((name, backup.read_bytes(),
                                                     stat.S_IMODE(backup.stat().st_mode),
                                                     stat.S_IMODE(backup.parent.stat().st_mode)))
                        raise OSError("synthetic later transaction failure")
                    return replace(source, destination)

                with mock.patch.object(org, "collect", return_value=updated), \
                        mock.patch.object(router.os, "replace", side_effect=fail_later_install):
                    with self.assertRaisesRegex(OSError, "synthetic later transaction failure"):
                        org.refresh(config, mapping, state, output, "abc", exporter=fake_exporter)
                self.assertTrue(injected)
                self.assertEqual({item[0] for item in backups_seen}, set(names))
                for name, content, backup_mode, directory_mode in backups_seen:
                    self.assertEqual(content, originals[name][0])
                    self.assertEqual((backup_mode, directory_mode), (0o600, 0o700))
                for name, (content, original_mode) in originals.items():
                    self.assertEqual((state / name).read_bytes(), content)
                    self.assert_mode(state / name, original_mode)
                self.assertEqual({p.name: p.read_bytes() for p in output.iterdir()}, public_before)
                for name, key, expected in (
                    ("status.json", "last_success_at", model["observation"]["completed_at"]),
                    ("routing-status.json", "last_success_at", model["routing"]["collection"]["completed_at"]),
                ):
                    failure = json.loads((state / name).read_bytes())
                    self.assertEqual(failure["status"], "failed")
                    self.assertEqual(failure[key], expected)
                for name in ("model.json", "routing-snapshot.json"):
                    self.assertFalse(router.refresh_lock_path(state / name).exists())


if __name__ == "__main__":
    unittest.main()
