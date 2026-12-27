import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from governance import pullfrog_scope as scope  # noqa: E402
from governance import router  # noqa: E402

ALLOW_ALL = {'enabled': True, 'allowed_actions': 'all', 'sha_pinning_required': False}
PINNED = 'pullfrog/pullfrog@5925b5b60b78ecc44c906da3128ba015806694a8'
WF = '.github/workflows/pullfrog.yml'


def repo(rid, name, visibility='public', workflows=None, actions=None, runs=None, archived=False):
    return {'id': rid, 'name': name, 'full_name': 'Org/' + name, 'visibility': visibility, 'archived': archived,
            'workflows': {WF: ['actions/checkout@v6', 'pullfrog/pullfrog@v0']} if workflows is None else workflows,
            'actions': actions or ALLOW_ALL, 'pullfrog_runs_since': runs}


def observation(repos, selection='selected', enrolled=None):
    return {'schema_version': 1, 'observed_at': '2026-12-14T00:00:00Z', 'organization': 'Org',
            'installation': {'id': 1, 'repository_selection': selection, 'suspended': False},
            'enrolled': enrolled, 'enrolled_source': 'api' if enrolled is not None else 'unverified',
            'run_since': '2026-12-07', 'repositories': repos}


def codes(findings):
    return sorted((f['code'], f['repository']) for f in findings)


EXCEPTION = {200: {'repository_id': 200, 'name': 'SYNTHETIC_PRIVATE_OK', 'decision': 'owner receipt'}}


class EvaluateTests(unittest.TestCase):
    def base(self):
        return [repo(1, 'site'), repo(200, 'SYNTHETIC_PRIVATE_OK', 'private'),
                repo(300, 'SYNTHETIC_PRIVATE_NO', 'private', workflows={})]

    def test_selected_scope_with_public_and_exception_passes(self):
        obs = observation(self.base(), enrolled=['site', 'SYNTHETIC_PRIVATE_OK'])
        findings = scope.evaluate(obs, EXCEPTION)
        self.assertEqual(findings, [])
        self.assertEqual(scope.exit_status(obs, findings), 0)

    def test_all_repositories_selection_fails(self):
        obs = observation(self.base(), selection='all')
        findings = scope.evaluate(obs, EXCEPTION)
        self.assertIn(('installation_selects_all_repositories', None), codes(findings))
        self.assertEqual(scope.exit_status(obs, findings), 1)

    def test_new_private_repository_silently_enrolled_fails(self):
        repos = self.base() + [repo(400, 'SYNTHETIC_NEW_PRIVATE', 'private')]
        obs = observation(repos, enrolled=['site', 'SYNTHETIC_PRIVATE_OK', 'SYNTHETIC_NEW_PRIVATE'])
        self.assertIn(('private_enrolled_without_exception', 'SYNTHETIC_NEW_PRIVATE'), codes(scope.evaluate(obs, EXCEPTION)))

    def test_new_private_repository_workflow_and_runs_flag_without_list(self):
        repos = self.base() + [repo(400, 'SYNTHETIC_NEW_PRIVATE', 'private', runs=2)]
        found = codes(scope.evaluate(observation(repos), EXCEPTION))
        self.assertIn(('private_runs_without_exception', 'SYNTHETIC_NEW_PRIVATE'), found)
        self.assertIn(('private_workflow_without_exception', 'SYNTHETIC_NEW_PRIVATE'), found)

    def test_dormant_workflow_is_warning_only(self):
        repos = self.base() + [repo(400, 'SYNTHETIC_DORMANT', 'private', runs=0)]
        obs = observation(repos, enrolled=['site', 'SYNTHETIC_PRIVATE_OK'])
        findings = scope.evaluate(obs, EXCEPTION)
        self.assertEqual(codes(findings), [('private_workflow_without_exception', 'SYNTHETIC_DORMANT')])
        self.assertEqual(scope.exit_status(obs, findings), 0)

    def test_confirmed_exception_removed_and_public_missing_fail(self):
        obs = observation(self.base(), enrolled=[])
        found = codes(scope.evaluate(obs, EXCEPTION))
        self.assertIn(('exception_not_enrolled', 'SYNTHETIC_PRIVATE_OK'), found)
        self.assertIn(('public_not_enrolled', 'site'), found)

    def test_unverified_list_is_incomplete_not_pass(self):
        obs = observation(self.base())
        findings = scope.evaluate(obs, EXCEPTION)
        self.assertEqual(findings, [])
        self.assertEqual(scope.exit_status(obs, findings), 3)

    def test_public_repository_without_workflow_fails_and_archived_is_ignored(self):
        repos = [repo(1, 'site', workflows={}), repo(2, 'old', workflows={}, archived=True)]
        self.assertEqual(codes(scope.evaluate(observation(repos, enrolled=['site']), {})),
                         [('expected_without_workflow', 'site')])

    def test_exception_for_missing_repository_fails_without_name(self):
        findings = scope.evaluate(observation([repo(1, 'site')], enrolled=['site']), EXCEPTION)
        self.assertEqual([(f['code'], f['repository'], f['private']) for f in findings],
                         [('exception_repository_missing', None, True)])


class ActionsPolicyTests(unittest.TestCase):
    def selected(self, patterns, sha=False):
        return {'enabled': True, 'allowed_actions': 'selected', 'sha_pinning_required': sha,
                'github_owned_allowed': True, 'patterns_allowed': patterns}

    def test_selected_allowlist_must_cover_workflow_ref(self):
        r = repo(1, 'site', workflows={WF: ['actions/checkout@v6', 'pullfrog/pullfrog@v0']}, actions=self.selected([PINNED]))
        self.assertEqual(codes(scope.evaluate(observation([r], enrolled=['site']), {})),
                         [('workflow_action_not_allowed', 'site')])
        r['actions'] = self.selected([PINNED, 'pullfrog/pullfrog@v0'])
        self.assertEqual(scope.evaluate(observation([r], enrolled=['site']), {}), [])

    def test_sha_pinning_requires_every_action_pinned(self):
        r = repo(1, 'site', workflows={WF: ['actions/checkout@v6', PINNED]}, actions=self.selected([PINNED], sha=True))
        self.assertEqual(codes(scope.evaluate(observation([r], enrolled=['site']), {})),
                         [('workflow_action_not_allowed', 'site')])
        r['workflows'] = {WF: ['actions/checkout@' + 'a' * 40, PINNED]}
        self.assertEqual(scope.evaluate(observation([r], enrolled=['site']), {}), [])

    def test_wildcard_pattern(self):
        self.assertTrue(scope._ref_allowed('pullfrog/pullfrog@v0', self.selected(['pullfrog/*'])))
        self.assertFalse(scope._ref_allowed('other/action@v1', self.selected(['pullfrog/*'])))


class ReviewFollowUpTests(unittest.TestCase):
    def test_runs_flag_even_after_workflow_removed(self):
        r = repo(400, 'SYNTHETIC_GONE', 'private', workflows={}, runs=1)
        self.assertEqual(codes(scope.evaluate(observation([r], enrolled=[]), {})),
                         [('private_runs_without_exception', 'SYNTHETIC_GONE')])

    def test_allowlist_semantics(self):
        sel = lambda p, sha=False: {'enabled': True, 'allowed_actions': 'selected', 'sha_pinning_required': sha,
                                    'github_owned_allowed': False, 'patterns_allowed': p}
        self.assertTrue(scope._ref_allowed('pullfrog/pullfrog@v0', sel(['pullfrog/pullfrog'])))
        self.assertFalse(scope._ref_allowed('pullfrog/pullfrog@v0', sel(['pullfrog/*', '!pullfrog/pullfrog@*'])))
        self.assertFalse(scope._ref_allowed('a/b/c@v1', sel(['a/*@v1'])))
        self.assertTrue(scope._ref_allowed('a/b/c@v1', sel(['a/**@v1'])))
        self.assertTrue(scope._ref_allowed('o/r/.github/workflows/x.yml@v1', sel(['o/r/.github/workflows/x.yml@v1'], sha=True)))

    def test_unpinned_allowlist_matches_slashed_refs_without_widening_action_path(self):
        sel = lambda p: {'enabled': True, 'allowed_actions': 'selected', 'sha_pinning_required': False,
                         'github_owned_allowed': False, 'patterns_allowed': p}
        self.assertTrue(scope._ref_allowed('pullfrog/pullfrog@release/v1', sel(['pullfrog/pullfrog'])))
        self.assertTrue(scope._ref_allowed('pullfrog/pullfrog@refs/heads/main', sel(['pullfrog/pullfrog'])))
        self.assertTrue(scope._ref_allowed('actions/checkout@releases/v4', sel(['actions/checkout'])))
        self.assertTrue(scope._ref_allowed('pullfrog/pullfrog@release/v1', sel(['pullfrog/*'])))
        self.assertTrue(scope._ref_allowed('pullfrog/pullfrog/sub@release/v1', sel(['pullfrog/**'])))
        self.assertFalse(scope._ref_allowed('pullfrog/pullfrog@release/v1', sel(['pullfrog/*', '!pullfrog/pullfrog'])))
        self.assertFalse(scope._ref_allowed('pullfrog/pullfrog/subaction@v1', sel(['pullfrog/pullfrog'])))
        self.assertFalse(scope._ref_allowed('pullfrog/pullfrog/sub@v1', sel(['pullfrog/pullfrog'])))
        self.assertFalse(scope._ref_allowed('pullfrog/pullfrog/sub@v1', sel(['pullfrog/*'])))
        self.assertFalse(scope._ref_allowed('pullfrog/pullfrog@', sel(['pullfrog/pullfrog'])))
        self.assertFalse(scope._ref_allowed('pullfrog/pullfrog', sel(['pullfrog/pullfrog'])))
        self.assertFalse(scope._ref_allowed('pullfrog/pullfrog@', sel(['pullfrog/*'])))
        self.assertFalse(scope._ref_allowed('@v1', sel(['*'])))
        self.assertTrue(scope._ref_allowed('pullfrog/pullfrog@release/v1', sel(['pullfrog/pullfrog@release/*'])))
        self.assertFalse(scope._ref_allowed('pullfrog/pullfrog@release/v1/rc1', sel(['pullfrog/pullfrog@release/*'])))
        self.assertTrue(scope._ref_allowed('pullfrog/pullfrog@release/v1/rc1', sel(['pullfrog/pullfrog@release/**'])))

        r = repo(1, 'site', workflows={WF: ['actions/checkout@releases/v4', 'pullfrog/pullfrog@release/v1']},
                 actions=sel(['actions/checkout', 'pullfrog/pullfrog']))
        self.assertEqual(scope.evaluate(observation([r], enrolled=['site']), {}), [])

    def test_api_error_never_prints_private_endpoint(self):
        class API:
            def get(self, endpoint):
                raise router.APIError('repos/Org/SYNTHETIC_PRIVATE/actions/permissions', 'access_denied', 403)
        import contextlib, io
        with tempfile.TemporaryDirectory() as tmp:
            exc = Path(tmp, 'e.json')
            exc.write_text(json.dumps({'schema_version': 1, 'private_exceptions': []}))
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                self.assertEqual(scope.main(['check', '--exceptions', str(exc)], api=API()), 2)
            self.assertNotIn('SYNTHETIC', err.getvalue())
            self.assertIn('access_denied (HTTP 403)', err.getvalue())

    def test_report_cannot_overwrite_inputs_and_is_private(self):
        with tempfile.TemporaryDirectory() as tmp:
            exc = Path(tmp, 'e.json')
            original = json.dumps({'schema_version': 1, 'private_exceptions': []})
            exc.write_text(original)
            self.assertEqual(scope.main(['check', '--exceptions', str(exc), '--private-report', str(exc)], api=object()), 2)
            self.assertEqual(exc.read_text(), original)

    def test_report_refused_in_missing_directory_inside_worktree(self):
        with tempfile.TemporaryDirectory() as tmp:
            exc = Path(tmp, 'e.json')
            exc.write_text(json.dumps({'schema_version': 1, 'private_exceptions': []}))
            inside = Path(__file__).resolve().parents[1] / 'no-such-dir' / 'r.json'
            cwd = os.getcwd()
            try:
                os.chdir(tmp)
                self.assertEqual(scope.main(['check', '--exceptions', str(exc), '--private-report', str(inside)], api=object()), 2)
            finally:
                os.chdir(cwd)
            self.assertFalse(inside.parent.exists())

    def test_impossible_runs_since_date_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            exc = Path(tmp, 'e.json')
            exc.write_text(json.dumps({'schema_version': 1, 'private_exceptions': []}))
            for bad in ('2026-02-30', '2026-13-45T00:00:00Z'):
                self.assertEqual(scope.main(['check', '--exceptions', str(exc), '--runs-since', bad], api=object()), 2)


class OutputTests(unittest.TestCase):
    def test_summary_never_names_private_repositories(self):
        repos = [repo(1, 'site'), repo(200, 'SYNTHETIC_PRIVATE_OK', 'private', workflows={}),
                 repo(400, 'SYNTHETIC_NEW_PRIVATE', 'private', runs=1)]
        obs = observation(repos, selection='all')
        text = scope.summary(obs, EXCEPTION, scope.evaluate(obs, EXCEPTION))
        self.assertNotIn('SYNTHETIC', text)
        self.assertIn('FAIL installation_selects_all_repositories', text)
        self.assertIn('private_runs_without_exception: 1 private', text)

    def test_summary_does_not_double_subtract_public_repository_in_exceptions(self):
        pub_exception = {1: {'repository_id': 1, 'name': 'site', 'decision': 'owner receipt'}}
        obs = observation([repo(1, 'site')], enrolled=['site'])
        findings = scope.evaluate(obs, pub_exception)
        text = scope.summary(obs, pub_exception, findings)
        self.assertIn('Expected: 1 public repositories and 1 recorded private exceptions; 0 private repositories excluded', text)
        self.assertIn('WARN exception_repository_is_public: site', text)

        mixed_exceptions = {**pub_exception, **EXCEPTION}
        mixed_repos = [repo(1, 'site'), repo(200, 'SYNTHETIC_PRIVATE_OK', 'private'),
                       repo(300, 'SYNTHETIC_PRIVATE_EXCLUDED', 'private', workflows={})]
        mixed_obs = observation(mixed_repos, enrolled=['site', 'SYNTHETIC_PRIVATE_OK'])
        mixed_text = scope.summary(mixed_obs, mixed_exceptions, scope.evaluate(mixed_obs, mixed_exceptions))
        self.assertIn('Expected: 1 public repositories and 2 recorded private exceptions; 1 private repositories excluded', mixed_text)
        self.assertNotIn('SYNTHETIC', mixed_text)

    def test_exception_record_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, 'x.json')
            for bad in ({'schema_version': 2, 'private_exceptions': []},
                        {'schema_version': True, 'private_exceptions': []},
                        {'schema_version': False, 'private_exceptions': []},
                        {'schema_version': 1.0, 'private_exceptions': []},
                        {'schema_version': '1', 'private_exceptions': []},
                        {'schema_version': 1, 'private_exceptions': [{'repository_id': True, 'decision': 'x'}]},
                        {'schema_version': 1, 'private_exceptions': [{'repository_id': '5', 'decision': 'x'}]},
                        {'schema_version': 1, 'private_exceptions': [{'repository_id': 5}]},
                        {'schema_version': 1, 'private_exceptions': [{'repository_id': 5, 'decision': 'x'}] * 2}):
                path.write_text(json.dumps(bad))
                with self.assertRaises(router.RoutingError):
                    scope.read_exceptions(path)

    def test_offline_evaluate_entry_point(self):
        with tempfile.TemporaryDirectory() as tmp:
            exc, obs = Path(tmp, 'e.json'), Path(tmp, 'o.json')
            exc.write_text(json.dumps({'schema_version': 1, 'private_exceptions': list(EXCEPTION.values())}))
            obs.write_text(json.dumps(observation([repo(1, 'site')], selection='all')))
            self.assertEqual(scope.main(['evaluate', '--observation', str(obs), '--exceptions', str(exc)]), 1)

    def test_private_report_refused_inside_worktree(self):
        with tempfile.TemporaryDirectory() as tmp:
            exc = Path(tmp, 'e.json')
            exc.write_text(json.dumps({'schema_version': 1, 'private_exceptions': []}))
            inside = Path(__file__).resolve().parents[1] / 'private-report.json'
            self.assertEqual(scope.main(['check', '--exceptions', str(exc), '--private-report', str(inside)], api=object()), 2)
            self.assertFalse(inside.exists())


class CollectTests(unittest.TestCase):
    def test_runs_since_time_is_encoded_and_validated(self):
        seen = []

        class API:
            def get(self, endpoint):
                seen.append(endpoint)
                if endpoint == 'orgs/Org':
                    return {'login': 'Org', 'id': 9}
                if endpoint.startswith('orgs/Org/installations'):
                    return {'total_count': 0, 'installations': []}
                if endpoint.endswith('workflows?per_page=100'):
                    return {'workflows': [{'id': 11, 'path': WF, 'state': 'active'}]}
                if '/contents/' in endpoint:
                    return {'content': 'dXNlczogcHVsbGZyb2cvcHVsbGZyb2dAdjAK'}
                if endpoint.endswith('actions/permissions'):
                    return ALLOW_ALL
                return {'total_count': 0}

            def pages(self, endpoint):
                return [{'id': 1, 'name': 'site', 'full_name': 'Org/site', 'visibility': 'public', 'archived': False}]

        scope.collect(API(), 'Org', '2026-12-14T20:37:05Z')
        self.assertIn('repos/Org/site/actions/workflows/11/runs?per_page=1&created=%3E%3D2026-12-14T20%3A37%3A05Z', seen)
        with tempfile.TemporaryDirectory() as tmp:
            exc = Path(tmp, 'e.json')
            exc.write_text(json.dumps({'schema_version': 1, 'private_exceptions': []}))
            self.assertEqual(scope.main(['check', '--exceptions', str(exc), '--runs-since', 'yesterday'], api=API()), 2)

    def test_collect_reads_selected_list_and_off_branch_workflow(self):
        class FakeAPI:
            def get(self, endpoint):
                table = {
                    'orgs/Org': {'login': 'Org', 'id': 9},
                    'orgs/Org/installations?per_page=100': {'total_count': 1, 'installations': [
                        {'id': 1, 'app_slug': 'pullfrog', 'repository_selection': 'selected', 'suspended_at': None}]},
                    'user/installations/1/repositories?per_page=100&page=1': {'repositories': [{'name': 'site'}]},
                    'repos/Org/site/actions/workflows?per_page=100': {'workflows': [
                        {'id': 11, 'path': WF, 'state': 'active'}, {'id': 12, 'path': '.github/workflows/pullfrog-gone.yml', 'state': 'active'},
                        {'id': 13, 'path': '.github/workflows/ci.yml', 'state': 'active'}]},
                    'repos/Org/site/contents/' + WF: {'content': 'dXNlczogcHVsbGZyb2cvcHVsbGZyb2dAdjAK'},
                    'repos/Org/site/actions/permissions': ALLOW_ALL,
                    'repos/Org/site/actions/workflows/11/runs?per_page=1&created=%3E%3D2026-12-07': {'total_count': 1},
                    'repos/Org/site/actions/workflows/12/runs?per_page=1&created=%3E%3D2026-12-07': {'total_count': 0},
                }
                if endpoint not in table:
                    raise router.APIError(endpoint, 'not_found_or_inaccessible', 404)
                return table[endpoint]

            def pages(self, endpoint):
                return [{'id': 1, 'name': 'site', 'full_name': 'Org/site', 'visibility': 'public', 'archived': False}]

        obs = scope.collect(FakeAPI(), 'Org', '2026-12-07')
        self.assertEqual(obs['enrolled'], ['site'])
        self.assertEqual(obs['repositories'][0]['workflows'], {WF: ['pullfrog/pullfrog@v0']})
        self.assertEqual(obs['repositories'][0]['pullfrog_runs_since'], 1)
        self.assertEqual(scope.evaluate(obs, {}), [])


if __name__ == '__main__':
    unittest.main()
