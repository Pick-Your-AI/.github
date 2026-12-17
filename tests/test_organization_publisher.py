"""Synthetic publication transport; specifically exercises retry after push."""
import os
import subprocess
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from automation import publish_organization as publisher


class PublisherTests(unittest.TestCase):
    def test_publication_branch_is_one_the_workflow_token_may_create(self):
        # The "Contributor boundary: branches" ruleset blocks branch creation
        # outside contrib/** for the Actions token (run 49983511922 failed here).
        self.assertTrue(publisher.BRANCH.startswith('contrib/'))

    def test_failed_validation_retries_same_run_with_bound(self):
        for attempt in (1, 3):
            calls = []
            def run(*args, **kwargs):
                calls.append(args)
                if args[:2] == ('git', 'rev-parse'): return 'same-head'
                if args[:2] == ('git', 'ls-remote'): return 'existing'
                if args[:3] == ('git', 'diff', '--name-only'): return publisher.OUTPUT + '/organization.json'
                if args[:3] == ('gh', 'pr', 'list'): return '[{"number":1}]'
                if args[:3] == ('gh', 'run', 'list'): return '[{"databaseId":123,"status":"completed","conclusion":"failure"}]'
                if args[:2] == ('gh', 'api'): return '{"run_attempt":' + str(attempt) + '}'
                return ''
            with tempfile.TemporaryDirectory() as tmp:
                with patch.dict(os.environ, {'GITHUB_REF': 'refs/heads/main', 'PYA_READ_TOKEN': 'synthetic', 'PYA_STATE': tmp, 'GITHUB_STEP_SUMMARY': str(Path(tmp, 'summary'))}):
                    with patch.object(publisher, 'run', side_effect=run), patch.object(publisher.org.router, 'read_json', return_value={}), patch.object(publisher.org, 'refresh', return_value=False):
                        if attempt == 3:
                            with self.assertRaisesRegex(RuntimeError, 'retry limit'):
                                publisher.main()
                        else:
                            publisher.main()
            self.assertEqual(any(c[:3] == ('gh', 'run', 'rerun') for c in calls), attempt < 3)

    def test_orphaned_branch_gets_pr_even_when_observation_unchanged(self):
        calls = []
        def run(*args, **kwargs):
            calls.append(args)
            if args[:3] == ('git', 'rev-parse', 'HEAD:governance'): return 'tree'
            if args[:2] == ('git', 'rev-parse'): return 'same-head'
            if args[:2] == ('git', 'ls-remote'): return 'existing'
            if args[:3] == ('git', 'diff', '--name-only'): return publisher.OUTPUT + '/organization.json'
            if args[:3] == ('gh', 'pr', 'list'): return '[]'
            if args[:3] == ('gh', 'run', 'list'): return '[]'
            return ''
        with tempfile.TemporaryDirectory() as tmp:
            with patch.dict(os.environ, {'GITHUB_REF': 'refs/heads/main', 'PYA_READ_TOKEN': 'synthetic', 'PYA_STATE': tmp, 'GITHUB_STEP_SUMMARY': str(Path(tmp, 'summary'))}):
                with patch.object(publisher, 'run', side_effect=run), patch.object(publisher.org.router, 'read_json', return_value={}), patch.object(publisher.org, 'refresh', return_value=False):
                    publisher.main()
        self.assertTrue(any(c[:3] == ('gh', 'pr', 'create') for c in calls))
        self.assertFalse(any('commit' in c for c in calls))
        self.assertTrue(any(c[:3] == ('gh', 'workflow', 'run') for c in calls))

    def test_never_executes_from_pr_ref(self):
        with patch.dict(os.environ, {'GITHUB_REF': 'refs/pull/123/merge'}), patch.object(publisher, 'run') as run:
            with self.assertRaises(RuntimeError): publisher.main()
            run.assert_not_called()

    def test_moved_default_branch_rejected_before_collection(self):
        def run(*args):
            return 'before' if args == ('git', 'rev-parse', 'HEAD') else 'after'
        with patch.dict(os.environ, {'GITHUB_REF': 'refs/heads/main'}), patch.object(publisher, 'run', side_effect=run), patch.object(publisher.org.router, 'read_json', return_value={}), patch.object(publisher.org, 'refresh') as refresh:
            with self.assertRaises(RuntimeError): publisher.main()
            refresh.assert_not_called()

    def test_failure_diagnostics_are_actionable_and_redact_payloads(self):
        failure = subprocess.CalledProcessError(3, ['gh', 'api', 'SYNTHETIC_SECRET'], stderr='SYNTHETIC_SECRET')
        detail = publisher.failure_detail(failure)
        self.assertEqual(detail, 'gh exited with status 3')
        self.assertNotIn('SYNTHETIC_SECRET', detail)
        self.assertEqual(publisher.failure_detail(RuntimeError('SYNTHETIC_SECRET')), 'RuntimeError')

class DiscordLayoutPublication(unittest.TestCase):
    def test_publisher_passes_the_committed_layout_to_refresh(self):
        layout = {'synthetic': 'layout'}
        def read_json(path):
            return layout if str(path).endswith(publisher.DISCORD_LAYOUT) else {}
        def run(*args, **kwargs):
            if args[:2] == ('git', 'rev-parse'):
                return 'same'
            if args[:2] == ('git', 'ls-remote'):
                return ''
            return ''
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {'GITHUB_REF': 'refs/heads/main', 'PYA_READ_TOKEN': 'synthetic', 'PYA_STATE': tmp, 'GITHUB_STEP_SUMMARY': os.path.join(tmp, 'summary')}), \
                patch.object(publisher, 'run', side_effect=run), patch.object(publisher.org.router, 'read_json', side_effect=read_json), \
                patch.object(publisher.org, 'refresh', return_value=False) as refresh:
            publisher.main()
        self.assertIs(refresh.call_args.args[7], layout)

    def test_missing_layout_fails_before_collection(self):
        def read_json(path):
            if str(path).endswith(publisher.DISCORD_LAYOUT):
                raise FileNotFoundError(path)
            return {}
        with patch.dict(os.environ, {'GITHUB_REF': 'refs/heads/main'}), patch.object(publisher.org.router, 'read_json', side_effect=read_json), \
                patch.object(publisher.org, 'refresh') as refresh, self.assertRaises(FileNotFoundError):
            publisher.main()
        refresh.assert_not_called()
