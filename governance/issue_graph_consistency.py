"""Pure, deterministic epic and dependency consistency checker (#86).

Consumes a normalized read-only issue collection snapshot (#85) and an optional
source/precedence configuration (#84) plus normalized checklist observations,
and returns structured, stably keyed findings and coverage diagnostics for
downstream reporting (#87).

Design invariants:
- Pure and offline: no network, subprocess, or filesystem access; inputs are
  never mutated.
- Canonical identity: edges are keyed by immutable issue node IDs and
  canonical direction:
    - ("parent", parent_id, child_id): parent/epic -> child
      (native `parent` child->parent, native `subIssues` parent->child, and
       declared `type == "parent"` subject->target collapse to one edge).
    - ("blocked_by", blocked_id, blocker_id): blocked -> blocker
      (native `blockedBy` from->to and declared `type == "blocked_by"`
       subject->target collapse to one edge).
- Unknown is a third state, not absence or completion: inaccessible nodes,
  missing/ambiguous checklist headings, and incomplete/truncated reads remain
  explicit in `coverage` and never produce false `missing_required_edge` or
  `cycle` findings. A closed epic with an unknown required child is reported
  explicitly (`closed_epic_unknown_required_child`).
- Candidate sources (`status == "candidate"`) are never enforced as accepted
  expectations.
- Findings carry deterministic SHA-256 keys independent of input ordering so
  repeated scans are byte-identical and fixing one relationship removes only
  that finding's key.
"""
from collections import defaultdict, deque
import hashlib
import json

SCHEMA_VERSION = 1

NATIVE_EDGE_TYPES = frozenset({"parent", "subIssues", "blockedBy"})
DECLARED_EDGE_TYPES = frozenset({"parent", "blocked_by"})
DISPOSITIONS = frozenset({"required", "optional", "deferred", "superseded", "withdrawn", "untracked"})
ACTIVE_DISPOSITIONS = frozenset({"required", "optional", "deferred"})
SOURCE_KINDS = frozenset({"checklist_section", "plan"})
SOURCE_STATUSES = frozenset({"accepted", "candidate"})
SECTION_STATUSES = frozenset({"present", "missing", "ambiguous"})
DISPOSITION_PRECEDENCE = (
    "required",
    "deferred",
    "optional",
    "untracked",
    "superseded",
    "withdrawn",
)
MAX_CYCLES_PER_SCC = 100
MAX_DFS_STEPS_PER_SCC = 50_000


def _nonempty_str(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty string")
    return value


def _normalize_title(text):
    return " ".join(text.strip().casefold().split())


def _finding_key(kind, *parts):
    payload = json.dumps([kind, *parts], separators=(",", ":"), sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _dedup_sorted_dicts(records):
    seen = {}
    for record in records:
        token = json.dumps(record, separators=(",", ":"), sort_keys=True)
        seen.setdefault(token, record)
    return [seen[token] for token in sorted(seen)]


def _parse_unknown_coverage(snapshot_unknown):
    global_truncated = False
    incomplete_nodes = set()
    incomplete_relations = defaultdict(set)  # node_id -> {"subIssues", "blockedBy"}
    normalized = []
    for entry in snapshot_unknown:
        if not isinstance(entry, dict):
            raise ValueError("snapshot.unknown entries must be dicts")
        resource = _nonempty_str(entry.get("resource"), "snapshot.unknown[].resource")
        reason = _nonempty_str(entry.get("reason"), "snapshot.unknown[].reason")
        normalized.append({"resource": resource, "reason": reason})
        if resource == "collection" or reason == "rate_limited":
            global_truncated = True
        elif resource.startswith("issue:"):
            rest = resource[len("issue:"):]
            parts = rest.split(":")
            nid = parts[0]
            if not nid:
                continue
            if len(parts) == 1:
                incomplete_nodes.add(nid)
            elif parts[1] in ("subIssues", "blockedBy"):
                incomplete_relations[nid].add(parts[1])
            elif parts[1] == "parent":
                incomplete_nodes.add(nid)
    return global_truncated, incomplete_nodes, incomplete_relations, _dedup_sorted_dicts(normalized)


def _extract_items(snapshot):
    raw_items = snapshot.get("items")
    if not isinstance(raw_items, dict):
        raise ValueError("snapshot.items must be a dict")
    items_info = {}
    unknown_nodes = []
    for node_id, item in raw_items.items():
        _nonempty_str(node_id, "snapshot.items key")
        if not isinstance(item, dict):
            raise ValueError(f"snapshot.items[{node_id!r}] must be a dict")
        declared_id = item.get("id", node_id)
        if declared_id != node_id:
            raise ValueError(f"snapshot.items[{node_id!r}].id mismatch: {declared_id!r}")
        observations = item.get("observations")
        if not isinstance(observations, list):
            raise ValueError(f"snapshot.items[{node_id!r}].observations must be a list")

        states = set()
        invalid_state = False
        repo_ids = set()
        aliases = set()
        titles = set()
        expanded_node = False

        top_title = item.get("title")
        if isinstance(top_title, str) and top_title.strip():
            titles.add(top_title.strip())

        for obs in observations:
            if not isinstance(obs, dict):
                raise ValueError(f"snapshot.items[{node_id!r}].observations entries must be dicts")
            raw_state = obs.get("state")
            if isinstance(raw_state, str) and raw_state.upper() in ("OPEN", "CLOSED"):
                states.add(raw_state.upper())
            else:
                invalid_state = True
            rid = obs.get("repository_id")
            if isinstance(rid, str) and rid.strip():
                repo_ids.add(rid)
            repo_name = obs.get("repository")
            num = obs.get("number")
            if isinstance(repo_name, str) and repo_name.strip() and type(num) is int and num >= 1:
                aliases.add(f"{repo_name}#{num}")
            obs_title = obs.get("title")
            if isinstance(obs_title, str) and obs_title.strip():
                titles.add(obs_title.strip())
            if obs.get("source") == f"issue:{node_id}":
                expanded_node = True

        for req in item.get("requested_aliases", []):
            if isinstance(req, dict):
                repo_name = req.get("repository")
                num = req.get("number")
                if isinstance(repo_name, str) and repo_name.strip() and type(num) is int and num >= 1:
                    aliases.add(f"{repo_name}#{num}")

        if not observations:
            state = "UNKNOWN"
            unknown_nodes.append({"id": node_id, "reason": "missing_observations"})
        elif invalid_state:
            state = "UNKNOWN"
            unknown_nodes.append({"id": node_id, "reason": "invalid_state"})
        elif len(states) > 1:
            state = "UNKNOWN"
            unknown_nodes.append({"id": node_id, "reason": "conflicting_state"})
        else:
            state = next(iter(states))

        if len(titles) == 1:
            resolved_title = next(iter(titles))
            title_status = "known"
        elif len(titles) > 1:
            resolved_title = None
            title_status = "ambiguous"
        else:
            resolved_title = None
            title_status = "unavailable"
        items_info[node_id] = {
            "id": node_id,
            "state": state,
            "repository_ids": sorted(repo_ids),
            "aliases": sorted(aliases),
            "title": resolved_title,
            "title_status": title_status,
            "expanded_node": expanded_node,
        }
    return items_info, unknown_nodes


def _normalize_native_edges(snapshot):
    raw_edges = snapshot.get("edges")
    if not isinstance(raw_edges, list):
        raise ValueError("snapshot.edges must be a list")
    native_edges = defaultdict(list)  # (type, subject_id, target_id) -> [provenance]
    raw_counts = defaultdict(list)  # (raw_type, from_id, to_id) -> [source]

    for edge in raw_edges:
        if not isinstance(edge, dict):
            raise ValueError("snapshot.edges entries must be dicts")
        from_id = _nonempty_str(edge.get("from"), "snapshot.edges[].from")
        to_id = _nonempty_str(edge.get("to"), "snapshot.edges[].to")
        raw_type = edge.get("type")
        if raw_type not in NATIVE_EDGE_TYPES:
            raise ValueError(f"unsupported native edge type: {raw_type!r}")
        source = _nonempty_str(edge.get("source", "native"), "snapshot.edges[].source")

        raw_counts[(raw_type, from_id, to_id)].append(source)
        if raw_type == "parent":
            canonical = ("parent", to_id, from_id)
        elif raw_type == "subIssues":
            canonical = ("parent", from_id, to_id)
        else:
            canonical = ("blocked_by", from_id, to_id)

        native_edges[canonical].append({
            "origin": "native",
            "raw_type": raw_type,
            "from": from_id,
            "to": to_id,
            "source": source,
        })

    duplicate_findings = []
    for (raw_type, from_id, to_id), sources in sorted(raw_counts.items()):
        if len(sources) > 1:
            if raw_type == "parent":
                edge_type, subject_id, target_id = "parent", to_id, from_id
            elif raw_type == "subIssues":
                edge_type, subject_id, target_id = "parent", from_id, to_id
            else:
                edge_type, subject_id, target_id = "blocked_by", from_id, to_id
            source_key = f"native:{raw_type}"
            duplicate_findings.append({
                "key": _finding_key("duplicate_edge", edge_type, subject_id, target_id, source_key),
                "kind": "duplicate_edge",
                "nodes": sorted({subject_id, target_id}),
                "details": {
                    "relation_type": edge_type,
                    "subject_id": subject_id,
                    "target_id": target_id,
                    "source_key": source_key,
                    "occurrences": len(sources),
                },
                "provenance": _dedup_sorted_dicts([
                    {"origin": "native", "raw_type": raw_type, "from": from_id, "to": to_id, "source": s}
                    for s in sources
                ]),
            })
    return native_edges, duplicate_findings


def _normalize_config(config):
    if config is None:
        return {}, [], [], 0
    if not isinstance(config, dict):
        raise ValueError("config must be a dict or None")
    if config.get("schema_version") != 1:
        raise ValueError("config.schema_version must be 1")
    sources = config.get("sources")
    if not isinstance(sources, list):
        raise ValueError("config.sources must be a list")

    declared_edges = defaultdict(list)  # (type, subject_id, target_id) -> [entry]
    duplicate_findings = []
    ignored_candidates = []
    accepted_count = 0

    for source in sources:
        if not isinstance(source, dict):
            raise ValueError("config.sources entries must be dicts")
        status = source.get("status")
        if status not in SOURCE_STATUSES:
            raise ValueError(f"unsupported source status: {status!r}")
        kind = source.get("kind")
        if kind not in SOURCE_KINDS:
            raise ValueError(f"unsupported source kind: {kind!r}")
        repo_id = _nonempty_str(source.get("repository_id"), "source.repository_id")
        location = _nonempty_str(source.get("location"), "source.location")
        decision = _nonempty_str(source.get("decision"), "source.decision")
        section = source.get("section")
        if kind == "checklist_section":
            section = _nonempty_str(section, "checklist_section source.section")
        elif section is not None:
            section = _nonempty_str(section, "source.section")

        if status == "candidate":
            ignored_candidates.append({
                "repository_id": repo_id,
                "kind": kind,
                "location": location,
                **({"section": section} if section else {}),
                "reason": "candidate_source_not_accepted",
            })
            continue

        accepted_count += 1
        source_key = f"{kind}:{repo_id}:{location}" + (f"#{section}" if section else "")
        relations = source.get("relations", [])
        if not isinstance(relations, list):
            raise ValueError("source.relations must be a list")

        per_source = defaultdict(list)
        for rel in relations:
            if not isinstance(rel, dict):
                raise ValueError("source.relations entries must be dicts")
            rel_type = rel.get("type")
            if rel_type not in DECLARED_EDGE_TYPES:
                raise ValueError(f"unsupported declared relation type: {rel_type!r}")
            disposition = rel.get("disposition")
            if disposition not in DISPOSITIONS:
                raise ValueError(f"unsupported relation disposition: {disposition!r}")
            subj = rel.get("subject")
            targ = rel.get("target")
            if not isinstance(subj, dict) or not isinstance(targ, dict):
                raise ValueError("relation subject and target must be dicts")
            subject_id = _nonempty_str(subj.get("id"), "relation.subject.id")
            subject_alias = _nonempty_str(subj.get("alias"), "relation.subject.alias")
            target_id = _nonempty_str(targ.get("id"), "relation.target.id")
            target_alias = _nonempty_str(targ.get("alias"), "relation.target.alias")
            provenance_url = _nonempty_str(rel.get("provenance"), "relation.provenance")
            rel_decision = _nonempty_str(rel.get("decision"), "relation.decision")

            entry = {
                "source_key": source_key,
                "kind": kind,
                "repository_id": repo_id,
                "location": location,
                "source_decision": decision,
                "section": section,
                "disposition": disposition,
                "subject_alias": subject_alias,
                "target_alias": target_alias,
                "provenance": {
                    "origin": "declared",
                    "source_kind": kind,
                    "source_key": source_key,
                    "location": location,
                    **({"section": section} if section else {}),
                    "provenance": provenance_url,
                    "decision": rel_decision,
                    "disposition": disposition,
                },
            }
            canonical = (rel_type, subject_id, target_id)
            per_source[canonical].append(entry)
            declared_edges[canonical].append(entry)

        for (rel_type, subject_id, target_id), entries in sorted(per_source.items()):
            if len(entries) > 1:
                duplicate_findings.append({
                    "key": _finding_key("duplicate_edge", rel_type, subject_id, target_id, source_key),
                    "kind": "duplicate_edge",
                    "nodes": sorted({subject_id, target_id}),
                    "details": {
                        "relation_type": rel_type,
                        "subject_id": subject_id,
                        "target_id": target_id,
                        "source_key": source_key,
                        "location": location,
                        "occurrences": len(entries),
                        "dispositions": sorted({e["disposition"] for e in entries}),
                    },
                    "provenance": _dedup_sorted_dicts([e["provenance"] for e in entries]),
                })

    return declared_edges, duplicate_findings, _dedup_sorted_dicts(ignored_candidates), accepted_count


def _normalize_checklists(snapshot, explicit_checklists):
    combined = []
    snap_lists = snapshot.get("checklists", [])
    if not isinstance(snap_lists, list):
        raise ValueError("snapshot.checklists must be a list")
    combined.extend(snap_lists)
    if explicit_checklists is not None:
        if not isinstance(explicit_checklists, list):
            raise ValueError("checklists must be a list or None")
        combined.extend(explicit_checklists)

    accepted = []
    ignored_candidates = []
    unknown_checklists = []
    for cl in combined:
        if not isinstance(cl, dict):
            raise ValueError("checklist entries must be dicts")
        source_id = _nonempty_str(cl.get("source_id"), "checklist.source_id")
        location = _nonempty_str(cl.get("location"), "checklist.location")
        section = _nonempty_str(cl.get("section"), "checklist.section")
        status = cl.get("status", "accepted")
        if status not in SOURCE_STATUSES:
            raise ValueError(f"unsupported checklist status: {status!r}")
        section_status = cl.get("section_status", "present")
        if section_status not in SECTION_STATUSES:
            raise ValueError(f"unsupported checklist section_status: {section_status!r}")

        if status == "candidate":
            ignored_candidates.append({
                "source_id": source_id,
                "kind": "checklist_section",
                "location": location,
                "section": section,
                "reason": "candidate_source_not_accepted",
            })
            continue
        if section_status != "present":
            unknown_checklists.append({
                "source_id": source_id,
                "location": location,
                "section": section,
                "reason": f"checklist_section_{section_status}",
            })
            continue

        rows = cl.get("rows", [])
        if not isinstance(rows, list):
            raise ValueError("checklist.rows must be a list")
        parsed_rows = []
        seen_row_indices = set()
        for idx, row in enumerate(rows, start=1):
            if not isinstance(row, dict):
                raise ValueError("checklist.rows entries must be dicts")
            row_index = row.get("row_index", idx)
            if type(row_index) is not int or row_index < 1:
                raise ValueError("checklist row_index must be a positive int")
            if row_index in seen_row_indices:
                raise ValueError(f"duplicate checklist row_index: {row_index}")
            seen_row_indices.add(row_index)
            checked = row.get("checked")
            if type(checked) is not bool:
                raise ValueError("checklist row.checked must be a bool")
            raw_text = _nonempty_str(row.get("raw_text"), "checklist row.raw_text")
            referenced_alias = row.get("referenced_alias")
            if referenced_alias is not None:
                referenced_alias = _nonempty_str(referenced_alias, "checklist row.referenced_alias")
            target_id = row.get("target_id")
            if target_id is not None:
                target_id = _nonempty_str(target_id, "checklist row.target_id")
            expected_id = row.get("expected_id")
            if expected_id is not None:
                expected_id = _nonempty_str(expected_id, "checklist row.expected_id")
            expected_title = row.get("expected_title")
            if expected_title is not None and not isinstance(expected_title, str):
                raise ValueError("checklist row.expected_title must be a string or None")
            line = row.get("line")
            if line is not None and (type(line) is not int or line < 1):
                raise ValueError("checklist row.line must be a positive int or None")
            disposition = row.get("disposition", "required")
            if disposition not in DISPOSITIONS:
                raise ValueError(f"unsupported checklist row disposition: {disposition!r}")
            parsed_rows.append({
                "row_index": row_index,
                "line": line,
                "raw_text": raw_text,
                "checked": checked,
                "referenced_alias": referenced_alias,
                "target_id": target_id,
                "expected_id": expected_id,
                "expected_title": expected_title.strip() if isinstance(expected_title, str) and expected_title.strip() else None,
                "disposition": disposition,
            })

        accepted.append({
            "source_id": source_id,
            "location": location,
            "section": section,
            "source_key": f"checklist_section:{source_id}:{location}#{section}",
            "rows": parsed_rows,
        })

    return accepted, ignored_candidates, _dedup_sorted_dicts(unknown_checklists)


def _tarjan_scc_iterative(adjacency):
    """Iterative Tarjan's SCC over nodes sorted by immutable ID."""
    nodes = sorted(set(adjacency.keys()) | {v for vs in adjacency.values() for v in vs})
    index_counter = 0
    indices = {}
    lowlink = {}
    stack = []
    on_stack = set()
    sccs = []

    for root in nodes:
        if root in indices:
            continue
        call_stack = [(root, 0, sorted(adjacency.get(root, ())))]
        indices[root] = lowlink[root] = index_counter
        index_counter += 1
        stack.append(root)
        on_stack.add(root)

        while call_stack:
            v, pos, neighbors = call_stack[-1]
            if pos < len(neighbors):
                call_stack[-1] = (v, pos + 1, neighbors)
                w = neighbors[pos]
                if w not in indices:
                    indices[w] = lowlink[w] = index_counter
                    index_counter += 1
                    stack.append(w)
                    on_stack.add(w)
                    call_stack.append((w, 0, sorted(adjacency.get(w, ()))))
                elif w in on_stack:
                    if indices[w] < lowlink[v]:
                        lowlink[v] = indices[w]
            else:
                call_stack.pop()
                if call_stack:
                    parent = call_stack[-1][0]
                    if lowlink[v] < lowlink[parent]:
                        lowlink[parent] = lowlink[v]
                if lowlink[v] == indices[v]:
                    component = []
                    while True:
                        w = stack.pop()
                        on_stack.remove(w)
                        component.append(w)
                        if w == v:
                            break
                    sccs.append(sorted(component))
    return sorted(sccs)


def _find_cycles_deterministic(adjacency):
    """Find deterministic elementary cycles (rotated to start at smallest ID).

    Self-links are excluded here and handled by the dedicated self_link rule.
    """
    cycles = []
    truncations = []
    sccs = _tarjan_scc_iterative(adjacency)

    for scc in sccs:
        if len(scc) < 2:
            continue
        scc_set = set(scc)
        scc_cycles = []
        steps = 0
        truncated = False

        for idx, start in enumerate(scc):
            if truncated:
                break
            allowed = set(scc[idx:])
            # Reverse BFS inside `allowed` to prune nodes that cannot return to `start`.
            rev = defaultdict(list)
            for u in allowed:
                for v in adjacency.get(u, ()):
                    if v in allowed and u != v:
                        rev[v].append(u)
            can_reach = {start}
            q = deque([start])
            while q:
                cur = q.popleft()
                for prev in rev.get(cur, ()):
                    if prev not in can_reach:
                        can_reach.add(prev)
                        q.append(prev)
            if len(can_reach) < 2:
                continue

            sub_adj = {
                u: sorted(v for v in adjacency.get(u, ()) if v in can_reach and v != u)
                for u in can_reach
            }

            path = [start]
            in_path = {start}
            dfs_stack = [(start, 0, sub_adj.get(start, []))]
            while dfs_stack:
                u, pos, neighbors = dfs_stack[-1]
                if pos < len(neighbors):
                    dfs_stack[-1] = (u, pos + 1, neighbors)
                    steps += 1
                    if steps > MAX_DFS_STEPS_PER_SCC:
                        truncated = True
                        break
                    w = neighbors[pos]
                    if w == start:
                        scc_cycles.append(path + [start])
                        if len(scc_cycles) >= MAX_CYCLES_PER_SCC:
                            truncated = True
                            break
                    elif w not in in_path:
                        path.append(w)
                        in_path.add(w)
                        dfs_stack.append((w, 0, sub_adj.get(w, [])))
                else:
                    dfs_stack.pop()
                    popped = path.pop()
                    in_path.remove(popped)

        cycles.extend(scc_cycles)
        if truncated:
            truncations.append({"scc_min_node": scc[0], "scc_size": len(scc), "cycles_reported": len(scc_cycles)})

    unique = sorted({tuple(c) for c in cycles})
    return [list(c) for c in unique], truncations


def _pick_disposition(dispositions):
    for candidate in DISPOSITION_PRECEDENCE:
        if candidate in dispositions:
            return candidate
    return sorted(dispositions)[0]


def check_consistency(snapshot, config=None, *, checklists=None):
    """Validate epic hierarchy and dependency consistency on a normalized snapshot.

    Returns a deterministic, JSON-serializable report dict with `schema_version`,
    `status` (`consistent` | `inconsistent` | `incomplete`), `complete`,
    `findings`, `relations`, `dispositions`, and `coverage`.
    """
    if not isinstance(snapshot, dict):
        raise ValueError("snapshot must be a dict")
    if type(snapshot.get("complete")) is not bool:
        raise ValueError("snapshot.complete must be a bool")
    if not isinstance(snapshot.get("unknown"), list):
        raise ValueError("snapshot.unknown must be a list")

    global_truncated, incomplete_nodes, incomplete_relations, snapshot_unknown = (
        _parse_unknown_coverage(snapshot["unknown"])
    )
    items_info, unknown_nodes = _extract_items(snapshot)
    native_edges, native_dup_findings = _normalize_native_edges(snapshot)
    declared_edges, declared_dup_findings, ignored_candidates, accepted_sources = _normalize_config(config)
    accepted_checklists, cl_candidates, unknown_checklists = _normalize_checklists(snapshot, checklists)
    ignored_candidates = _dedup_sorted_dicts(ignored_candidates + cl_candidates)

    findings = []
    findings.extend(native_dup_findings)
    findings.extend(declared_dup_findings)

    inaccessible_nodes = set()
    unknown_edges = []
    unknown_checklist_rows = []

    def is_accessible(nid):
        return nid in items_info

    def node_state(nid):
        info = items_info.get(nid)
        return info["state"] if info is not None else "UNKNOWN"

    def native_edge_known(edge_type, subject_id, target_id):
        """Return True iff absence of this native edge can be established with certainty."""
        if not (is_accessible(subject_id) and is_accessible(target_id)):
            return False
        if global_truncated:
            return False
        if edge_type == "parent":
            # Both parent's subIssues and child's parent must be expanded and free of collection errors.
            if not (items_info[subject_id]["expanded_node"] and items_info[target_id]["expanded_node"]):
                return False
            if subject_id in incomplete_nodes or target_id in incomplete_nodes:
                return False
            if "subIssues" in incomplete_relations.get(subject_id, ()):
                return False
            return True
        # blocked_by: subject must be expanded and its blockedBy list must be complete.
        if not items_info[subject_id]["expanded_node"]:
            return False
        if subject_id in incomplete_nodes:
            return False
        if "blockedBy" in incomplete_relations.get(subject_id, ()):
            return False
        return True

    # Process accepted checklists first so valid checklist rows participate in canonical relations
    # and broken checklist links do not produce spurious secondary findings.
    checklist_declared = defaultdict(list)  # ("parent", epic_id, child_id) -> [entry]
    for cl in accepted_checklists:
        source_id = cl["source_id"]
        location = cl["location"]
        section = cl["section"]
        source_key = cl["source_key"]
        if not is_accessible(source_id):
            inaccessible_nodes.add(source_id)

        per_checklist_targets = defaultdict(list)
        for row in cl["rows"]:
            row_index = row["row_index"]
            line = row["line"]
            raw_text = row["raw_text"]
            checked = row["checked"]
            referenced_alias = row["referenced_alias"]
            target_id = row["target_id"]
            expected_id = row["expected_id"]
            expected_title = row["expected_title"]
            disposition = row["disposition"]

            row_prov = {
                "origin": "checklist",
                "source_kind": "checklist_section",
                "source_key": source_key,
                "source_id": source_id,
                "location": location,
                "section": section,
                "row_index": row_index,
                **({"line": line} if line is not None else {}),
                "raw_text": raw_text,
                "disposition": disposition,
            }

            if target_id is None:
                unknown_checklist_rows.append({
                    "source_id": source_id,
                    "location": location,
                    "section": section,
                    "row_index": row_index,
                    **({"line": line} if line is not None else {}),
                    "disposition": disposition,
                    "reason": "unresolved_target",
                })
                if expected_id is not None and not is_accessible(expected_id):
                    inaccessible_nodes.add(expected_id)
                continue

            # Check target_id vs expected_id BEFORE accessibility short-circuiting so a wrong link
            # to an inaccessible node is still flagged deterministically and never added to relations.
            target_accessible = is_accessible(target_id)
            if expected_id is not None and target_id != expected_id:
                if not target_accessible:
                    inaccessible_nodes.add(target_id)
                if not is_accessible(expected_id):
                    inaccessible_nodes.add(expected_id)
                observed_title = items_info[target_id]["title"] if target_accessible else None
                link_nodes = sorted({source_id, target_id, expected_id})
                findings.append({
                    "key": _finding_key(
                        "wrong_checklist_link",
                        source_key,
                        row_index,
                        referenced_alias or "",
                        target_id,
                        "target_id_mismatch",
                    ),
                    "kind": "wrong_checklist_link",
                    "nodes": link_nodes,
                    "details": {
                        "source_id": source_id,
                        "location": location,
                        "section": section,
                        "row_index": row_index,
                        **({"line": line} if line is not None else {}),
                        "raw_text": raw_text,
                        "referenced_alias": referenced_alias,
                        "target_id": target_id,
                        "expected_id": expected_id,
                        **({"expected_title": expected_title} if expected_title is not None else {}),
                        **({"observed_title": observed_title} if observed_title is not None else {}),
                        "reason": "target_id_mismatch",
                        "disposition": disposition,
                    },
                    "provenance": [row_prov],
                })
                continue

            if not target_accessible:
                inaccessible_nodes.add(target_id)
                unknown_checklist_rows.append({
                    "source_id": source_id,
                    "location": location,
                    "section": section,
                    "row_index": row_index,
                    **({"line": line} if line is not None else {}),
                    "target_id": target_id,
                    "disposition": disposition,
                    "reason": "inaccessible_target",
                })
                # Duplicate row inside the same checklist section (kept 1:1 with checklist_declared).
                per_checklist_targets[target_id].append(row_prov)
                # Retain the declared relation for every disposition so relations and dispositions
                # stay explicit; downstream rules still filter inactive dispositions.
                checklist_declared[("parent", source_id, target_id)].append({
                    "source_key": source_key,
                    "disposition": disposition,
                    "provenance": row_prov,
                })
                continue

            # Check for mismatched title on the resolved accessible node.
            link_reason = None
            observed_title = items_info[target_id]["title"]
            title_status = items_info[target_id]["title_status"]
            if expected_title is not None:
                if observed_title is None:
                    unknown_checklist_rows.append({
                        "source_id": source_id,
                        "location": location,
                        "section": section,
                        "row_index": row_index,
                        **({"line": line} if line is not None else {}),
                        "target_id": target_id,
                        "expected_title": expected_title,
                        "disposition": disposition,
                        "reason": "ambiguous_title" if title_status == "ambiguous" else "unavailable_title",
                    })
                elif _normalize_title(expected_title) != _normalize_title(observed_title):
                    link_reason = "title_mismatch"

            if link_reason is not None:
                link_nodes = sorted({source_id, target_id} | ({expected_id} if expected_id else set()))
                findings.append({
                    "key": _finding_key(
                        "wrong_checklist_link",
                        source_key,
                        row_index,
                        referenced_alias or "",
                        target_id,
                        link_reason,
                    ),
                    "kind": "wrong_checklist_link",
                    "nodes": link_nodes,
                    "details": {
                        "source_id": source_id,
                        "location": location,
                        "section": section,
                        "row_index": row_index,
                        **({"line": line} if line is not None else {}),
                        "raw_text": raw_text,
                        "referenced_alias": referenced_alias,
                        "target_id": target_id,
                        **({"expected_id": expected_id} if expected_id is not None else {}),
                        **({"expected_title": expected_title} if expected_title is not None else {}),
                        **({"observed_title": observed_title} if observed_title is not None else {}),
                        "reason": link_reason,
                        "disposition": disposition,
                    },
                    "provenance": [row_prov],
                })
                continue

            # Duplicate row inside the same checklist section.
            per_checklist_targets[target_id].append(row_prov)

            # Checklist row state vs observed issue state (ignore superseded/withdrawn/untracked).
            if disposition in ACTIVE_DISPOSITIONS:
                obs_state = node_state(target_id)
                if obs_state == "OPEN" and checked:
                    direction = "checked_but_open"
                elif obs_state == "CLOSED" and not checked:
                    direction = "unchecked_but_closed"
                else:
                    direction = None
                if direction is not None:
                    findings.append({
                        "key": _finding_key(
                            "checklist_state_mismatch",
                            source_key,
                            row_index,
                            target_id,
                            direction,
                        ),
                        "kind": "checklist_state_mismatch",
                        "nodes": sorted({source_id, target_id}),
                        "details": {
                            "source_id": source_id,
                            "location": location,
                            "section": section,
                            "row_index": row_index,
                            **({"line": line} if line is not None else {}),
                            "raw_text": raw_text,
                            "referenced_alias": referenced_alias,
                            "target_id": target_id,
                            "checked": checked,
                            "observed_state": obs_state,
                            "direction": direction,
                            "disposition": disposition,
                        },
                        "provenance": [row_prov],
                    })

            checklist_declared[("parent", source_id, target_id)].append({
                "source_key": source_key,
                "disposition": disposition,
                "provenance": row_prov,
            })

        for target_id, provs in sorted(per_checklist_targets.items()):
            if len(provs) > 1:
                findings.append({
                    "key": _finding_key("duplicate_edge", "parent", source_id, target_id, source_key),
                    "kind": "duplicate_edge",
                    "nodes": sorted({source_id, target_id}),
                    "details": {
                        "relation_type": "parent",
                        "subject_id": source_id,
                        "target_id": target_id,
                        "source_key": source_key,
                        "location": location,
                        "section": section,
                        "occurrences": len(provs),
                    },
                    "provenance": _dedup_sorted_dicts(provs),
                })

    # Merge canonical edges across native observations, accepted config declarations, and checklists.
    all_keys = sorted(set(native_edges) | set(declared_edges) | set(checklist_declared))
    canonical_relations = {}  # key -> record

    for key in all_keys:
        edge_type, subject_id, target_id = key
        for nid in (subject_id, target_id):
            if not is_accessible(nid):
                inaccessible_nodes.add(nid)

        nat_provs = native_edges.get(key, [])
        dec_entries = declared_edges.get(key, [])
        cl_entries = checklist_declared.get(key, [])
        all_declared = dec_entries + cl_entries

        if all_declared:
            disps = {e["disposition"] for e in all_declared}
            disposition = _pick_disposition(disps)
            disposition_source = "declared"
            if len(disps) > 1:
                findings.append({
                    "key": _finding_key("conflicting_disposition", edge_type, subject_id, target_id),
                    "kind": "conflicting_disposition",
                    "nodes": sorted({subject_id, target_id}),
                    "details": {
                        "relation_type": edge_type,
                        "subject_id": subject_id,
                        "target_id": target_id,
                        "dispositions": sorted(disps),
                        "effective_disposition": disposition,
                    },
                    "provenance": _dedup_sorted_dicts([e["provenance"] for e in all_declared]),
                })
        else:
            disposition = "required"
            disposition_source = "native_default"

        if nat_provs:
            observed = "present"
        elif native_edge_known(edge_type, subject_id, target_id):
            observed = "absent"
        else:
            observed = "unknown"

        provenance = _dedup_sorted_dicts(
            list(nat_provs) + [e["provenance"] for e in all_declared]
        )
        canonical_relations[key] = {
            "type": edge_type,
            "subject_id": subject_id,
            "target_id": target_id,
            "disposition": disposition,
            "disposition_source": disposition_source,
            "observed": observed,
            "declared": bool(all_declared),
            "declared_source_keys": sorted({e["source_key"] for e in all_declared}),
            "provenance": provenance,
        }

    # Rule 1: Self-links (native always; declared if active disposition).
    for key, rel in sorted(canonical_relations.items()):
        edge_type, subject_id, target_id = key
        if subject_id != target_id:
            continue
        if rel["observed"] != "present" and rel["disposition"] not in ACTIVE_DISPOSITIONS:
            continue
        findings.append({
            "key": _finding_key("self_link", edge_type, subject_id),
            "kind": "self_link",
            "nodes": [subject_id],
            "details": {
                "relation_type": edge_type,
                "node_id": subject_id,
                "disposition": rel["disposition"],
                "observed": rel["observed"],
            },
            "provenance": rel["provenance"],
        })

    # Rule 5: Wrong parents (observed vs declared mismatch, multiple observed parents, multiple declared parents).
    observed_parents = defaultdict(set)
    declared_active_parents = defaultdict(set)
    for (edge_type, parent_id, child_id), rel in canonical_relations.items():
        if edge_type != "parent" or parent_id == child_id:
            continue
        if rel["observed"] == "present":
            observed_parents[child_id].add(parent_id)
        if rel["declared"] and rel["disposition"] in ACTIVE_DISPOSITIONS:
            declared_active_parents[child_id].add(parent_id)

    parent_mismatch_edges = set()
    all_children = sorted(set(observed_parents) | set(declared_active_parents))
    for child_id in all_children:
        obs_p = sorted(observed_parents.get(child_id, ()))
        exp_p = sorted(declared_active_parents.get(child_id, ()))

        if len(obs_p) > 1:
            provs = []
            for p in obs_p:
                provs.extend(canonical_relations[("parent", p, child_id)]["provenance"])
            findings.append({
                "key": _finding_key("wrong_parent", child_id, "multiple_observed_parents", obs_p),
                "kind": "wrong_parent",
                "nodes": sorted({child_id, *obs_p}),
                "details": {
                    "child_id": child_id,
                    "reason": "multiple_observed_parents",
                    "observed_parent_ids": obs_p,
                    "expected_parent_ids": exp_p,
                },
                "provenance": _dedup_sorted_dicts(provs),
            })

        if len(exp_p) > 1:
            provs = []
            for p in exp_p:
                provs.extend(canonical_relations[("parent", p, child_id)]["provenance"])
            findings.append({
                "key": _finding_key("wrong_parent", child_id, "multiple_declared_parents", exp_p),
                "kind": "wrong_parent",
                "nodes": sorted({child_id, *exp_p}),
                "details": {
                    "child_id": child_id,
                    "reason": "multiple_declared_parents",
                    "expected_parent_ids": exp_p,
                    "observed_parent_ids": obs_p,
                },
                "provenance": _dedup_sorted_dicts(provs),
            })

        if obs_p and exp_p:
            # Check each expected active parent against observed parent(s).
            obs_set = set(obs_p)
            for p_exp in exp_p:
                if p_exp in obs_set:
                    continue
                if not is_accessible(child_id):
                    continue
                parent_mismatch_edges.add(("parent", p_exp, child_id))
                provs = list(canonical_relations[("parent", p_exp, child_id)]["provenance"])
                for p_obs in obs_p:
                    provs.extend(canonical_relations[("parent", p_obs, child_id)]["provenance"])
                findings.append({
                    "key": _finding_key("wrong_parent", child_id, "parent_mismatch", p_exp, obs_p),
                    "kind": "wrong_parent",
                    "nodes": sorted({child_id, p_exp, *obs_p}),
                    "details": {
                        "child_id": child_id,
                        "reason": "parent_mismatch",
                        "expected_parent_id": p_exp,
                        "observed_parent_id": obs_p[0] if len(obs_p) == 1 else None,
                        "expected_parent_ids": [p_exp],
                        "observed_parent_ids": obs_p,
                    },
                    "provenance": _dedup_sorted_dicts(provs),
                })

    # Rule 4: Missing required edges (only when definite; unknown goes to coverage).
    for key, rel in sorted(canonical_relations.items()):
        edge_type, subject_id, target_id = key
        if subject_id == target_id or not rel["declared"]:
            continue
        if rel["observed"] == "unknown":
            unknown_edges.append({
                "type": edge_type,
                "subject_id": subject_id,
                "target_id": target_id,
                "disposition": rel["disposition"],
                "reason": "inaccessible_endpoint_or_incomplete_collection",
            })
            continue
        if rel["disposition"] != "required":
            continue
        if rel["observed"] == "absent" and key not in parent_mismatch_edges:
            findings.append({
                "key": _finding_key("missing_required_edge", edge_type, subject_id, target_id),
                "kind": "missing_required_edge",
                "nodes": sorted({subject_id, target_id}),
                "details": {
                    "relation_type": edge_type,
                    "subject_id": subject_id,
                    "target_id": target_id,
                    "disposition": rel["disposition"],
                    "source_keys": rel["declared_source_keys"],
                },
                "provenance": rel["provenance"],
            })

    # Rule 2: Deterministic cross-repository cycles per active relation graph.
    cycle_truncations = []
    for edge_type in ("blocked_by", "parent"):
        adjacency = defaultdict(set)
        for (rtype, subject_id, target_id), rel in canonical_relations.items():
            if rtype != edge_type or subject_id == target_id:
                continue
            if rel["disposition"] not in ACTIVE_DISPOSITIONS and rel["observed"] != "present":
                continue
            if not (is_accessible(subject_id) and is_accessible(target_id)):
                continue
            adjacency[subject_id].add(target_id)

        chains, truncs = _find_cycles_deterministic(adjacency)
        for t in truncs:
            cycle_truncations.append({"relation_type": edge_type, **t})
        for chain in chains:
            cycle_nodes = chain[:-1]
            chain_edges = []
            provs = []
            repos = set()
            for nid in cycle_nodes:
                repos.update(items_info[nid]["repository_ids"])
            for u, v in zip(chain, chain[1:]):
                rel = canonical_relations[(edge_type, u, v)]
                chain_edges.append({"from": u, "to": v, "disposition": rel["disposition"], "observed": rel["observed"]})
                provs.extend(rel["provenance"])
            sorted_repos = sorted(repos)
            findings.append({
                "key": _finding_key("cycle", edge_type, chain),
                "kind": "cycle",
                "nodes": cycle_nodes,
                "details": {
                    "relation_type": edge_type,
                    "chain": chain,
                    "edges": chain_edges,
                    "repositories": sorted_repos,
                    "cross_repository": len(sorted_repos) > 1,
                },
                "provenance": _dedup_sorted_dicts(provs),
            })

    # Rule 7: Closed epics with unfinished or unknown required children.
    for (edge_type, epic_id, child_id), rel in sorted(canonical_relations.items()):
        if edge_type != "parent" or epic_id == child_id:
            continue
        if rel["disposition"] != "required":
            continue
        if node_state(epic_id) != "CLOSED":
            continue
        child_state = node_state(child_id)
        if child_state == "OPEN":
            findings.append({
                "key": _finding_key("closed_epic_unfinished_required_work", epic_id, child_id),
                "kind": "closed_epic_unfinished_required_work",
                "nodes": sorted({epic_id, child_id}),
                "details": {
                    "epic_id": epic_id,
                    "child_id": child_id,
                    "epic_state": "CLOSED",
                    "child_state": "OPEN",
                    "disposition": rel["disposition"],
                },
                "provenance": rel["provenance"],
            })
        elif child_state == "UNKNOWN":
            findings.append({
                "key": _finding_key("closed_epic_unknown_required_child", epic_id, child_id),
                "kind": "closed_epic_unknown_required_child",
                "nodes": sorted({epic_id, child_id}),
                "details": {
                    "epic_id": epic_id,
                    "child_id": child_id,
                    "epic_state": "CLOSED",
                    "child_state": "UNKNOWN",
                    "disposition": rel["disposition"],
                    "reason": "inaccessible_or_unknown_child_state",
                },
                "provenance": rel["provenance"],
            })

    # Deterministic final output assembly.
    findings.sort(key=lambda f: (f["kind"], f["key"], json.dumps(f, separators=(",", ":"), sort_keys=True)))

    relations_out = []
    dispositions_out = {d: [] for d in ("optional", "deferred", "superseded", "withdrawn", "untracked")}
    for key, rel in sorted(canonical_relations.items()):
        record = {
            "type": rel["type"],
            "subject_id": rel["subject_id"],
            "target_id": rel["target_id"],
            "disposition": rel["disposition"],
            "disposition_source": rel["disposition_source"],
            "observed": rel["observed"],
            "subject_state": node_state(rel["subject_id"]),
            "target_state": node_state(rel["target_id"]),
            "provenance": rel["provenance"],
        }
        relations_out.append(record)
        if rel["disposition"] in dispositions_out:
            dispositions_out[rel["disposition"]].append({
                "type": rel["type"],
                "subject_id": rel["subject_id"],
                "target_id": rel["target_id"],
                "observed": rel["observed"],
                "subject_state": record["subject_state"],
                "target_state": record["target_state"],
            })

    sorted_inaccessible = sorted(inaccessible_nodes)
    sorted_unknown_nodes = _dedup_sorted_dicts(unknown_nodes)
    sorted_unknown_edges = _dedup_sorted_dicts(unknown_edges)
    sorted_unknown_cl_rows = _dedup_sorted_dicts(unknown_checklist_rows)

    complete = bool(
        snapshot["complete"]
        and not sorted_inaccessible
        and not sorted_unknown_nodes
        and not sorted_unknown_edges
        and not unknown_checklists
        and not sorted_unknown_cl_rows
        and not cycle_truncations
    )
    if findings:
        status = "inconsistent"
    elif complete:
        status = "consistent"
    else:
        status = "incomplete"

    return {
        "schema_version": SCHEMA_VERSION,
        "status": status,
        "complete": complete,
        "findings": findings,
        "relations": relations_out,
        "dispositions": dispositions_out,
        "coverage": {
            "snapshot_complete": snapshot["complete"],
            "items_observed": len(items_info),
            "edges_canonical": len(relations_out),
            "accepted_sources": accepted_sources,
            "ignored_candidate_sources": ignored_candidates,
            "inaccessible_nodes": sorted_inaccessible,
            "unknown_nodes": sorted_unknown_nodes,
            "unknown_edges": sorted_unknown_edges,
            "unknown_checklists": unknown_checklists,
            "unknown_checklist_rows": sorted_unknown_cl_rows,
            "snapshot_unknown": snapshot_unknown,
            "cycle_truncations": cycle_truncations,
        },
    }
