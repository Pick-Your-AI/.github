"""Repository lifecycle register: one record per immutable GitHub repository ID.

Every live repository the read-only collector can see must join to an approved
record, an explicit exception, or a named pending decision with a recipient.
Records for public repositories live in the governed public register; records
for every other repository live in a private register supplied at run time and
never committed here. Process inventories (Project links, the brand kit release
list, the vocabulary hand-back paths, the escalation policy and the approved
public directory) are compared against the records, and drift becomes one
private intake item per repository ID.

Nothing here changes GitHub configuration, memberships, permissions, Projects,
adopter lists or trackers. The only write is the optional intake store, which
must be private. Only aggregate counts and approved public repositories reach
the public projection.

Usage (operator or the gated workflow; GH_TOKEN is the read-only collector):
  python governance/repository_lifecycle.py validate
  python governance/repository_lifecycle.py reconcile --state DIR \
      [--private-register FILE] [--intake-repository OWNER/REPO] \
      [--public-output docs/organization/lifecycle/coverage.json]
  python governance/repository_lifecycle.py event --state DIR --event repository \
      --delivery ID --payload FILE --signature X-HUB-SIGNATURE-256 \
      [--private-register FILE] [...]
"""
from __future__ import annotations

import argparse
import base64
import copy
import datetime
import json
import os
from pathlib import Path
import re
import sys

try:
    from . import router
    from . import organization
except ImportError:
    import router
    import organization

ROOT = Path(__file__).resolve().parents[1]
REGISTER = ROOT / 'governance' / 'repository-register.json'
POLICY = ROOT / 'governance' / 'escalation-policy.json'
MAPPING = ROOT / 'governance' / 'organization-mapping.json'

RECORD_KEYS = ('id', 'name', 'aliases', 'visibility', 'purpose', 'upstream', 'status', 'escalation',
               'public_directory', 'tracking', 'brand', 'vocabulary', 'pending', 'decision_refs', 'reviewed_at')
STATUS = {'accepted', 'exception', 'pending'}
ESCALATION = {'policy', 'exception', 'pending'}
DIRECTORY = {'approved', 'excluded', 'pending', 'not_applicable'}
TRACKING = {'project', 'issue_only', 'pending'}
BRAND_CHECK = {'caller', 'exempt', 'pending'}
BRAND_RELEASE = {'adopter', 'source', 'not_vendor', 'pending'}
VOCABULARY = {'handback', 'private_route', 'exempt', 'pending'}
# GitHub repository webhook actions that change a lifecycle fact.
REPOSITORY_ACTIONS = {'created', 'deleted', 'archived', 'unarchived', 'edited', 'renamed',
                      'transferred', 'publicized', 'privatized'}
INTAKE_LABEL = 'repository-lifecycle'
KNOWLEDGE_BASE = 'Pick-Your-AI/pick-your-ai-knowledge-base'
MARKER = re.compile(r'<!-- repository-lifecycle id=(\d+) fingerprint=([0-9a-f]{64}) -->')
LOCK = 'lifecycle.lock'
NAME = re.compile(r'[A-Za-z0-9_.-]{1,100}')
DATE = re.compile(r'\d{4}-\d{2}-\d{2}', re.ASCII)


class LifecycleError(router.RoutingError):
    """Message is fixed text, public IDs or register positions; never private names,
    private repository IDs or API payloads (workflow logs here are public)."""


class DeliveryConflict(LifecycleError):
    """A delivery ID arrived again with different content."""


# ---------------------------------------------------------------- register

def _validate_date(value, message):
    if not isinstance(value, str) or not DATE.fullmatch(value):
        raise LifecycleError(message)
    try:
        datetime.date.fromisoformat(value)
    except ValueError:
        raise LifecycleError(message) from None


def validate_record(record, where, visibility):
    router.object_keys(record, RECORD_KEYS, where)
    router.positive(record['id'], where + '.id')
    if not isinstance(record['name'], str) or not NAME.fullmatch(record['name']):
        raise LifecycleError(f'{where}: invalid name')
    if not isinstance(record['aliases'], list) or any(not isinstance(a, str) or not NAME.fullmatch(a) or a == record['name'] for a in record['aliases']):
        raise LifecycleError(f'{where}: invalid aliases')
    if visibility == 'public' and record['visibility'] != 'public':
        raise LifecycleError(f'{where}: the public register holds public repositories only')
    if visibility == 'private' and record['visibility'] not in ('private', 'internal'):
        raise LifecycleError(f'{where}: the private register holds private or internal repositories only')
    router.string(record['purpose'], where + '.purpose')
    if record['upstream'] is not None:
        router.string(record['upstream'], where + '.upstream')
    router.enum(record['status'], STATUS, where + '.status')
    router.enum(record['escalation'], ESCALATION, where + '.escalation')
    router.enum(record['public_directory'], DIRECTORY, where + '.public_directory')
    if record['visibility'] != 'public' and record['public_directory'] not in ('excluded', 'not_applicable'):
        raise LifecycleError(f'{where}: a non-public repository cannot be in the public directory')
    tracking = record['tracking']
    router.object_keys(tracking, ('mode', 'projects'), where + '.tracking')
    router.enum(tracking['mode'], TRACKING, where + '.tracking.mode')
    if not isinstance(tracking['projects'], list) or any(type(n) is not int or n <= 0 for n in tracking['projects']) or len(set(tracking['projects'])) != len(tracking['projects']):
        raise LifecycleError(f'{where}: invalid tracking Projects')
    if (tracking['mode'] == 'project') != bool(tracking['projects']):
        raise LifecycleError(f'{where}: project tracking needs Project numbers; other modes take none')
    brand = record['brand']
    router.object_keys(brand, ('check', 'release'), where + '.brand')
    router.enum(brand['check'], BRAND_CHECK, where + '.brand.check')
    router.enum(brand['release'], BRAND_RELEASE, where + '.brand.release')
    vocab = record['vocabulary']
    router.object_keys(vocab, ('state', 'path'), where + '.vocabulary')
    router.enum(vocab['state'], VOCABULARY, where + '.vocabulary.state')
    if vocab['state'] == 'handback':
        if not isinstance(vocab['path'], str) or not re.fullmatch(r'vocab/[A-Za-z0-9_.-]+\.yaml', vocab['path']):
            raise LifecycleError(f'{where}: a hand-back needs its vocab/<name>.yaml path')
        stem = vocab['path'][len('vocab/'):-len('.yaml')]
        if stem != record['name'] and stem not in record['aliases']:
            raise LifecycleError(f'{where}: hand-back path must use the current name or a recorded alias')
    elif vocab['path'] is not None:
        raise LifecycleError(f'{where}: only a public hand-back has a path')
    pending = record['pending']
    router.array(pending, where + '.pending')
    for item in pending:
        router.object_keys(item, ('decision', 'recipient', 'opened'), where + '.pending[]')
        router.string(item['decision'], where + '.pending.decision')
        router.string(item['recipient'], where + '.pending.recipient')
        _validate_date(item['opened'], f'{where}: pending decision needs an opened date')
    undecided = [k for k, v in (('status', record['status']), ('escalation', record['escalation']),
                                ('public_directory', record['public_directory']), ('tracking', tracking['mode']),
                                ('brand.check', brand['check']), ('brand.release', brand['release']),
                                ('vocabulary', vocab['state'])) if v == 'pending']
    if undecided and not pending:
        raise LifecycleError(f'{where}: pending fields need a named decision and recipient')
    router.refs(record['decision_refs'], where + '.decision_refs',
                record['status'] != 'pending' or record['escalation'] == 'exception')
    _validate_date(record['reviewed_at'], f'{where}: reviewed_at must be a date')


def validate_register(register, visibility='public', organization_id=None):
    router.object_keys(register, ('schema_version', 'organization_id', 'owner', 'decision_refs', 'repositories'), 'register')
    if type(register['schema_version']) is not int or register['schema_version'] != 1:
        raise LifecycleError('Unsupported register version')
    router.positive(register['organization_id'], 'register.organization_id')
    if organization_id is not None and register['organization_id'] != organization_id:
        raise LifecycleError('Register belongs to another organization')
    router.string(register['owner'], 'register.owner')
    router.refs(register['decision_refs'], 'register.decision_refs', True)
    router.array(register['repositories'], 'register.repositories')
    ids, names = set(), set()
    for index, record in enumerate(register['repositories']):
        where = f'register.repositories[{index}]'
        validate_record(record, where, visibility)
        if record['id'] in ids:
            raise LifecycleError(f'{where}: duplicate repository ID')
        ids.add(record['id'])
        for name in (record['name'], *record['aliases']):
            if name.lower() in names:
                raise LifecycleError(f'{where}: name or alias recorded twice')
            names.add(name.lower())
    return register


def combined(public, private):
    records = {r['id']: ('public', r) for r in public['repositories']}
    if private is not None:
        if private['organization_id'] != public['organization_id']:
            raise LifecycleError('Registers belong to different organizations')
        for r in private['repositories']:
            if r['id'] in records:
                raise LifecycleError('A repository ID is recorded in both registers')
            records[r['id']] = ('private', r)
    names = {}
    for _, (_, r) in records.items():
        for name in (r['name'], *r['aliases']):
            if names.setdefault(name.lower(), r['id']) != r['id']:
                raise LifecycleError('A name or alias is recorded for two repository IDs')
    return records


# ---------------------------------------------------------------- observation

def scan(api, organization_login, organization_id):
    """Full read of repositories and Project links through the existing collector."""
    org = api.get('orgs/' + organization_login)
    if org['id'] != organization_id:
        raise LifecycleError('Organization identity mismatch')
    repositories = []
    for row in api.pages(f'orgs/{organization_login}/repos'):
        repositories.append({'id': row['id'], 'name': row['name'], 'visibility': row['visibility'],
                             'archived': row['archived'], 'fork': row['fork']})
    projects = organization.connection(api, organization.PROJECTS, {'org': organization_login},
                                       lambda r: r['data']['organization']['projectsV2'], 'id')
    links = []
    for project in projects:
        repository_ids = [row['databaseId'] for row in organization.connection(
            api, organization.PROJECT_REPOS, {'id': project['id']},
            lambda r: r['data']['node']['repositories'], 'databaseId')]
        links.append({'number': project['number'], 'public': project['public'], 'closed': project['closed'],
                      'repository_ids': sorted(repository_ids)})
    return {'complete': True, 'completed_at': router.now(),
            'repositories': sorted(repositories, key=lambda r: r['id']),
            'projects': sorted(links, key=lambda p: p['number'])}


def _file(api, repository, path):
    value = api.get(f'repos/{repository}/contents/{path}')
    if value.get('encoding') != 'base64':
        raise LifecycleError('Unexpected content encoding')
    return base64.b64decode(value['content']).decode('utf-8')


def process_inventories(api):
    """Public process inventories; a failed read leaves that inventory unknown."""
    result = {}
    try:
        adopters = json.loads(_file(api, 'Pick-Your-AI/pick-your-ai-brand-kit', 'adopters.json'))
        names = adopters.get('repositories', [])
        ids = adopters.get('private_repository_ids', [])
        if not isinstance(names, list) or not isinstance(ids, list):
            raise LifecycleError('Invalid adopters list')
        result['brand_adopters'] = {'names': names, 'ids': ids}
    except Exception:
        result['brand_adopters'] = None
    try:
        codeowners = _file(api, KNOWLEDGE_BASE, '.github/CODEOWNERS')
        tracker = json.loads(_file(api, KNOWLEDGE_BASE, 'dictionary/epics.json'))['tracker']
        body = api.get(f'repos/{KNOWLEDGE_BASE}/issues/{int(tracker)}')['body'] or ''
        result['vocabulary'] = vocabulary_inventory(codeowners, body)
    except Exception:
        result['vocabulary'] = None
    return result


def vocabulary_inventory(codeowners, tracker_body):
    paths = set()
    for line in codeowners.splitlines():
        match = re.match(r'\s*/(vocab/[A-Za-z0-9_.-]+\.yaml)\s+\S', line)
        if match and not match.group(1).startswith('vocab/_'):
            paths.add(match.group(1))
    rows = set(re.findall(r'(?m)^- \[[ xX]\] `([A-Za-z0-9_.-]+)`', tracker_body))
    return {'codeowners_paths': sorted(paths), 'tracker_rows': sorted(rows)}


# ---------------------------------------------------------------- reconciliation

def _finding(code, severity, detail, recipient=None):
    return {'code': code, 'severity': severity, 'detail': detail, 'recipient': recipient}


def reconcile(observation, public_register, private_register, policy, mapping, inventories, at=None,
              private_policy=None):
    """Return the private drift report. Raises if the observation is incomplete.

    `private_policy` is the owner-held escalation policy for non-public repositories
    (docs/governance/ESCALATION.md). It only satisfies records from the private
    register; a public record must be routed by the public policy."""
    if not observation or observation.get('complete') is not True:
        raise LifecycleError('Incomplete observation; keep the last good report')
    validate_register(public_register, 'public')
    if private_register is not None:
        validate_register(private_register, 'private', public_register['organization_id'])
    records = combined(public_register, private_register)
    at = at or observation['completed_at']
    today = datetime.date.fromisoformat(at[:10])
    policy_ids = {r['id'] for r in policy['repositories']}
    private_policy_ids = {r['id'] for r in private_policy['repositories']} if private_policy is not None else set()
    approved = set(mapping['approved_public']['repositories'])
    links = {}
    for project in observation['projects']:
        if project['closed']:
            continue
        for rid in project['repository_ids']:
            links.setdefault(rid, set()).add(project['number'])
    adopters = (inventories or {}).get('brand_adopters')
    vocab = (inventories or {}).get('vocabulary')
    owner = public_register['owner']
    entries = {}
    live_ids = set()
    for repo in observation['repositories']:
        rid = repo['id']
        live_ids.add(rid)
        source, record = records.get(rid, (None, None))
        findings = []
        if record is None:
            if repo['visibility'] != 'public' and private_register is None:
                findings.append(_finding('private_register_unavailable', 'error',
                                         'No private register was supplied; this repository cannot be classified.', owner))
            else:
                findings.append(_finding('unregistered', 'error',
                                         'No lifecycle record: choose routing, tracking, brand, vocabulary and directory scope.', owner))
            entries[rid] = {'id': rid, 'live': repo, 'register': None, 'findings': findings}
            continue
        if repo['name'] != record['name']:
            if repo['name'] in record['aliases']:
                findings.append(_finding('renamed_back', 'warning', 'Live name is a recorded alias; update the current name.', owner))
            else:
                findings.append(_finding('renamed', 'error',
                                         'Live name differs from the record; record the new name and keep the old one as an alias. '
                                         'Update hand-back paths, CODEOWNERS and trackers together.', owner))
        live_public = repo['visibility'] == 'public'
        if source == 'public' and not live_public:
            findings.append(_finding('public_to_private', 'error',
                                     'Repository is no longer public: move its record to the private register and withdraw '
                                     'it from the public register, directory and public trackers.', owner))
        elif source == 'private' and live_public:
            findings.append(_finding('private_to_public', 'error',
                                     'Repository became public: decide public directory inclusion and move its record to the public register.', owner))
        elif record['visibility'] != repo['visibility']:
            findings.append(_finding('visibility_changed', 'warning', 'Recorded visibility differs from GitHub.', owner))
        if repo['archived']:
            findings.append(_finding('archived', 'warning', 'Repository is archived: confirm retirement of its routes and trackers.', owner))
        # Escalation policy coverage.
        in_policy = rid in policy_ids or (source == 'private' and rid in private_policy_ids)
        if record['escalation'] == 'policy' and not in_policy:
            findings.append(_finding('escalation_missing', 'error', 'Record expects an escalation policy route; none exists.', owner))
        elif record['escalation'] != 'policy' and in_policy:
            findings.append(_finding('escalation_register_stale', 'warning', 'Escalation policy now routes this repository; update the record.', owner))
        # Public directory.
        if record['public_directory'] == 'approved' and (rid not in approved or not live_public):
            findings.append(_finding('directory_missing', 'error', 'Approved for the public directory but not in the governed mapping or not public.', owner))
        elif rid in approved and record['public_directory'] != 'approved':
            findings.append(_finding('directory_unrecorded', 'warning', 'In the public mapping without an approved record.', owner))
        # Tracking.
        observed = links.get(rid, set())
        declared = set(record['tracking']['projects'])
        if record['tracking']['mode'] == 'project':
            missing = sorted(declared - observed)
            if missing:
                findings.append(_finding('project_unlinked', 'error', f'Declared Project(s) {missing} have no repository link.', owner))
        extra = sorted(observed - declared)
        if extra:
            findings.append(_finding('project_link_unrecorded', 'warning', f'Linked to Project(s) {extra} that the record does not declare.', owner))
        # Brand release list.
        if adopters is not None:
            listed = repo['name'] in adopters['names'] or rid in adopters['ids'] or any(a in adopters['names'] for a in record['aliases'])
            if record['brand']['release'] == 'adopter' and not listed:
                findings.append(_finding('brand_release_missing', 'error', 'Vendors kit files but is not on the brand kit release list.', owner))
            elif record['brand']['release'] in ('not_vendor', 'source') and listed:
                findings.append(_finding('brand_release_unrecorded', 'warning', 'On the release list but not recorded as an adopter.', owner))
            stale = [a for a in record['aliases'] if a in adopters['names']]
            if stale and repo['name'] not in adopters['names'] and rid not in adopters['ids']:
                findings.append(_finding('brand_release_stale_name', 'error',
                                         'The release list uses a former name; the release job resolves names, so update it to the current name.', owner))
            if live_public is False and (repo['name'] in adopters['names'] or stale):
                findings.append(_finding('brand_release_private_name', 'warning',
                                         'Release list names a private repository; list it by ID unless its name is approved for public use.', owner))
        # Vocabulary hand-back.
        if vocab is not None and record['vocabulary']['state'] == 'handback':
            path = record['vocabulary']['path']
            row = path[len('vocab/'):-len('.yaml')]
            if path not in vocab['codeowners_paths']:
                findings.append(_finding('handback_owner_missing', 'error', 'Hand-back path has no CODEOWNERS entry.', owner))
            if row not in vocab['tracker_rows']:
                findings.append(_finding('handback_row_missing', 'error', 'Hand-back path has no tracker row.', owner))
        for item in record['pending']:
            age = (today - datetime.date.fromisoformat(item['opened'])).days
            findings.append(_finding('pending_decision', 'info', item['decision'] + f' (open {age} days)', item['recipient']))
        entries[rid] = {'id': rid, 'live': repo, 'register': source, 'findings': findings,
                        'status': record['status']}
    for rid, (source, record) in records.items():
        if rid not in live_ids:
            entries[rid] = {'id': rid, 'live': None, 'register': source, 'status': record['status'],
                            'findings': [_finding('not_observed', 'error',
                                                  'Recorded repository is absent from a complete scan: deleted, transferred or outside collector access.', owner)]}
    for entry in entries.values():
        entry['fingerprint'] = router.digest({'id': entry['id'], 'findings': entry['findings'],
                                              'live': entry['live'], 'register': entry['register']})
    pending_ages = [(today - datetime.date.fromisoformat(item['opened'])).days
                    for _, (_, r) in records.items() if r['id'] in live_ids for item in r['pending']]
    summary = {
        'live_total': len(live_ids),
        'classified': sum(1 for e in entries.values() if e['live'] and e['register']),
        'unclassified': sum(1 for e in entries.values() if e['live'] and not e['register']),
        'accepted': sum(1 for e in entries.values() if e['live'] and e.get('status') == 'accepted'),
        'exceptions': sum(1 for e in entries.values() if e['live'] and e.get('status') == 'exception'),
        'pending': sum(1 for e in entries.values() if e['live'] and e.get('status') == 'pending'),
        'with_errors': sum(1 for e in entries.values() if any(f['severity'] == 'error' for f in e['findings'])),
        'not_observed': sum(1 for e in entries.values() if not e['live']),
        'oldest_pending_decision_days': max(pending_ages) if pending_ages else None,
    }
    return {'schema_version': 1, 'observed_at': observation['completed_at'], 'generated_at': at,
            'private_register': private_register is not None,
            'inventories': {k: v is not None for k, v in (inventories or {}).items()},
            'summary': summary, 'repositories': sorted(entries.values(), key=lambda e: e['id'])}


def public_projection(report, public_register):
    """Aggregate counts plus public repositories that are public now and publicly registered."""
    public_records = {r['id']: r for r in public_register['repositories']}
    shown = []
    for entry in report['repositories']:
        live = entry['live']
        if not live or live['visibility'] != 'public' or entry['register'] != 'public':
            continue
        record = public_records[entry['id']]
        shown.append({'id': entry['id'], 'name': live['name'], 'status': record['status'],
                      'tracking': record['tracking'], 'escalation': record['escalation'],
                      'public_directory': record['public_directory'],
                      'drift': sorted({f['code'] for f in entry['findings'] if f['severity'] != 'info'}),
                      'pending_decisions': len(record['pending'])})
    hidden = [e for e in report['repositories'] if e['live'] and not any(s['id'] == e['id'] for s in shown)]
    return {'schema_version': 1, 'observed_at': report['observed_at'],
            'register_revision': router.digest(public_register),
            'summary': {**{k: report['summary'][k] for k in ('live_total', 'classified', 'unclassified', 'pending',
                                                              'with_errors', 'oldest_pending_decision_days')},
                        'withheld': len(hidden)},
            'repositories': shown,
            'coverage': 'All repository IDs visible to the read-only collector. Repositories that are not public, '
                        'or not in the public register, are counted in summary.withheld and never named here.'}


# ---------------------------------------------------------------- intake

def intake_items(report):
    items = {}
    for entry in report['repositories']:
        actionable = [f for f in entry['findings'] if f['severity'] in ('error', 'warning')]
        items[entry['id']] = {'id': entry['id'], 'open': bool(actionable), 'fingerprint': entry['fingerprint'],
                              'entry': entry}
    return items


RETIRED = 'record_retired'


def retired_item(rid):
    """Resolution for a stored item whose ID is in neither the live scan nor any
    register: its record was retired, so nothing remains to track."""
    entry = {'id': rid, 'live': None, 'register': None, 'status': None, 'findings': [], 'resolution': RETIRED}
    return {'id': rid, 'open': False, 'fingerprint': router.digest({'id': rid, 'resolution': RETIRED}), 'entry': entry}


def render_issue(item):
    entry = item['entry']
    live = entry['live'] or {}
    name = live.get('name', 'not observed')
    lines = [f'<!-- repository-lifecycle id={item["id"]} fingerprint={item["fingerprint"]} -->',
             f'Repository ID **{item["id"]}** (current name `{name}`, {live.get("visibility", "unknown")} visibility, '
             f'record in the {entry["register"] or "no"} register).', '']
    if entry.get('resolution') == RETIRED:
        lines += ['Resolved: record retired. This ID is no longer in a complete scan and no register holds a record '
                  'for it, so no drift remains to track.', '']
    lines += ['| Finding | Severity | Detail | Decision recipient |', '| --- | --- | --- | --- |']
    for f in entry['findings']:
        lines.append(f"| `{f['code']}` | {f['severity']} | {f['detail']} | {f['recipient'] or ''} |")
    lines += ['', 'Generated by `governance/repository_lifecycle.py`. One item per immutable repository ID; '
              'renames and visibility changes update this item rather than opening another. '
              'The reconciler never changes GitHub settings; record decisions in the lifecycle register.']
    return '\n'.join(lines) + '\n'


class LedgerStore:
    """Private JSON ledger of intake items and event deliveries (0600)."""

    def __init__(self, path):
        self.path = Path(path)
        self.data = router.read_json(self.path) if self.path.exists() else {
            'schema_version': 1, 'items': {}, 'deliveries': {}, 'last_full_scan': None}
        if not isinstance(self.data, dict) or type(self.data.get('schema_version')) is not int or self.data.get('schema_version') != 1:
            raise LifecycleError('Unsupported ledger')

    def items(self):
        return {int(k): v for k, v in self.data['items'].items()}

    def open_ids(self):
        return {rid for rid, item in self.items().items() if item.get('state') == 'open'}

    def upsert(self, item, at):
        key = str(item['id'])
        current = self.data['items'].get(key)
        state = 'open' if item['open'] else 'resolved'
        if current is None:
            if not item['open']:
                return 'none'
            self.data['items'][key] = {'fingerprint': item['fingerprint'], 'state': state, 'opened_at': at, 'updated_at': at}
            return 'created'
        if current['fingerprint'] == item['fingerprint'] and current['state'] == state:
            return 'unchanged'
        reopened = state == 'open' and current.get('state') == 'resolved'
        current.update({'fingerprint': item['fingerprint'], 'state': state, 'updated_at': at})
        return 'reopened' if reopened else ('resolved' if state == 'resolved' else 'updated')

    def save(self):
        router.atomic_write(self.path, router.dump(self.data), private=True)


class IssueStore:
    """Intake items as issues in a PRIVATE repository, keyed by a hidden ID marker.

    Writes go through the injected `writer(method, endpoint, fields)`; reads use the
    collector API. Refuses a destination that is not private.
    """

    def __init__(self, api, repository, writer):
        if not re.fullmatch(r'[A-Za-z0-9-]+/[A-Za-z0-9_.-]+', repository):
            raise LifecycleError('Invalid intake repository')
        destination = api.get('repos/' + repository)
        if destination.get('private') is not True or destination.get('visibility', 'private') != 'private':
            raise LifecycleError('Intake destination must be a private repository')
        self.api, self.repository, self.writer = api, repository, writer
        self.issues = {}
        self.duplicates_closed = 0
        self._prepared = False

    def _parse(self, issue):
        if not isinstance(issue, dict) or issue.get('pull_request'):
            return None
        if INTAKE_LABEL not in {l['name'] for l in issue.get('labels', [])}:
            return None
        # Only the intake App writes items: a person who can label issues must not be
        # able to plant a look-alike that takes over an item.
        if (issue.get('user') or {}).get('type') != 'Bot':
            return None
        match = MARKER.match(issue.get('body') or '')
        if not match:
            return None
        return int(match.group(1)), {'number': issue['number'], 'fingerprint': match.group(2), 'state': issue['state']}

    def prepare(self, known=None):
        """Find every existing item. The label listing can lag just-created issues,
        so numbers already recorded in the private ledger are read directly; any
        duplicate that still exists is closed in favour of the oldest item."""
        found = {}
        for issue in self._all_issues():
            parsed = self._parse(issue)
            if parsed:
                found.setdefault(parsed[0], {})[parsed[1]['number']] = parsed[1]
        for rid, number in (known or {}).items():
            rid, number = int(rid), int(number)
            if number in found.get(rid, {}):
                continue
            try:
                issue = self.api.get(f'repos/{self.repository}/issues/{number}')
            except router.APIError as error:
                if error.status in (404, 410):
                    continue  # deleted or transferred: the listing decides from here on
                raise
            parsed = self._parse(issue)
            if parsed and parsed[0] == rid:
                found.setdefault(rid, {})[number] = parsed[1]
        for rid, items in found.items():
            keep = min(items)
            self.issues[rid] = items[keep]
            for number, item in sorted(items.items()):
                if number == keep or item['state'] == 'closed':
                    continue
                self.writer('PATCH', f'repos/{self.repository}/issues/{number}',
                            {'state': 'closed', 'state_reason': 'not_planned',
                             'title': f'Repository lifecycle: ID {rid} (duplicate of #{keep})'})
                self.duplicates_closed += 1
        self._prepared = True

    def numbers(self):
        return {str(rid): item['number'] for rid, item in self.issues.items()}

    def open_ids(self):
        if not self._prepared:
            self.prepare()
        return {rid for rid, item in self.issues.items() if item['state'] == 'open'}

    def _all_issues(self):
        # The issues endpoint defaults to open issues; a closed item must be found
        # again so recurring drift reopens it instead of opening a duplicate.
        records, page = [], 1
        while True:
            batch = self.api.get(f'repos/{self.repository}/issues?state=all&labels={INTAKE_LABEL}&per_page=100&page={page}')
            if not isinstance(batch, list):
                raise LifecycleError('Invalid intake listing')
            records.extend(batch)
            if len(batch) < 100:
                return records
            page += 1
            if page > 1000:
                raise LifecycleError('Intake listing too long')

    def upsert(self, item, at):
        if not self._prepared:
            self.prepare()
        current = self.issues.get(item['id'])
        state = 'open' if item['open'] else 'closed'
        title = f'Repository lifecycle: ID {item["id"]}'
        if current is None:
            if not item['open']:
                return 'none'
            created = self.writer('POST', f'repos/{self.repository}/issues',
                                  {'title': title, 'body': render_issue(item), 'labels': [INTAKE_LABEL]})
            self.issues[item['id']] = {'number': created['number'], 'fingerprint': item['fingerprint'], 'state': 'open'}
            return 'created'
        if current['fingerprint'] == item['fingerprint'] and current['state'] == state:
            return 'unchanged'
        self.writer('PATCH', f'repos/{self.repository}/issues/{current["number"]}',
                    {'body': render_issue(item), 'state': state})
        reopened = state == 'open' and current['state'] == 'closed'
        current.update({'fingerprint': item['fingerprint'], 'state': state})
        return 'reopened' if reopened else ('resolved' if state == 'closed' else 'updated')


def apply_intake(stores, report, at):
    items = intake_items(report)
    actions = {}
    for rid, item in sorted(items.items()):
        results = {store.__class__.__name__: store.upsert(item, at) for store in stores}
        actions[rid] = results
    # A retired record takes its ID out of the report entirely, so the loop above
    # never reaches it: close every still-open stored item whose ID is gone. Without
    # the private register every private record is missing from the report too, so
    # an absent ID is no evidence of retirement then and nothing is closed.
    if not report.get('private_register'):
        return actions
    for store in stores:
        for rid in sorted(store.open_ids() - set(items)):
            actions.setdefault(rid, {})[store.__class__.__name__] = store.upsert(retired_item(rid), at)
    return actions


def gh_writer(method, endpoint, fields, runner=None):
    import subprocess
    if method not in ('POST', 'PATCH') or not re.fullmatch(r'repos/[A-Za-z0-9-]+/[A-Za-z0-9_.-]+/issues(/\d+)?', endpoint):
        raise LifecycleError('Unsupported intake write')
    env = dict(os.environ)
    if not env.get('PYA_INTAKE_TOKEN'):
        # The issues-only intake writer, never the read-only collector token.
        raise LifecycleError('Intake token missing')
    env['GH_TOKEN'] = env.pop('PYA_INTAKE_TOKEN')
    result = (runner or subprocess.run)(['gh', 'api', '--method', method, endpoint, '--input', '-'],
                                        input=json.dumps(fields), capture_output=True, text=True, timeout=60, check=False,
                                        env=env)
    if result.returncode != 0:
        raise LifecycleError('Intake write failed')
    return json.loads(result.stdout)


# ---------------------------------------------------------------- events

def record_delivery(ledger, delivery, event, payload, organization_id):
    """Validate a repository event; return 'duplicate' or the repository ID it names.

    The event only says which ID to look at: the reconciler re-reads GitHub, so an
    event and the next poll converge on the same intake item.
    """
    if not isinstance(delivery, str) or not re.fullmatch(r'[A-Za-z0-9-]{1,128}', delivery):
        raise LifecycleError('Invalid delivery ID')
    if event != 'repository' or not isinstance(payload, dict) or not isinstance(payload.get('action'), str) or payload.get('action') not in REPOSITORY_ACTIONS:
        raise LifecycleError('Unsupported event')
    org = payload.get('organization')
    if not isinstance(org, dict):
        raise LifecycleError('Invalid event organization')
    if type(org.get('id')) is not int or org.get('id') != organization_id:
        raise LifecycleError('Event for another organization')
    repo = payload.get('repository')
    if not isinstance(repo, dict):
        raise LifecycleError('Invalid event repository')
    rid = repo.get('id')
    router.positive(rid, 'event repository ID')
    fingerprint = router.digest({'event': event, 'payload': payload})
    previous = ledger.data['deliveries'].get(delivery)
    if previous is not None:
        if previous['fingerprint'] != fingerprint:
            raise DeliveryConflict('Delivery ID reused with different content')
        if previous['state'] == 'reconciled':
            return 'duplicate'
    ledger.data['deliveries'][delivery] = {'fingerprint': fingerprint, 'repository_id': rid,
                                           'action': payload['action'], 'state': 'received'}
    return rid


def verified_payload(path, signature, secret=None):
    """Same contract as automation/refresh_trigger.py: exact bytes, HMAC-SHA256."""
    import hashlib
    import hmac
    secret = secret if secret is not None else os.environ.get('PYA_WEBHOOK_SECRET', '')
    if not secret:
        raise LifecycleError('Webhook secret missing')
    if not isinstance(signature, str) or not re.fullmatch(r'sha256=[0-9a-f]{64}', signature):
        raise LifecycleError('Invalid signature')
    with open(path, 'rb') as stream:
        body = stream.read(2 * 1024 * 1024 + 1)
    if len(body) > 2 * 1024 * 1024:
        raise LifecycleError('Payload too large')
    expected = 'sha256=' + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature):
        raise LifecycleError('Invalid signature')
    try:
        return json.loads(body)
    except ValueError:
        raise LifecycleError('Invalid payload') from None


# ---------------------------------------------------------------- run

def run(*, state, **kwargs):
    """One reconciliation under an exclusive lock on the state directory, so an
    event run and a scheduled run never interleave ledger updates."""
    state = Path(state)
    state.mkdir(parents=True, exist_ok=True, mode=0o700)
    lock = state / LOCK
    try:
        lock.mkdir(mode=0o700)
    except FileExistsError:
        # Never guess that a lock is stale; an operator removes it after checking.
        raise LifecycleError('Another reconciliation holds the state lock') from None
    try:
        return _run(state=state, **kwargs)
    finally:
        lock.rmdir()


def _run(*, api, state, public_register, private_register, policy, mapping, issue_store=None,
        public_output=None, delivery=None, inventories=None, private_policy=None):
    """One reconciliation. On any failure the last good report and projection stay in place."""
    state = Path(state)
    state.mkdir(parents=True, exist_ok=True, mode=0o700)
    ledger = LedgerStore(state / 'lifecycle-ledger.json')
    status_path = state / 'lifecycle-status.json'
    previous_success = ledger.data.get('last_full_scan')
    try:
        if delivery is not None:
            outcome = record_delivery(ledger, *delivery, public_register['organization_id'])
            if outcome == 'duplicate':
                return {'status': 'duplicate_delivery'}
        observation = scan(api, policy['organization']['login'], public_register['organization_id'])
        if inventories is None:
            inventories = process_inventories(api)
        missing = sorted(k for k in ('brand_adopters', 'vocabulary') if (inventories or {}).get(k) is None)
        if missing:
            # Skipping a check would close its open findings without evidence.
            raise LifecycleError('Process inventory unavailable: ' + ', '.join(missing))
        report = reconcile(observation, public_register, private_register, policy, mapping, inventories,
                           private_policy=private_policy)
        # Stage every output before any intake write or file replacement.
        writes = [(state / 'lifecycle-report.json', router.dump(report), True)]
        if public_output is not None:
            projection = public_projection(report, public_register)
            out = Path(public_output)
            out.parent.mkdir(parents=True, exist_ok=True)
            old = router.read_json(out) if out.exists() else None
            if old is None or {k: v for k, v in old.items() if k != 'observed_at'} != {k: v for k, v in projection.items() if k != 'observed_at'}:
                writes.append((out, router.dump(projection), False))
        stores = [ledger] + ([issue_store] if issue_store is not None else [])
        if issue_store is not None:
            issue_store.prepare(ledger.data.get('issues', {}))
        actions = apply_intake(stores, report, report['observed_at'])
        if issue_store is not None:
            # Record issue numbers so the next run never depends on listing lag.
            ledger.data['issues'] = {**ledger.data.get('issues', {}), **issue_store.numbers()}
        if delivery is not None:
            ledger.data['deliveries'][delivery[0]]['state'] = 'reconciled'
        ledger.data['last_full_scan'] = report['observed_at']
        writes.append((ledger.path, router.dump(ledger.data), True))
        writes.append((status_path, router.dump({'status': 'complete', 'last_success_at': report['observed_at'],
                                                'summary': report['summary']}), True))
        _commit(writes)
        counts = {}
        for results in actions.values():
            for result in results.values():
                counts[result] = counts.get(result, 0) + 1
        # Counts only: callers may log this in a public workflow run.
        return {'status': 'complete', 'summary': report['summary'], 'intake': counts, 'actions': actions}
    except Exception as error:
        if delivery is not None and not isinstance(error, DeliveryConflict):
            # Record the failed delivery against the last committed ledger, never
            # the failed run's in-memory intake state or scan time.
            try:
                committed = LedgerStore(ledger.path)
                kept = committed.data['deliveries'].get(delivery[0])
                entry = kept or ledger.data['deliveries'].get(delivery[0])
                # Never downgrade a delivery whose committed state is already reconciled.
                if entry is not None and (kept or {}).get('state') != 'reconciled':
                    committed.data['deliveries'][delivery[0]] = {**entry, 'state': 'failed'}
                    committed.save()
            except Exception:
                pass
        router.atomic_write(status_path, router.dump({'status': 'failed', 'attempted_at': router.now(),
                                                      'last_success_at': previous_success,
                                                      'detail': 'Reconciliation failed; last good report and projection retained.'}),
                            private=True)
        raise


def _commit(writes):
    """Replace each file atomically; on any failure restore the originals."""
    originals = {path: (path.read_bytes() if path.exists() else None) for path, _, _ in writes}
    done = []
    try:
        for path, content, private in writes:
            done.append(path)
            router.atomic_write(path, content, private=private)
    except Exception:
        for path in reversed(done):
            try:
                if originals[path] is None:
                    path.unlink(missing_ok=True)
                else:
                    path.write_bytes(originals[path])
            except OSError:
                pass
        raise


def load_private(path):
    if not path:
        return None
    path = Path(path)
    if (ROOT in path.resolve().parents) and not os.environ.get('PYA_ALLOW_REPO_PRIVATE_REGISTER'):
        raise LifecycleError('Keep the private register outside this repository')
    return router.read_json(path)


def load_private_policy(path, organization_id):
    """The owner-held private escalation policy, validated like the public one."""
    if not path:
        return None
    path = Path(path)
    if (ROOT in path.resolve().parents) and not os.environ.get('PYA_ALLOW_REPO_PRIVATE_REGISTER'):
        raise LifecycleError('Keep the private escalation policy outside this repository')
    policy = router.validate_policy(router.read_json(path))
    if policy['organization']['id'] != organization_id:
        raise LifecycleError('Private escalation policy belongs to another organization')
    return policy


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='command', required=True)
    validate = sub.add_parser('validate')
    validate.add_argument('--register', default=str(REGISTER))
    validate.add_argument('--private-register')
    for name in ('reconcile', 'event'):
        p = sub.add_parser(name)
        p.add_argument('--state', required=True)
        p.add_argument('--register', default=str(REGISTER))
        p.add_argument('--private-register')
        p.add_argument('--private-policy', help='owner-held escalation policy for non-public repositories')
        p.add_argument('--intake-repository')
        p.add_argument('--public-output')
        if name == 'event':
            p.add_argument('--event', required=True)
            p.add_argument('--delivery', required=True)
            p.add_argument('--payload', required=True)
            p.add_argument('--signature', required=True, help='X-Hub-Signature-256 header value')
    args = parser.parse_args(argv)
    try:
        public = router.read_json(args.register)
        private = load_private(args.private_register)
        policy = router.validate_policy(router.read_json(POLICY))
        mapping = router.read_json(MAPPING)
        if args.command == 'validate':
            validate_register(public, 'public', policy['organization']['id'])
            if private is not None:
                validate_register(private, 'private', policy['organization']['id'])
                combined(public, private)
            mapped = set(mapping['approved_public']['repositories'])
            records = {r['id']: r for r in public['repositories']}
            for rid in mapped:
                if rid in records and records[rid]['public_directory'] != 'approved':
                    raise LifecycleError(f'Repository ID {rid} is in the public mapping but its record is not approved')
            for r in public['repositories']:
                if (r['escalation'] == 'policy') != (r['id'] in {p['id'] for p in policy['repositories']}):
                    raise LifecycleError(f'Repository ID {r["id"]}: escalation scope disagrees with the policy')
            print(json.dumps({'status': 'valid', 'public_records': len(public['repositories']),
                              'private_records': None if private is None else len(private['repositories'])}))
            return 0
        api = router.GitHub()
        store = None
        if args.intake_repository:
            store = IssueStore(intake_reader(), args.intake_repository, gh_writer)
        delivery = None
        if args.command == 'event':
            delivery = (args.delivery, args.event, verified_payload(args.payload, args.signature))
        private_policy = load_private_policy(args.private_policy, policy['organization']['id'])
        result = run(api=api, state=args.state, public_register=public, private_register=private, policy=policy,
                     mapping=mapping, issue_store=store, public_output=args.public_output, delivery=delivery,
                     private_policy=private_policy)
        # Counts only: workflow logs of this public repository are public.
        result.pop('actions', None)
        print(json.dumps(result, sort_keys=True))
        return 0
    except Exception as error:
        print(json.dumps({'status': 'failed', 'detail': safe_detail(error)}), file=sys.stderr)
        return 1


def safe_detail(error):
    """Public-log-safe failure text: API errors carry their endpoint, which can name
    a private repository, so only the category and HTTP status are kept."""
    if isinstance(error, router.APIError):
        return error.category + (f' (HTTP {error.status})' if error.status else '')
    return str(error) if isinstance(error, router.RoutingError) else type(error).__name__


def intake_reader(runner=None):
    """API client for the private intake repository, authenticated only with the
    intake token: the collector token has no Issues access. Refuses to fall back."""
    import subprocess
    intake_token = os.environ.get('PYA_INTAKE_TOKEN')
    if not intake_token:
        raise LifecycleError('Intake token missing')
    intake_env = {**os.environ, 'GH_TOKEN': intake_token}
    intake_env.pop('PYA_INTAKE_TOKEN', None)
    run_with = runner or subprocess.run

    def intake_runner(*args, **kwargs):
        return run_with(*args, **kwargs, env=intake_env)

    return router.GitHub(runner=intake_runner)


if __name__ == '__main__':
    raise SystemExit(main())
