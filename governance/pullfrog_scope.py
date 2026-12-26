"""Expected-versus-observed scope check for the Pullfrog review App. Read only.

Policy (CONTRIBUTING.md, "Actions and deployments"): the App uses "Only select
repositories". Every active public repository is enrolled. A private
repository is enrolled only when an organization owner has recorded an
exception, which is kept privately and passed in with --exceptions. A new
private repository is never enrolled by default.

Transport is the shared ``router.GitHub`` wrapper (gh owns authentication; GET
only). ``evaluate`` takes the observation written by ``check
--private-report``; its repository records use the collector's ``id``,
``name``, ``visibility`` and ``archived`` fields, plus the Pullfrog fields
``collect`` adds. Public output never names a private repository; names
go only to --private-report, which must be outside the Git worktree.

Exit status: 0 = matches, 1 = drift, 2 = cannot collect or invalid input,
3 = everything observable matches, but the App's selected repository list
could not be read (gh's OAuth login cannot read it; use a classic PAT in
GH_TOKEN or --enrolled-readout).
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import json
from pathlib import Path
import re
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from governance import router  # noqa: E402

APP_SLUG = 'pullfrog'
WORKFLOW = re.compile(r'^\.github/workflows/pullfrog[^/]*\.ya?ml$')
USES = re.compile(r'^\s*(?:-\s*)?uses:\s*["\']?([^\s"\'#]+)', re.MULTILINE)
FULL_SHA = re.compile(r'^[0-9a-f]{40}$')
FAIL, WARN = 'fail', 'warn'


def read_exceptions(path):
    """Private owner record: {schema_version: 1, private_exceptions: [{repository_id, name, decision}]}."""
    data = router.read_json(path)
    if (not isinstance(data, dict) or type(data.get('schema_version')) is not int
            or data.get('schema_version') != 1 or not isinstance(data.get('private_exceptions'), list)):
        raise router.RoutingError('Exception record must be schema_version 1 with a private_exceptions list')
    seen = {}
    for entry in data['private_exceptions']:
        if not isinstance(entry, dict) or type(entry.get('repository_id')) is not int or entry['repository_id'] <= 0:
            raise router.RoutingError('Each exception needs a positive integer repository_id')
        if not isinstance(entry.get('decision'), str) or not entry['decision'].strip():
            raise router.RoutingError('Each exception needs a decision reference')
        if entry['repository_id'] in seen:
            raise router.RoutingError('Duplicate exception repository_id')
        seen[entry['repository_id']] = entry
    return seen


def read_enrolled_readout(path):
    """Manual readout of the App's settings page: a JSON list of repository names."""
    data = router.read_json(path)
    if not isinstance(data, list) or not all(isinstance(n, str) and n for n in data) or len(set(data)) != len(data):
        raise router.RoutingError('Enrolled readout must be a JSON list of unique repository names')
    return data


def _workflow_refs(api, full_name, path):
    content = api.get(f'repos/{full_name}/contents/{path}')
    try:
        text = base64.b64decode(content['content']).decode('utf-8')
    except (KeyError, TypeError, ValueError):
        raise router.APIError(f'repos/{full_name}/contents/{path}', 'invalid_content') from None
    return sorted(set(USES.findall(text)))


def collect(api, org_login, run_since=None, enrolled_readout=None):
    """Observe the App installation and every active repository's Pullfrog setup."""
    org = api.get(f'orgs/{org_login}')
    installations = api.get(f'orgs/{org["login"]}/installations?per_page=100')
    matches = [i for i in installations.get('installations', []) if i.get('app_slug') == APP_SLUG]
    if installations.get('total_count', 0) > 100:
        raise router.APIError('installations', 'pagination_limit')
    installation = matches[0] if matches else None
    enrolled, enrolled_source = None, 'unverified'
    if installation and installation.get('repository_selection') == 'selected':
        if enrolled_readout is not None:
            enrolled, enrolled_source = sorted(enrolled_readout), 'settings_readout'
        else:
            try:
                names, page = [], 1
                while True:
                    batch = api.get(f'user/installations/{installation["id"]}/repositories?per_page=100&page={page}')
                    rows = batch.get('repositories', [])
                    names.extend(r['name'] for r in rows)
                    if len(rows) < 100:
                        break
                    page += 1
                enrolled, enrolled_source = sorted(names), 'api'
            except router.APIError as error:
                if error.category != 'access_denied':
                    raise
    repositories = []
    for row in api.pages(f'orgs/{org["login"]}/repos'):
        record = {'id': row['id'], 'name': row['name'], 'full_name': row['full_name'],
                  'visibility': row['visibility'], 'archived': row['archived']}
        if not row['archived']:
            workflows = api.get(f'repos/{row["full_name"]}/actions/workflows?per_page=100')
            if workflows.get('total_count', 0) > 100:
                raise router.APIError('workflows', 'pagination_limit')
            pullfrog = [w for w in workflows.get('workflows', []) if WORKFLOW.match(w.get('path', ''))]
            paths = sorted(w['path'] for w in pullfrog if w.get('state') == 'active')
            record['workflows'] = {}
            for path in paths:
                try:
                    record['workflows'][path] = _workflow_refs(api, row['full_name'], path)
                except router.APIError as error:
                    # Registered earlier but no longer on the default branch.
                    if error.category != 'not_found_or_inaccessible':
                        raise
            permissions = api.get(f'repos/{row["full_name"]}/actions/permissions')
            record['actions'] = {'enabled': permissions.get('enabled'),
                                 'allowed_actions': permissions.get('allowed_actions'),
                                 'sha_pinning_required': bool(permissions.get('sha_pinning_required'))}
            if permissions.get('allowed_actions') == 'selected':
                selected = api.get(f'repos/{row["full_name"]}/actions/permissions/selected-actions')
                record['actions']['github_owned_allowed'] = bool(selected.get('github_owned_allowed'))
                record['actions']['patterns_allowed'] = sorted(selected.get('patterns_allowed', []))
            record['pullfrog_runs_since'] = None
            if run_since:
                # Every Pullfrog workflow GitHub has registered, whether or not it
                # is still active or on the default branch; total_count is exact.
                since = run_since.replace(':', '%3A')
                record['pullfrog_runs_since'] = sum(
                    api.get(f'repos/{row["full_name"]}/actions/workflows/{w["id"]}/runs?per_page=1&created=%3E%3D{since}').get('total_count', 0)
                    for w in pullfrog)
        repositories.append(record)
    return {'schema_version': 1, 'observed_at': router.now(), 'organization': org['login'],
            'installation': None if installation is None else {
                'id': installation['id'], 'repository_selection': installation.get('repository_selection'),
                'suspended': bool(installation.get('suspended_at'))},
            'enrolled': enrolled, 'enrolled_source': enrolled_source, 'run_since': run_since,
            'repositories': repositories}


def _ref_allowed(ref, actions):
    """Would this `uses:` reference start under the repository's Actions policy?"""
    if ref.startswith('./') or ref.startswith('docker://'):
        return True
    owner = ref.split('/', 1)[0].lower()
    version = ref.rsplit('@', 1)[1] if '@' in ref else ''
    reusable = '/.github/workflows/' in ref
    if actions.get('sha_pinning_required') and not reusable and not FULL_SHA.match(version):
        return False
    allowed = actions.get('allowed_actions')
    if allowed == 'all':
        return True
    if allowed != 'selected':
        return False
    if owner in ('actions', 'github') and actions.get('github_owned_allowed'):
        return True
    patterns = actions.get('patterns_allowed', [])
    if any(_pattern_matches(p[1:], ref) for p in patterns if p.startswith('!')):
        return False
    return any(_pattern_matches(p, ref) for p in patterns if not p.startswith('!'))


def _pattern_matches(pattern, ref):
    """GitHub allowlist entry: without ``@`` it covers every ref; ``*`` stays within a path segment, ``**`` does not."""
    if '@' not in ref:
        return False
    ref_path, ref_version = ref.rsplit('@', 1)
    if not ref_path or not ref_version:
        return False
    if '@' not in pattern:
        pat_path, pat_version = pattern, '**'
    else:
        pat_path, pat_version = pattern.rsplit('@', 1)
    return all(
        re.fullmatch(re.escape(part).replace(r'\*\*', '\0').replace(r'\*', '[^/]*').replace('\0', '.*'),
                     value, re.IGNORECASE) is not None
        for part, value in ((pat_path, ref_path), (pat_version, ref_version)))


def evaluate(observation, exceptions):
    """Return findings: dicts with severity, code, repository (name or None), private flag."""
    findings = []

    def add(severity, code, repo=None):
        findings.append({'severity': severity, 'code': code,
                         'repository': repo['name'] if repo else None,
                         'private': bool(repo and repo['visibility'] != 'public')})

    installation = observation.get('installation')
    active = [r for r in observation['repositories'] if not r['archived']]
    by_id = {r['id']: r for r in observation['repositories']}
    if installation is None:
        add(FAIL, 'installation_missing')
    elif installation['suspended']:
        add(FAIL, 'installation_suspended')
    elif installation['repository_selection'] != 'selected':
        # Every new repository, private ones included, is enrolled silently.
        add(FAIL, 'installation_selects_all_repositories')
    for repo_id in sorted(exceptions):
        if repo_id not in by_id:
            findings.append({'severity': FAIL, 'code': 'exception_repository_missing', 'repository': None, 'private': True})
        elif by_id[repo_id]['visibility'] == 'public':
            add(WARN, 'exception_repository_is_public', by_id[repo_id])
    expected = {r['name'] for r in active if r['visibility'] == 'public' or r['id'] in exceptions}
    enrolled = observation.get('enrolled')
    if enrolled is not None and installation and installation['repository_selection'] == 'selected':
        enrolled_set = set(enrolled)
        names = {r['name']: r for r in active}
        for repo in active:
            if repo['name'] in expected and repo['name'] not in enrolled_set:
                add(FAIL, 'exception_not_enrolled' if repo['visibility'] != 'public' else 'public_not_enrolled', repo)
            if repo['name'] not in expected and repo['name'] in enrolled_set:
                add(FAIL, 'private_enrolled_without_exception', repo)
        for _ in sorted(enrolled_set - set(names)):
            findings.append({'severity': WARN, 'code': 'enrolled_repository_not_active', 'repository': None, 'private': True})
    for repo in active:
        workflows = repo.get('workflows', {})
        if repo['name'] in expected:
            if not workflows:
                add(FAIL, 'expected_without_workflow', repo)
            elif not repo['actions'].get('enabled'):
                add(FAIL, 'actions_disabled', repo)
            else:
                for refs in workflows.values():
                    if any(not _ref_allowed(ref, repo['actions']) for ref in refs):
                        add(FAIL, 'workflow_action_not_allowed', repo)
                        break
        else:
            if workflows:
                # Dormant without App access, but a fresh setup commit is how
                # Pullfrog's console marks newly reachable repositories.
                add(WARN, 'private_workflow_without_exception', repo)
            if repo.get('pullfrog_runs_since'):
                add(FAIL, 'private_runs_without_exception', repo)
    order = {FAIL: 0, WARN: 1}
    return sorted(findings, key=lambda f: (order[f['severity']], f['code'], f['private'], f['repository'] or ''))


def summary(observation, exceptions, findings):
    """Public-safe report: private repositories appear only as counts."""
    active = [r for r in observation['repositories'] if not r['archived']]
    public = sum(1 for r in active if r['visibility'] == 'public')
    excluded = sum(1 for r in active if r['visibility'] != 'public' and r['id'] not in exceptions)
    installation = observation.get('installation') or {}
    lines = [f'Pullfrog scope check, observed {observation["observed_at"]}',
             f'Installation selection: {installation.get("repository_selection", "missing")}',
             f'Expected: {public} public repositories and {len(exceptions)} recorded private exceptions; '
             f'{excluded} private repositories excluded',
             f'Selected repository list: {observation.get("enrolled_source")}']
    private_counts = {}
    for f in findings:
        if f['repository'] is None and not f['private']:
            lines.append(f'{f["severity"].upper()} {f["code"]}')
        elif f['private'] or f['repository'] is None:
            private_counts[(f['severity'], f['code'])] = private_counts.get((f['severity'], f['code']), 0) + 1
        else:
            lines.append(f'{f["severity"].upper()} {f["code"]}: {f["repository"]}')
    for (severity, code), count in sorted(private_counts.items()):
        lines.append(f'{severity.upper()} {code}: {count} private or unnamed repositories')
    if not findings:
        lines.append('No drift found.')
    return '\n'.join(lines)


def exit_status(observation, findings):
    if any(f['severity'] == FAIL for f in findings):
        return 1
    installation = observation.get('installation') or {}
    if installation.get('repository_selection') == 'selected' and observation.get('enrolled') is None:
        return 3
    return 0


def _outside_worktree(path):
    """False if the target lies in this checkout or in any Git worktree above it."""
    target = Path(path).resolve()
    own = Path(__file__).resolve().parents[1]
    if target == own or own in target.parents:
        return False
    anchor = target.parent
    while not anchor.exists():
        anchor = anchor.parent
    try:
        top = subprocess.run(['git', 'rev-parse', '--show-toplevel'], capture_output=True, text=True,
                             cwd=anchor, check=False).stdout.strip()
    except OSError:
        top = ''
    return not top or Path(top).resolve() not in [target, *target.parents]


def main(argv=None, api=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = parser.add_subparsers(dest='command', required=True)
    check = sub.add_parser('check', help='Collect live state and compare it with the policy')
    check.add_argument('--organization', default='Pick-Your-AI')
    check.add_argument('--exceptions', required=True, help='Private owner exception record (JSON, outside Git)')
    check.add_argument('--enrolled-readout', help='JSON list of repository names read from the App settings page')
    check.add_argument('--run-days', type=int, default=7, help='Lookback for Pullfrog runs in unexcepted private repositories')
    check.add_argument('--runs-since', help='Count runs from this UTC date or time (YYYY-MM-DD or YYYY-MM-DDTHH:MM:SSZ), e.g. a correction time; overrides --run-days')
    check.add_argument('--private-report', help='Write named findings here; must be outside the Git worktree')
    evaluate_cmd = sub.add_parser('evaluate', help='Compare a saved observation (offline)')
    evaluate_cmd.add_argument('--observation', required=True)
    evaluate_cmd.add_argument('--exceptions', required=True)
    args = parser.parse_args(argv)
    try:
        exceptions = read_exceptions(args.exceptions)
        if args.command == 'evaluate':
            observation = router.read_json(args.observation)
        else:
            if args.private_report and not _outside_worktree(args.private_report):
                raise router.RoutingError('--private-report must be outside the Git worktree')
            if args.private_report:
                router.distinct_paths([args.private_report, args.exceptions] + ([args.enrolled_readout] if args.enrolled_readout else []))
            since = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=args.run_days)).date().isoformat()
            if args.runs_since:
                try:
                    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}(T\d{2}:\d{2}:\d{2}Z)?', args.runs_since):
                        raise ValueError
                    dt.datetime.strptime(args.runs_since, '%Y-%m-%dT%H:%M:%SZ' if 'T' in args.runs_since else '%Y-%m-%d')
                except ValueError:
                    raise router.RoutingError('--runs-since must be a real YYYY-MM-DD or YYYY-MM-DDTHH:MM:SSZ') from None
                since = args.runs_since
            readout = read_enrolled_readout(args.enrolled_readout) if args.enrolled_readout else None
            observation = collect(api or router.GitHub(), args.organization, since, readout)
    except router.APIError as error:
        # The endpoint can name a private repository; print only the category.
        print(f'Cannot check Pullfrog scope: {error.category}' + (f' (HTTP {error.status})' if error.status else ''), file=sys.stderr)
        return 2
    except router.RoutingError as error:
        print(f'Cannot check Pullfrog scope: {error}', file=sys.stderr)
        return 2
    except (KeyError, TypeError, ValueError):
        print('Cannot check Pullfrog scope: unexpected API response shape', file=sys.stderr)
        return 2
    findings = evaluate(observation, exceptions)
    print(summary(observation, exceptions, findings))
    if getattr(args, 'private_report', None):
        router.atomic_write(args.private_report, json.dumps({'observation': observation, 'findings': findings}, indent=2) + '\n', private=True)
    return exit_status(observation, findings)


if __name__ == '__main__':
    sys.exit(main())
