"""Synthetic repository lifecycle fixtures; no real repositories, people or decisions."""
import copy
import json
from pathlib import Path
import tempfile
import unittest

from governance import repository_lifecycle as lc
from governance import router

ORG = {'id': 900, 'login': 'Example'}
REF = 'https://github.com/Example/.github/issues/1'
POLICY = {'organization': ORG, 'repositories': [{'id': 1}]}
MAPPING = {'approved_public': {'repositories': [1]}}
INVENTORIES = {'brand_adopters': {'names': ['alpha'], 'ids': []},
               'vocabulary': {'codeowners_paths': ['vocab/alpha.yaml'], 'tracker_rows': ['alpha']}}


def record(rid, name, visibility='public', **changes):
    value = {'id': rid, 'name': name, 'aliases': [], 'visibility': visibility, 'purpose': 'Synthetic',
             'upstream': None, 'status': 'accepted', 'escalation': 'pending',
             'public_directory': 'excluded', 'tracking': {'mode': 'issue_only', 'projects': []},
             'brand': {'check': 'caller', 'release': 'not_vendor'},
             'vocabulary': {'state': 'exempt', 'path': None},
             'pending': [{'decision': 'Route', 'recipient': 'Owners', 'opened': '2026-01-01'}],
             'decision_refs': [REF], 'reviewed_at': '2026-01-01'}
    value.update(changes)
    return value


def registers():
    public = {'schema_version': 1, 'organization_id': 900, 'owner': 'Owners', 'decision_refs': [REF],
              'repositories': [record(1, 'alpha', escalation='policy', public_directory='approved', pending=[],
                                      tracking={'mode': 'project', 'projects': [5]},
                                      brand={'check': 'caller', 'release': 'adopter'},
                                      vocabulary={'state': 'handback', 'path': 'vocab/alpha.yaml'})]}
    private = {'schema_version': 1, 'organization_id': 900, 'owner': 'Owners', 'decision_refs': [REF],
               'repositories': [record(2, 'secret-ops', 'private')]}
    return public, private


class FakeAPI:
    """Serves a mutable synthetic organization through the collector interface."""

    def __init__(self):
        self.repos = [{'id': 1, 'name': 'alpha', 'visibility': 'public', 'archived': False, 'fork': False},
                      {'id': 2, 'name': 'secret-ops', 'visibility': 'private', 'archived': False, 'fork': False}]
        self.projects = [{'id': 'P5', 'number': 5, 'title': 'Board', 'public': True, 'closed': False, 'links': [1]}]
        self.coverage = []
        self.fail = False
        self.issues = []
        self.intake_private = True
        self.intake_visibility = 'private'
        self.lag = 0

    def get(self, endpoint):
        if self.fail:
            raise router.APIError(endpoint, 'api_failure', 502)
        if endpoint == 'orgs/Example':
            return {'id': 900, 'login': 'Example'}
        if endpoint == 'repos/Example/intake':
            return {'private': self.intake_private, 'visibility': self.intake_visibility}
        if endpoint.startswith('repos/Example/intake/issues?state=all&labels=repository-lifecycle'):
            # Simulates the listing lagging behind the newest `self.lag` issues.
            visible = self.issues[:len(self.issues) - self.lag] if self.lag else self.issues
            return copy.deepcopy(visible) if endpoint.endswith('page=1') else []
        if endpoint.startswith('repos/Example/intake/issues/'):
            number = int(endpoint.rsplit('/', 1)[1])
            found = [i for i in self.issues if i['number'] == number]
            if not found:
                raise router.APIError(endpoint, 'not_found', 404)
            return copy.deepcopy(found[0])
        raise AssertionError(endpoint)

    def pages(self, endpoint):
        if self.fail:
            raise router.APIError(endpoint, 'api_failure', 502)
        if endpoint == 'orgs/Example/repos':
            return copy.deepcopy(self.repos)
        if endpoint == 'repos/Example/intake/issues':
            return copy.deepcopy(self.issues)
        raise AssertionError(endpoint)

    def _call(self, args, resource):
        query = next(a for a in args if a.startswith('query='))
        empty = {'hasNextPage': False, 'endCursor': None}
        if 'InventoryProjects(' in query:
            nodes = [{k: p[k] for k in ('id', 'number', 'title', 'public', 'closed')} for p in self.projects]
            return {'data': {'organization': {'projectsV2': {'nodes': nodes, 'pageInfo': empty}}}}
        pid = next(a for a in args if a.startswith('id='))[3:]
        links = next(p['links'] for p in self.projects if p['id'] == pid)
        return {'data': {'node': {'repositories': {'nodes': [{'databaseId': i} for i in links], 'pageInfo': empty}}}}

    def writer(self, method, endpoint, fields):
        if method == 'POST':
            issue = {'id': len(self.issues) + 1000, 'number': len(self.issues) + 1, 'state': 'open',
                     'labels': [{'name': lab} for lab in fields['labels']], 'body': fields['body'], 'title': fields['title'],
                     'user': {'login': 'intake-app[bot]', 'type': 'Bot'}}
            self.issues.append(issue)
            return issue
        number = int(endpoint.rsplit('/', 1)[1])
        issue = next(i for i in self.issues if i['number'] == number)
        issue.update({k: v for k, v in fields.items() if k in ('body', 'state', 'title')})
        return issue


def event(action, rid=1, name='alpha'):
    return {'action': action, 'organization': {'id': 900}, 'repository': {'id': rid, 'name': name}}


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.state = Path(self.tmp.name) / 'state'
        self.public_out = Path(self.tmp.name) / 'public' / 'coverage.json'
        self.api = FakeAPI()
        self.public, self.private = registers()

    def tearDown(self):
        self.tmp.cleanup()

    def run_once(self, delivery=None, issue_store=True, private=True):
        store = lc.IssueStore(self.api, 'Example/intake', self.api.writer) if issue_store else None
        return lc.run(api=self.api, state=self.state, public_register=self.public,
                      private_register=self.private if private else None, policy=POLICY, mapping=MAPPING,
                      issue_store=store, public_output=self.public_out, delivery=delivery,
                      inventories=copy.deepcopy(INVENTORIES))

    def report(self):
        return router.read_json(self.state / 'lifecycle-report.json')

    def codes(self, rid):
        entry = next(e for e in self.report()['repositories'] if e['id'] == rid)
        return {f['code'] for f in entry['findings']}

    def test_clean_baseline_opens_nothing(self):
        result = self.run_once()
        self.assertEqual(result['summary']['unclassified'], 0)
        self.assertEqual(self.api.issues, [])
        self.assertEqual(self.codes(1), set())

    def test_create_event_opens_one_private_item(self):
        self.api.repos.append({'id': 3, 'name': 'new-thing', 'visibility': 'private', 'archived': False, 'fork': False})
        result = self.run_once(delivery=('d-1', 'repository', event('created', 3, 'new-thing')))
        self.assertEqual(result['intake'].get('created'), 2)  # ledger + issue store
        self.assertIn('unregistered', self.codes(3))
        self.assertEqual(len(self.api.issues), 1)
        self.assertIn('id=3 ', self.api.issues[0]['body'])
        self.assertNotIn('new-thing', self.api.issues[0]['title'])

    def test_duplicate_delivery_is_suppressed_and_poll_converges(self):
        self.api.repos.append({'id': 3, 'name': 'new-thing', 'visibility': 'private', 'archived': False, 'fork': False})
        delivery = ('d-1', 'repository', event('created', 3, 'new-thing'))
        self.run_once(delivery=delivery)
        self.assertEqual(self.run_once(delivery=delivery), {'status': 'duplicate_delivery'})
        poll = self.run_once()
        self.assertEqual(poll['intake'], {'unchanged': 2, 'none': 4})
        self.assertEqual(len(self.api.issues), 1)

    def test_reused_delivery_id_with_other_content_fails_closed(self):
        self.run_once(delivery=('d-1', 'repository', event('created', 1)))
        with self.assertRaises(lc.LifecycleError):
            self.run_once(delivery=('d-1', 'repository', event('deleted', 1)))

    def test_missed_event_is_caught_by_next_full_scan(self):
        self.run_once()
        # Repository created while no event arrived.
        self.api.repos.append({'id': 4, 'name': 'quiet', 'visibility': 'public', 'archived': False, 'fork': False})
        result = self.run_once()
        self.assertIn('unregistered', self.codes(4))
        self.assertEqual(len(self.api.issues), 1)
        self.assertEqual(result['summary']['unclassified'], 1)
        # A late event for the same change converges on the same item.
        self.run_once(delivery=('late', 'repository', event('created', 4, 'quiet')))
        self.assertEqual(len(self.api.issues), 1)

    def test_rename_keeps_one_item_and_resolves_with_alias(self):
        self.api.repos[1]['name'] = 'renamed-ops'
        self.run_once(delivery=('r-1', 'repository', event('renamed', 2, 'renamed-ops')))
        self.assertIn('renamed', self.codes(2))
        self.assertEqual(len(self.api.issues), 1)
        number = self.api.issues[0]['number']
        # Owner records the new name with the old as an alias; the same item resolves.
        self.private['repositories'][0].update({'name': 'renamed-ops', 'aliases': ['secret-ops']})
        self.run_once()
        self.assertNotIn('renamed', self.codes(2))
        self.assertEqual(len(self.api.issues), 1)
        self.assertEqual(self.api.issues[0]['number'], number)
        # Pending decision remains, but no actionable drift: item closes.
        self.assertEqual(self.api.issues[0]['state'], 'closed')

    def test_renamed_handback_path_needs_alias(self):
        public, _ = registers()
        public['repositories'][0]['vocabulary']['path'] = 'vocab/old-alpha.yaml'
        with self.assertRaises(lc.LifecycleError):
            lc.validate_register(public)
        public['repositories'][0]['aliases'] = ['old-alpha']
        lc.validate_register(public)

    def test_public_to_private_withdraws_from_projection(self):
        self.run_once()
        self.assertEqual([r['name'] for r in router.read_json(self.public_out)['repositories']], ['alpha'])
        self.api.repos[0]['visibility'] = 'private'
        self.run_once(delivery=('p-1', 'repository', event('privatized')))
        self.assertIn('public_to_private', self.codes(1))
        projection = router.read_json(self.public_out)
        self.assertEqual(projection['repositories'], [])
        self.assertEqual(projection['summary']['withheld'], 2)
        self.assertNotIn('alpha', json.dumps(projection))
        self.assertNotIn('secret-ops', json.dumps(projection))
        # The private intake item names it; the destination is private.
        self.assertIn('public_to_private', self.api.issues[0]['body'])

    def test_projection_never_names_private_repositories(self):
        self.api.repos.append({'id': 3, 'name': 'unlisted-private', 'visibility': 'private', 'archived': False, 'fork': False})
        self.run_once()
        text = self.public_out.read_text()
        self.assertNotIn('secret-ops', text)
        self.assertNotIn('unlisted-private', text)

    def test_failed_scan_keeps_last_good_report_and_projection(self):
        self.run_once()
        report, projection = (self.state / 'lifecycle-report.json').read_bytes(), self.public_out.read_bytes()
        self.api.fail = True
        with self.assertRaises(router.RoutingError):
            self.run_once(issue_store=False)
        self.assertEqual((self.state / 'lifecycle-report.json').read_bytes(), report)
        self.assertEqual(self.public_out.read_bytes(), projection)
        status = router.read_json(self.state / 'lifecycle-status.json')
        self.assertEqual(status['status'], 'failed')
        self.assertIsNotNone(status['last_success_at'])

    def test_deleted_repository_reported_only_from_complete_scan(self):
        self.api.repos.pop(1)
        self.run_once()
        self.assertEqual(self.codes(2), {'not_observed'})

    def test_missing_private_register_leaves_private_ids_unclassified(self):
        result = self.run_once(private=False, issue_store=False)
        self.assertIn('private_register_unavailable', self.codes(2))
        self.assertEqual(result['summary']['unclassified'], 1)

    def test_process_drift_is_reported(self):
        self.api.projects[0]['links'] = []
        inventories = {'brand_adopters': {'names': [], 'ids': []},
                       'vocabulary': {'codeowners_paths': [], 'tracker_rows': []}}
        report = lc.reconcile(lc.scan(self.api, 'Example', 900), self.public, self.private, POLICY, MAPPING, inventories)
        codes = {f['code'] for f in report['repositories'][0]['findings']}
        self.assertTrue({'project_unlinked', 'brand_release_missing', 'handback_owner_missing', 'handback_row_missing'} <= codes)

    def test_private_adopter_by_id_satisfies_release_scope(self):
        self.private['repositories'][0]['brand'] = {'check': 'caller', 'release': 'adopter'}
        inventories = copy.deepcopy(INVENTORIES)
        inventories['brand_adopters']['ids'] = [2]
        report = lc.reconcile(lc.scan(self.api, 'Example', 900), self.public, self.private, POLICY, MAPPING, inventories)
        self.assertNotIn('brand_release_missing', {f['code'] for f in report['repositories'][1]['findings']})

    def test_release_list_with_a_former_name_is_flagged(self):
        self.api.repos[0]['name'] = 'alpha-renamed'
        self.public['repositories'][0].update({'name': 'alpha-renamed', 'aliases': ['alpha']})
        report = lc.reconcile(lc.scan(self.api, 'Example', 900), self.public, self.private, POLICY, MAPPING, INVENTORIES)
        codes = {f['code'] for f in report['repositories'][0]['findings']}
        self.assertIn('brand_release_stale_name', codes)
        self.assertNotIn('renamed', codes)

    def test_register_rules(self):
        public, private = registers()
        with self.assertRaises(lc.LifecycleError):
            lc.validate_register(private, 'public')
        bad = copy.deepcopy(public)
        bad['repositories'].append(copy.deepcopy(bad['repositories'][0]))
        with self.assertRaises(lc.LifecycleError):
            lc.validate_register(bad)
        undecided = copy.deepcopy(public)
        undecided['repositories'][0].update({'tracking': {'mode': 'pending', 'projects': []}, 'pending': []})
        with self.assertRaises(lc.LifecycleError):
            lc.validate_register(undecided)
        both = copy.deepcopy(private)
        both['repositories'][0]['id'] = 1
        with self.assertRaises(lc.LifecycleError):
            lc.combined(public, both)

    def test_issue_store_refuses_public_destination(self):
        self.api.intake_private = False
        with self.assertRaises(lc.LifecycleError):
            lc.IssueStore(self.api, 'Example/intake', self.api.writer)

    def test_unsupported_events_fail_closed(self):
        ledger = lc.LedgerStore(Path(self.tmp.name) / 'l.json')
        for name, payload in (('push', event('created')), ('repository', event('starred')),
                              ('repository', {**event('created'), 'organization': {'id': 1}})):
            with self.assertRaises(lc.LifecycleError):
                lc.record_delivery(ledger, 'x', name, payload, 900)


class ReviewFixTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.state = Path(self.tmp.name) / 'state'
        self.out = Path(self.tmp.name) / 'coverage.json'
        self.api = FakeAPI()
        self.public, self.private = registers()

    def run_once(self, inventories, store=True):
        return lc.run(api=self.api, state=self.state, public_register=self.public, private_register=self.private,
                      policy=POLICY, mapping=MAPPING, public_output=self.out, inventories=copy.deepcopy(inventories),
                      issue_store=lc.IssueStore(self.api, 'Example/intake', self.api.writer) if store else None)

    def test_recurring_drift_reopens_the_closed_item(self):
        drift = copy.deepcopy(INVENTORIES)
        drift['brand_adopters']['names'] = []
        self.run_once(drift)
        self.assertEqual([i['state'] for i in self.api.issues], ['open'])
        self.run_once(INVENTORIES)
        self.assertEqual([i['state'] for i in self.api.issues], ['closed'])
        self.run_once(drift)
        self.assertEqual([i['state'] for i in self.api.issues], ['open'])

    def test_unavailable_inventory_keeps_open_findings(self):
        drift = copy.deepcopy(INVENTORIES)
        drift['brand_adopters']['names'] = []
        self.run_once(drift)
        report = (self.state / 'lifecycle-report.json').read_bytes()
        with self.assertRaises(lc.LifecycleError):
            self.run_once({'brand_adopters': None, 'vocabulary': INVENTORIES['vocabulary']})
        self.assertEqual([i['state'] for i in self.api.issues], ['open'])
        self.assertEqual((self.state / 'lifecycle-report.json').read_bytes(), report)

    def test_projection_write_failure_restores_report_and_ledger(self):
        self.run_once(INVENTORIES, store=False)
        before = {p: p.read_bytes() for p in (self.state / 'lifecycle-report.json', self.state / 'lifecycle-ledger.json', self.out)}
        self.api.repos[1]['name'] = 'renamed-ops'
        real = router.atomic_write
        def failing(path, content, private=False):
            if Path(path) == self.out:
                raise OSError('synthetic projection failure')
            return real(path, content, private=private)
        from unittest.mock import patch
        self.public['repositories'][0]['purpose'] = 'Changed so the projection is rewritten'
        with patch.object(lc.router, 'atomic_write', side_effect=failing):
            with self.assertRaises(OSError):
                self.run_once(INVENTORIES, store=False)
        self.assertEqual({p: p.read_bytes() for p in before}, before)

    def test_listing_lag_never_duplicates_items(self):
        drift = copy.deepcopy(INVENTORIES)
        drift['brand_adopters']['names'] = []
        self.api.repos.append({'id': 3, 'name': 'new-thing', 'visibility': 'private', 'archived': False, 'fork': False})
        self.run_once(drift)
        self.assertEqual(len(self.api.issues), 2)
        self.api.lag = 2  # the listing shows none of the items just created
        self.run_once(drift)
        self.assertEqual(len(self.api.issues), 2)

    def test_existing_duplicates_are_closed_in_favour_of_the_oldest(self):
        drift = copy.deepcopy(INVENTORIES)
        drift['brand_adopters']['names'] = []
        self.run_once(drift)
        original = copy.deepcopy(self.api.issues[0])
        self.api.writer('POST', 'repos/Example/intake/issues',
                        {'title': original['title'], 'body': original['body'], 'labels': ['repository-lifecycle']})
        self.run_once(drift)
        states = [(i['number'], i['state']) for i in self.api.issues]
        self.assertEqual(states, [(1, 'open'), (2, 'closed')])
        self.assertIn('duplicate of #1', self.api.issues[1]['title'])

    def test_success_status_rolls_back_with_outputs(self):
        self.run_once(INVENTORIES, store=False)
        status = self.state / 'lifecycle-status.json'
        before = {p: p.read_bytes() for p in (self.state / 'lifecycle-report.json', self.state / 'lifecycle-ledger.json', status)}
        self.api.repos[1]['name'] = 'renamed-ops'
        real = router.atomic_write
        def failing(path, content, private=False):
            if Path(path) == status and b'complete' in content.encode() if isinstance(content, str) else False:
                raise OSError('synthetic status failure')
            return real(path, content, private=private)
        from unittest.mock import patch
        with patch.object(lc.router, 'atomic_write', side_effect=failing):
            with self.assertRaises(OSError):
                self.run_once(INVENTORIES, store=False)
        for path in (self.state / 'lifecycle-report.json', self.state / 'lifecycle-ledger.json'):
            self.assertEqual(path.read_bytes(), before[path])
        failed = router.read_json(status)
        self.assertEqual(failed['status'], 'failed')
        self.assertEqual(failed['last_success_at'], router.read_json(self.state / 'lifecycle-report.json')['observed_at'])

    def test_failed_event_does_not_advance_the_ledger(self):
        self.run_once(INVENTORIES, store=False)
        ledger_before = router.read_json(self.state / 'lifecycle-ledger.json')
        self.api.repos.append({'id': 3, 'name': 'new-thing', 'visibility': 'private', 'archived': False, 'fork': False})
        real = router.atomic_write
        def failing(path, content, private=False):
            if Path(path) == self.out:
                raise OSError('synthetic projection failure')
            return real(path, content, private=private)
        from unittest.mock import patch
        with patch.object(lc.router, 'atomic_write', side_effect=failing):
            with self.assertRaises(OSError):
                lc.run(api=self.api, state=self.state, public_register=self.public, private_register=self.private,
                       policy=POLICY, mapping=MAPPING, public_output=self.out, inventories=copy.deepcopy(INVENTORIES),
                       delivery=('d-9', 'repository', event('created', 3, 'new-thing')))
        after = router.read_json(self.state / 'lifecycle-ledger.json')
        self.assertEqual(after['last_full_scan'], ledger_before['last_full_scan'])
        self.assertEqual(after['items'], ledger_before['items'])
        self.assertEqual(after['deliveries']['d-9']['state'], 'failed')

    def test_api_errors_are_redacted_for_public_logs(self):
        error = router.APIError('repos/Example/secret-ops/issues', 'access_denied', 403)
        self.assertEqual(lc.safe_detail(error), 'access_denied (HTTP 403)')
        self.assertNotIn('secret-ops', lc.safe_detail(error))

    def test_intake_reader_uses_the_intake_token(self):
        seen = {}
        def runner(args, **kwargs):
            seen.update(kwargs['env'])
            class R:
                returncode, stdout, stderr = 0, '{"private": true}', ''
            return R()
        from unittest.mock import patch
        with patch.dict('os.environ', {'GH_TOKEN': 'synthetic-read', 'PYA_INTAKE_TOKEN': 'synthetic-write'}):
            lc.intake_reader(runner=runner).get('repos/Example/intake')
        self.assertEqual(seen['GH_TOKEN'], 'synthetic-write')
        self.assertNotIn('PYA_INTAKE_TOKEN', seen)

    def test_intake_reader_refuses_to_fall_back(self):
        from unittest.mock import patch
        with patch.dict('os.environ', {'GH_TOKEN': 'synthetic-read'}, clear=True):
            with self.assertRaises(lc.LifecycleError):
                lc.intake_reader()

    def test_intake_writer_uses_its_own_token(self):
        seen = {}
        def runner(args, **kwargs):
            seen.update(kwargs['env'])
            class R:
                returncode, stdout = 0, '{"number": 1}'
            return R()
        from unittest.mock import patch
        with patch.dict('os.environ', {'GH_TOKEN': 'synthetic-read', 'PYA_INTAKE_TOKEN': 'synthetic-write'}):
            lc.gh_writer('POST', 'repos/Example/intake/issues', {'title': 't'}, runner=runner)
        self.assertEqual(seen['GH_TOKEN'], 'synthetic-write')
        self.assertNotIn('PYA_INTAKE_TOKEN', seen)


class SecondReviewTests(unittest.TestCase):
    """Regression tests for the DUET review findings on .github#71."""

    setUp = LifecycleTests.setUp
    tearDown = LifecycleTests.tearDown
    run_once = LifecycleTests.run_once

    def add_private_repo(self):
        self.api.repos.append({'id': 3, 'name': 'new-thing', 'visibility': 'private', 'archived': False, 'fork': False})

    def test_deleted_recorded_issue_does_not_block_later_runs(self):
        self.add_private_repo()
        self.run_once()
        self.assertEqual(len(self.api.issues), 1)
        self.api.issues.clear()  # deleted or transferred out of the intake repository
        result = self.run_once()
        self.assertEqual(result['status'], 'complete')
        self.assertEqual(len(self.api.issues), 1)

    def test_reused_delivery_id_keeps_the_original_reconciled(self):
        original = ('d-1', 'repository', event('created', 1))
        self.run_once(delivery=original)
        with self.assertRaises(lc.DeliveryConflict):
            self.run_once(delivery=('d-1', 'repository', event('deleted', 1)))
        self.assertEqual(self.run_once(delivery=original), {'status': 'duplicate_delivery'})

    def test_look_alike_issue_cannot_take_over_an_item(self):
        marker = f'<!-- repository-lifecycle id=3 fingerprint={"0" * 64} -->'
        planted = {'id': 1, 'number': 1, 'state': 'open', 'title': 'planted', 'body': marker + '\n',
                   'labels': [{'name': lc.INTAKE_LABEL}], 'user': {'login': 'someone', 'type': 'User'}}
        self.api.issues.append(copy.deepcopy(planted))
        self.add_private_repo()
        self.run_once()
        self.run_once()
        bot = [i for i in self.api.issues if i['user']['type'] == 'Bot']
        self.assertEqual(len(bot), 1)
        self.assertEqual(bot[0]['state'], 'open')
        self.assertEqual(self.api.issues[0], planted)
        # The marker must open the body, even on an App-authored issue.
        late = {**planted, 'body': 'note\n' + marker, 'user': {'login': 'intake-app[bot]', 'type': 'Bot'}}
        self.assertIsNone(lc.IssueStore(self.api, 'Example/intake', self.api.writer)._parse(late))

    def test_register_errors_never_print_repository_ids(self):
        both = copy.deepcopy(self.private)
        both['repositories'][0]['id'] = 1
        with self.assertRaises(lc.LifecycleError) as caught:
            lc.combined(self.public, both)
        self.assertFalse(any(ch.isdigit() for ch in lc.safe_detail(caught.exception)))
        twice = copy.deepcopy(self.private)
        twice['repositories'].append(copy.deepcopy(twice['repositories'][0]))
        twice['repositories'][1]['name'] = 'other-ops'
        with self.assertRaises(lc.LifecycleError) as caught:
            lc.validate_register(twice, 'private', 900)
        self.assertNotIn('2', lc.safe_detail(caught.exception).split(':', 1)[1])

    def test_concurrent_runs_are_refused_and_the_lock_is_released(self):
        self.run_once()
        self.assertFalse((self.state / lc.LOCK).exists())
        (self.state / lc.LOCK).mkdir()
        with self.assertRaises(lc.LifecycleError):
            self.run_once()

    def test_ledger_reports_a_reopened_item(self):
        ledger = lc.LedgerStore(Path(self.tmp.name) / 'l.json')
        item = {'id': 7, 'open': True, 'fingerprint': 'a'}
        self.assertEqual(ledger.upsert(item, 't1'), 'created')
        self.assertEqual(ledger.upsert({**item, 'open': False}, 't2'), 'resolved')
        self.assertEqual(ledger.upsert({**item, 'fingerprint': 'b'}, 't3'), 'reopened')

    def test_issue_store_refuses_internal_destination(self):
        self.api.intake_visibility = 'internal'
        with self.assertRaises(lc.LifecycleError):
            lc.IssueStore(self.api, 'Example/intake', self.api.writer)

    def test_intake_writer_refuses_without_its_token(self):
        from unittest.mock import patch
        def runner(args, **kwargs):
            raise AssertionError('must not run')
        with patch.dict('os.environ', {'GH_TOKEN': 'synthetic-read'}, clear=True):
            with self.assertRaises(lc.LifecycleError):
                lc.gh_writer('POST', 'repos/Example/intake/issues', {'title': 't'}, runner=runner)

    def test_inventories_read_current_names_and_lists(self):
        import base64 as b64
        seen = []
        files = {'adopters.json': json.dumps({'repositories': ['alpha']}),
                 '.github/CODEOWNERS': '/vocab/alpha.yaml @owner\n',
                 'dictionary/epics.json': json.dumps({'tracker': 9})}
        class InventoryAPI:
            def get(self, endpoint):
                seen.append(endpoint)
                if '/issues/' in endpoint:
                    return {'body': '- [x] `alpha`'}
                path = endpoint.split('/contents/', 1)[1]
                return {'encoding': 'base64', 'content': b64.b64encode(files[path].encode()).decode()}
        result = lc.process_inventories(InventoryAPI())
        self.assertEqual(result['vocabulary']['tracker_rows'], ['alpha'])
        self.assertTrue(all('Knowledge-Base' not in e for e in seen))
        self.assertTrue(any(e.startswith('repos/' + lc.KNOWLEDGE_BASE) for e in seen))
        files['adopters.json'] = json.dumps({'repositories': 'alpha'})
        self.assertIsNone(lc.process_inventories(InventoryAPI())['brand_adopters'])



class ThirdReviewTests(unittest.TestCase):
    """Regression tests for the Codex findings on .github#71 at 8331e6b."""

    setUp = LifecycleTests.setUp
    tearDown = LifecycleTests.tearDown
    run_once = LifecycleTests.run_once
    report = LifecycleTests.report
    codes = LifecycleTests.codes

    def route_private_record(self):
        self.private['repositories'][0].update(escalation='policy', pending=[])

    def test_private_policy_satisfies_a_private_record(self):
        self.route_private_record()
        self.run_once()
        self.assertIn('escalation_missing', self.codes(2))
        lc.run(api=self.api, state=self.state, public_register=self.public, private_register=self.private,
               policy=POLICY, mapping=MAPPING, public_output=self.public_out,
               inventories=copy.deepcopy(INVENTORIES), private_policy={'repositories': [{'id': 2}]})
        self.assertNotIn('escalation_missing', self.codes(2))

    def test_private_policy_never_routes_a_public_record(self):
        self.public['repositories'][0]['escalation'] = 'policy'
        policy = {'organization': ORG, 'repositories': []}
        report = lc.reconcile(lc.scan(self.api, 'Example', 900), self.public, self.private, policy, MAPPING,
                              copy.deepcopy(INVENTORIES), private_policy={'repositories': [{'id': 1}]})
        entry = next(e for e in report['repositories'] if e['id'] == 1)
        self.assertIn('escalation_missing', {f['code'] for f in entry['findings']})

    def test_private_policy_is_validated_and_kept_outside_the_repository(self):
        root = Path(__file__).resolve().parents[1]
        public_policy = router.read_json(root / 'governance/escalation-policy.json')
        path = Path(self.tmp.name) / 'private-policy.json'
        path.write_text(json.dumps(public_policy))
        loaded = lc.load_private_policy(str(path), public_policy['organization']['id'])
        self.assertEqual(len(loaded['repositories']), len(public_policy['repositories']))
        with self.assertRaises(lc.LifecycleError):
            lc.load_private_policy(str(path), public_policy['organization']['id'] + 1)
        with self.assertRaises(lc.LifecycleError):
            lc.load_private_policy(str(root / 'governance/escalation-policy.json'), public_policy['organization']['id'])
        path.write_text(json.dumps({'schema_version': 1}))
        with self.assertRaises(router.RoutingError):
            lc.load_private_policy(str(path), public_policy['organization']['id'])
        self.assertIsNone(lc.load_private_policy(None, 900))

    def test_retired_record_closes_its_intake_item(self):
        self.api.repos.pop(1)  # repository 2 deleted or transferred
        self.run_once()
        self.assertEqual(self.codes(2), {'not_observed'})
        self.assertEqual([i['state'] for i in self.api.issues], ['open'])
        self.private['repositories'] = []  # owner retires the record
        result = self.run_once()
        self.assertNotIn(2, {e['id'] for e in self.report()['repositories']})
        self.assertEqual(result['intake'].get('resolved'), 2)  # ledger + issue store
        self.assertEqual([i['state'] for i in self.api.issues], ['closed'])
        self.assertIn('Resolved: record retired', self.api.issues[0]['body'])
        ledger = router.read_json(self.state / 'lifecycle-ledger.json')
        self.assertEqual(ledger['items']['2']['state'], 'resolved')
        # Later runs leave the retired item alone and never reopen it.
        again = self.run_once()
        self.assertNotIn('resolved', again['intake'])
        self.assertEqual([i['state'] for i in self.api.issues], ['closed'])

    def test_retired_item_closes_in_the_issue_store_even_if_the_ledger_was_lost(self):
        self.api.repos.pop(1)
        self.run_once()
        (self.state / 'lifecycle-ledger.json').unlink()
        self.private['repositories'] = []
        result = self.run_once()
        self.assertEqual(result['actions'][2], {'IssueStore': 'resolved'})
        self.assertEqual([i['state'] for i in self.api.issues], ['closed'])

    def test_run_without_private_register_never_retires_items(self):
        self.api.repos.pop(1)
        self.run_once()
        self.assertEqual([i['state'] for i in self.api.issues], ['open'])
        result = self.run_once(private=False)
        self.assertNotIn(2, result['actions'])
        self.assertNotIn('resolved', result['intake'])
        self.assertEqual([i['state'] for i in self.api.issues], ['open'])
        ledger = router.read_json(self.state / 'lifecycle-ledger.json')
        self.assertEqual(ledger['items']['2']['state'], 'open')

class SignatureTests(unittest.TestCase):
    def test_event_payload_requires_valid_signature(self):
        import hashlib
        import hmac
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'body.json'
            body = json.dumps(event('created')).encode()
            path.write_bytes(body)
            good = 'sha256=' + hmac.new(b'synthetic', body, hashlib.sha256).hexdigest()
            self.assertEqual(lc.verified_payload(path, good, 'synthetic')['action'], 'created')
            for signature, secret in ((good, 'other'), ('sha256=' + '0' * 64, 'synthetic'), (good, '')):
                with self.assertRaises(lc.LifecycleError):
                    lc.verified_payload(path, signature, secret)


class HardeningTests(unittest.TestCase):
    """Regression tests for date validation, webhook payload types, private-name leaks, and schema version."""

    setUp = LifecycleTests.setUp
    tearDown = LifecycleTests.tearDown

    def test_invalid_calendar_and_non_ascii_dates_fail_validation(self):
        bad_dates = ('2026-02-30', '2026-02-29', '2026-13-01', '0000-01-01', '٢٠٢٦-٠١-٠١', '2026-01-01\n')
        for bad in bad_dates:
            with self.subTest(field='opened', value=bad):
                pub, priv = registers()
                priv['repositories'][0]['pending'][0]['opened'] = bad
                with self.assertRaises(lc.LifecycleError):
                    lc.validate_register(priv, 'private', 900)
                with self.assertRaises(lc.LifecycleError):
                    lc.reconcile(lc.scan(self.api, 'Example', 900), pub, priv, POLICY, MAPPING,
                                 copy.deepcopy(INVENTORIES))
            with self.subTest(field='reviewed_at', value=bad):
                pub, _ = registers()
                pub['repositories'][0]['reviewed_at'] = bad
                with self.assertRaises(lc.LifecycleError):
                    lc.validate_register(pub, 'public', 900)
        pub, priv = registers()
        pub['repositories'][0]['reviewed_at'] = '2024-02-29'
        priv['repositories'][0]['pending'][0]['opened'] = '2024-02-29'
        lc.validate_register(pub, 'public', 900)
        lc.validate_register(priv, 'private', 900)

    def test_record_delivery_rejects_malformed_payload_fields_with_lifecycle_error(self):
        ledger = lc.LedgerStore(Path(self.tmp.name) / 'l.json')
        cases = (
            (900, {'action': 'created', 'organization': None, 'repository': {'id': 1}}),
            (900, {'action': 'created', 'organization': 'not-a-dict', 'repository': {'id': 1}}),
            (900, {'action': 'created', 'organization': ['not-a-dict'], 'repository': {'id': 1}}),
            (900, {'action': 'created', 'organization': 900, 'repository': {'id': 1}}),
            (1, {'action': 'created', 'organization': {'id': True}, 'repository': {'id': 1}}),
            (900, {'action': 'created', 'organization': {'id': 900}, 'repository': None}),
            (900, {'action': 'created', 'organization': {'id': 900}, 'repository': 'not-a-dict'}),
            (900, {'action': 'created', 'organization': {'id': 900}, 'repository': ['not-a-dict']}),
            (900, {'action': 'created', 'organization': {'id': 900}, 'repository': 1}),
            (900, {'action': ['created'], 'organization': {'id': 900}, 'repository': {'id': 1}}),
            (900, {'action': {'name': 'created'}, 'organization': {'id': 900}, 'repository': {'id': 1}}),
        )
        for org_id, payload in cases:
            with self.subTest(org_id=org_id, payload=payload):
                with self.assertRaises(lc.LifecycleError):
                    lc.record_delivery(ledger, 'd-bad', 'repository', payload, org_id)
        with self.assertRaises(lc.LifecycleError):
            lc.record_delivery(ledger, None, 'repository', event('created', 2, 'secret-ops'), 900)
        self.assertEqual(lc.record_delivery(ledger, 'd-ok', 'repository', event('created', 2, 'secret-ops'), 900), 2)

    def test_brand_release_private_name_reported_even_when_id_is_also_listed(self):
        self.private['repositories'][0]['brand'] = {'check': 'caller', 'release': 'adopter'}
        both = copy.deepcopy(INVENTORIES)
        both['brand_adopters']['names'].append('secret-ops')
        both['brand_adopters']['ids'].append(2)
        report = lc.reconcile(lc.scan(self.api, 'Example', 900), self.public, self.private, POLICY, MAPPING, both)
        codes = {f['code'] for f in report['repositories'][1]['findings']}
        self.assertIn('brand_release_private_name', codes)
        self.assertNotIn('brand_release_missing', codes)

        # Listing only by name still flags private name exposure.
        by_name_only = copy.deepcopy(INVENTORIES)
        by_name_only['brand_adopters']['names'].append('secret-ops')
        report_name = lc.reconcile(lc.scan(self.api, 'Example', 900), self.public, self.private, POLICY, MAPPING,
                                   by_name_only)
        codes_name = {f['code'] for f in report_name['repositories'][1]['findings']}
        self.assertIn('brand_release_private_name', codes_name)

        # Former alias leaking in public names is also flagged even when ID is listed.
        self.api.repos[1]['name'] = 'secret-ops-v2'
        self.private['repositories'][0].update({'name': 'secret-ops-v2', 'aliases': ['secret-ops']})
        report_alias = lc.reconcile(lc.scan(self.api, 'Example', 900), self.public, self.private, POLICY, MAPPING, both)
        codes_alias = {f['code'] for f in report_alias['repositories'][1]['findings']}
        self.assertIn('brand_release_private_name', codes_alias)

        # Listing only by ID remains clean.
        by_id_only = copy.deepcopy(INVENTORIES)
        by_id_only['brand_adopters']['ids'].append(2)
        report_clean = lc.reconcile(lc.scan(self.api, 'Example', 900), self.public, self.private, POLICY, MAPPING,
                                    by_id_only)
        codes_clean = {f['code'] for f in report_clean['repositories'][1]['findings']}
        self.assertNotIn('brand_release_private_name', codes_clean)

    def test_boolean_and_non_integer_schema_version_is_rejected(self):
        for bad_version in (True, False, 1.0, '1', None):
            with self.subTest(target='register', version=bad_version):
                pub, _ = registers()
                pub['schema_version'] = bad_version
                with self.assertRaises(lc.LifecycleError):
                    lc.validate_register(pub, 'public', 900)
            with self.subTest(target='ledger', version=bad_version):
                path = Path(self.tmp.name) / f'ledger-{type(bad_version).__name__}-{bad_version}.json'
                path.write_text(json.dumps({'schema_version': bad_version, 'items': {}, 'deliveries': {},
                                            'last_full_scan': None}))
                with self.assertRaises(lc.LifecycleError):
                    lc.LedgerStore(path)


class RegisterFileTests(unittest.TestCase):
    def test_committed_register_is_valid_and_public_only(self):
        root = Path(__file__).resolve().parents[1]
        policy = router.read_json(root / 'governance/escalation-policy.json')
        register = lc.validate_register(router.read_json(root / 'governance/repository-register.json'), 'public',
                                        policy['organization']['id'])
        self.assertTrue(all(r['visibility'] == 'public' for r in register['repositories']))
        self.assertEqual(lc.main(['validate']), 0)


if __name__ == '__main__':
    unittest.main()
