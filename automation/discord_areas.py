"""Rewrite display areas in governance/organization-mapping.json to match the
Discord categories in governance/discord-layout.json.

The layout comes from pick-your-ai-discord-github-bridge:
    python bridge/sync.py --export-layout governance/discord-layout.json

Each area becomes one Discord category, in Discord order, holding the approved
teams the bridge places there. Repositories and Projects keep their area when it
still exists; an area that is not a category hands its repositories and Projects
to the category holding most of its teams. This never approves a team: teams
that have a Discord channel but are not on the public allowlist are listed so a
reviewed change can add them. Pass --ref with the issue or pull request that
approved a regrouping so every area records it. The mapping's top-level
decision_refs always include every area's refs.
"""
from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from governance import organization  # noqa: E402
from governance import router  # noqa: E402


def rebuild(mapping, layout, place=None, refs=None):
    approved = set(mapping['approved_public']['teams'])
    category_of = {r['team_id']: c['id'] for c in layout['categories'] for r in c['roles']}
    old = {a['id']: a for a in mapping['areas']}
    carried = list(dict.fromkeys(ref for a in mapping['areas'] for ref in a['decision_refs'])) or list(mapping['decision_refs'])
    areas = {c['id']: {'id': c['id'], 'name': c['name'],
                       'teams': [r['team_id'] for r in c['roles'] if r['team_id'] in approved],
                       'repositories': [], 'projects': [],
                       'decision_refs': list(dict.fromkeys(
                           (old[c['id']]['decision_refs'] if c['id'] in old else carried) + list(refs or [])))}
             for c in layout['categories']}
    unplaced = []
    for a in mapping['areas']:
        target = a['id'] if a['id'] in areas else (place or {}).get(a['id'])
        if target is None:
            votes = collections.Counter(category_of[t] for t in a['teams'] if t in category_of)
            target = votes.most_common(1)[0][0] if votes else None
        if target is None:
            unplaced.append(a['id'])
            continue
        for kind in ('repositories', 'projects'):
            for x in a[kind]:
                if x not in areas[target][kind]:
                    areas[target][kind].append(x)
    unapproved = sorted({(c['name'], ch['team_slug']) for c in layout['categories'] for ch in c['channels']
                         if ch['team_id'] not in approved})
    # The mapping's own refs cover every decision behind its current areas, so
    # it keeps describing the mapping as it is, not only its first approval.
    top = list(dict.fromkeys(list(mapping['decision_refs']) + [r for a in areas.values() for r in a['decision_refs']]))
    return {**mapping, 'decision_refs': top, 'areas': list(areas.values())}, unplaced, unapproved


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('--mapping', default='governance/organization-mapping.json')
    parser.add_argument('--layout', default='governance/discord-layout.json')
    parser.add_argument('--policy', default='governance/escalation-policy.json')
    parser.add_argument('--place', action='append', default=[], metavar='AREA=CATEGORY',
                        help='category for an old area that has no team in Discord')
    parser.add_argument('--ref', action='append', default=[], metavar='URL',
                        help='decision (issue or PR) behind this regrouping; added to every area')
    parser.add_argument('--check', action='store_true', help='exit 1 if the mapping is out of step; write nothing')
    args = parser.parse_args()
    mapping, layout = router.read_json(args.mapping), router.read_json(args.layout)
    new, unplaced, unapproved = rebuild(mapping, layout, dict(x.split('=', 1) for x in args.place), args.ref)
    for area in unplaced:
        print(f'area {area}: no team in any Discord category; its repositories and Projects need a manual area', file=sys.stderr)
    for cat, slug in unapproved:
        print(f'{cat}: #{slug} has a Discord channel but is not on the public allowlist', file=sys.stderr)
    if args.check:
        same = new == mapping
        print('in step' if same else 'out of step: run automation/discord_areas.py')
        return 0 if same and not unplaced else 1
    organization.validate_mapping(new, router.read_json(args.policy))
    organization.validate_discord_layout(layout, new)
    Path(args.mapping).write_text(json.dumps(new, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print(f'wrote {args.mapping}: {len(new["areas"])} areas')
    return 1 if unplaced else 0


if __name__ == '__main__':
    raise SystemExit(main())
