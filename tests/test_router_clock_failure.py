"""Offline regressions for failure freshness when the wall clock moves backward."""
import copy
import datetime as dt
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from test_router import policy, router, seal, snapshot


class ClockFailureTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.path, self.status = self.root / "snapshot.json", self.root / "status.json"
        self.config = policy()
        self.old = snapshot(self.config)
        self.original = (json.dumps(self.old, indent=1) + "\n\n").encode()
        self.path.write_bytes(self.original)
        self.path.chmod(0o400)

    def failed_refresh_after_backward_clock_step(self, attempted_at="2026-01-01T12:00:00Z"):
        error = router.APIError("synthetic-private-endpoint", "access_denied", 403)
        # The failure marker is produced by the real refresh transaction, not
        # fabricated by the test. The default attempt time precedes last-good
        # completion by one second to exercise a backward clock step.
        with mock.patch.object(router, "now", return_value=attempted_at), \
                mock.patch.object(router, "collect", side_effect=error):
            with self.assertRaises(router.APIError) as raised:
                router.refresh(self.config, self.path, self.status)
        self.assertIs(raised.exception, error)
        self.assertEqual(self.path.read_bytes(), self.original)
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o400)
        marker = router.read_json(self.status)
        self.assertEqual(marker["status"], "failed")
        self.assertEqual(marker["attempted_at"], attempted_at)
        self.assertEqual(marker["last_success_at"], "2026-01-01T12:00:01Z")
        self.assertNotIn("synthetic-private-endpoint", self.status.read_text())
        self.assertFalse(router.refresh_lock_path(self.path).exists())
        return self.status.read_bytes()

    def test_real_failed_refresh_cannot_be_current_after_one_second_clock_reversal(self):
        self.failed_refresh_after_backward_clock_step()
        # This instant is inside the resolver's permitted future-clock tolerance.
        # A safe refusal is acceptable; a current route with recipients is not.
        try:
            cached = router.read_cached_snapshot(self.path, self.status)
            result = router.resolve(self.config, cached, "ExampleOrg/example", max_age_seconds=60,
                                    at=dt.datetime(2026, 1, 1, 12, 0, tzinfo=dt.timezone.utc))
        except router.RoutingError:
            return
        self.assertEqual(result["freshness"]["status"], "refresh_failed")
        self.assertTrue(all(not stage["recipients"] for stage in result["levels"]))
        self.assertEqual(result["freshness"]["last_verified_at"], "2026-01-01T12:00:01Z")

    def test_old_failure_marker_does_not_poison_genuinely_later_success(self):
        failed_marker = self.failed_refresh_after_backward_clock_step()
        later = copy.deepcopy(self.old)
        later["collection"].update(started_at="2026-01-01T12:00:10Z",
                                   completed_at="2026-01-01T12:00:11Z",
                                   content_verified_at="2026-01-01T12:00:11Z")
        later["teams"][0]["name"] = "Later synthetic observation"
        seal(later, self.config)
        with mock.patch.object(router, "collect", return_value=later):
            router.refresh(self.config, self.path, self.status)
        self.assertEqual(router.read_json(self.status)["status"], "complete")
        self.assertFalse(router.refresh_lock_path(self.path).exists())
        # A retained/copied old failure sidecar must be associated with its
        # failed observation, rather than suppress every future successful read.
        self.status.write_bytes(failed_marker)
        cached = router.read_cached_snapshot(self.path, self.status)
        result = router.resolve(self.config, cached, "ExampleOrg/example", max_age_seconds=60,
                                at=dt.datetime(2026, 1, 1, 12, 0, 12, tzinfo=dt.timezone.utc))
        self.assertEqual(result["freshness"]["status"], "current")
        self.assertTrue(any(stage["recipients"] for stage in result["levels"]))

    def test_malformed_failure_marker_refuses_without_returning_cached_recipients(self):
        self.status.write_text(router.dump({"schema_version": 1, "status": "failed",
                                           "attempted_at": "invalid-private-value",
                                           "last_success_at": "2026-01-01T12:00:01Z"}))
        with self.assertRaises(router.RoutingError) as raised:
            router.read_cached_snapshot(self.path, self.status)
        self.assertNotIn("invalid-private-value", str(raised.exception))
        self.assertEqual(self.path.read_bytes(), self.original)

    def test_failure_marker_from_old_generation_cannot_poison_success_after_clock_correction(self):
        # Attempt time alone cannot establish which successful observation a
        # failure belongs to: a later success can finish at an earlier wall time.
        failed_marker = self.failed_refresh_after_backward_clock_step("2026-01-01T12:00:30Z")
        for changed in (False, True):
            with self.subTest(changed_content=changed):
                later = copy.deepcopy(self.old)
                later["collection"].update(started_at="2026-01-01T12:00:10Z",
                                           completed_at="2026-01-01T12:00:11Z",
                                           content_verified_at="2026-01-01T12:00:11Z")
                if changed:
                    later["teams"][0]["name"] = "Changed observation after clock correction"
                seal(later, self.config)
                with mock.patch.object(router, "collect", return_value=later):
                    router.refresh(self.config, self.path, self.status)
                self.assertEqual(router.read_json(self.status)["status"], "complete")
                self.assertFalse(router.refresh_lock_path(self.path).exists())
                self.assertEqual(router.read_json(self.path)["collection"]["completed_at"],
                                 "2026-01-01T12:00:11Z")
                if not changed:
                    self.assertEqual(router.read_json(self.path)["collection"]["content_sha256"],
                                     self.old["collection"]["content_sha256"])
                else:
                    self.assertNotEqual(router.read_json(self.path)["collection"]["content_sha256"],
                                        self.old["collection"]["content_sha256"])
                self.status.write_bytes(failed_marker)
                cached = router.read_cached_snapshot(self.path, self.status)
                result = router.resolve(self.config, cached, "ExampleOrg/example", max_age_seconds=60,
                                        at=dt.datetime(2026, 1, 1, 12, 0, 12, tzinfo=dt.timezone.utc))
                self.assertEqual(result["freshness"]["status"], "current")
                self.assertTrue(any(stage["recipients"] for stage in result["levels"]))

    def test_legacy_organization_failure_marker_with_later_model_timestamp_still_fails_closed(self):
        # Older organization writers recorded model completion as last_success,
        # although the embedded routing observation finished a second earlier.
        legacy = {"schema_version": 1, "status": "failed", "attempted_at": "2026-01-01T12:00:03Z",
                  "last_success_at": "2026-01-01T12:00:02Z",
                  "errors": [{"category": "organization_refresh_failed", "http_status": None}]}
        self.status.write_text(router.dump(legacy))
        try:
            cached = router.read_cached_snapshot(self.path, self.status)
            result = router.resolve(self.config, cached, "ExampleOrg/example", max_age_seconds=60,
                                    at=dt.datetime(2026, 1, 1, 12, 0, 4, tzinfo=dt.timezone.utc))
        except router.RoutingError:
            return
        self.assertEqual(result["freshness"]["status"], "refresh_failed")
        self.assertTrue(all(not stage["recipients"] for stage in result["levels"]))

    def test_malformed_explicit_snapshot_generation_refuses_instead_of_falling_back_to_legacy(self):
        valid_time = self.old["collection"]["completed_at"]
        valid_digest = self.old["collection"]["content_sha256"]
        invalid_generations = (
            "synthetic-private-generation", [], False, 1, {},
            {"completed_at": valid_time},
            {"content_sha256": valid_digest},
            {"completed_at": "synthetic-private-generation", "content_sha256": valid_digest},
            {"completed_at": valid_time, "content_sha256": "synthetic-private-generation"},
            {"completed_at": valid_time, "content_sha256": valid_digest, "extra": "synthetic-private-generation"},
        )
        for generation in invalid_generations:
            with self.subTest(generation=generation):
                self.status.write_text(router.dump({
                    "schema_version": 1, "status": "failed", "attempted_at": "2026-01-01T12:00:03Z",
                    "last_success_at": valid_time, "snapshot_generation": generation,
                    "errors": [{"category": "refresh_failed", "http_status": None}]}))
                with self.assertRaises(router.RoutingError) as raised:
                    router.read_cached_snapshot(self.path, self.status)
                self.assertNotIn("synthetic-private-generation", str(raised.exception))
                self.assertEqual(self.path.read_bytes(), self.original)


if __name__ == "__main__":
    unittest.main()
