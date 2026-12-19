"""The refresh workflow's triggers, gate and serialization (#100)."""
from pathlib import Path
import unittest

WORKFLOW = Path(__file__).resolve().parents[1] / '.github/workflows/organization-refresh.yml'


class RefreshWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.text = WORKFLOW.read_text(encoding='utf-8')
        self.lines = [line.split('#', 1)[0].rstrip() for line in self.text.splitlines()]

    def test_hourly_schedule_and_manual_recovery(self):
        self.assertIn("    - cron: '23 * * * *'", self.lines)
        self.assertEqual(sum('cron:' in line for line in self.lines), 1)
        self.assertIn('  workflow_dispatch:', self.lines)

    def test_no_push_or_pull_request_trigger(self):
        for trigger in ('  push:', '  pull_request:', '  pull_request_target:'):
            self.assertNotIn(trigger, self.lines)

    def test_runs_are_serialized_without_cancelling(self):
        self.assertIn('  group: organization-refresh', self.lines)
        self.assertIn('  cancel-in-progress: false', self.lines)

    def test_every_run_is_gated_on_main_and_activation(self):
        gate = next(line for line in self.lines if line.strip().startswith('if:'))
        self.assertIn("github.ref == 'refs/heads/main'", gate)
        self.assertIn("vars.ORG_DIRECTORY_ACTIVATION_APPROVED == 'true'", gate)
        self.assertIn('    environment: organization-collector', self.lines)


if __name__ == '__main__':
    unittest.main()
