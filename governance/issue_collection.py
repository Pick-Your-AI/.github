"""Bounded, read-only GitHub issue relationship collection.

IDs are GitHub node IDs; a changed location alone does not prove identity.
Results may contain private data and must not be published. A result with unknown
entries is partial and must not be interpreted as absence.
"""
from collections import deque
from itertools import islice
import copy

try:
    from .router import APIError, GitHub
except ImportError:  # Direct local invocation from governance/
    from router import APIError, GitHub

FIELDS = "id number title state url repository { id nameWithOwner }"
LOOKUP = """query CollectionLookup($owner: String!, $name: String!, $number: Int!) {
  repository(owner: $owner, name: $name) { id nameWithOwner issue(number: $number) { %s } }
}""" % FIELDS
NODE = """query CollectionNode($id: ID!) {
  node(id: $id) { ... on Issue { %s parent { %s } } }
}""" % (FIELDS, FIELDS)
QUERIES = {
    relation: ("query CollectionPage($id: ID!, $cursor: String) { node(id: $id) { "
               "... on Issue { id %s(first: 100, after: $cursor) { nodes { %s } "
               "pageInfo { hasNextPage endCursor } } } } }" % (relation, FIELDS))
    for relation in ("subIssues", "blockedBy")
}


class Collection:
    """Collect roots and reachable parent, child and blocker edges within budgets."""

    def __init__(self, api=None, max_requests=500, max_nodes=500, max_pages=100):
        if any(type(n) is not int or n < 1 for n in (max_requests, max_nodes, max_pages)):
            raise ValueError("budgets must be positive integers")
        transport = GitHub() if api is None else api
        if type(transport) is not GitHub:
            raise ValueError("api must be a router.GitHub instance")
        self.api = copy.copy(transport)
        self.api.retries = 0
        self.max_requests, self.max_nodes, self.max_pages = max_requests, max_nodes, max_pages

    def collect(self, roots):
        # Each invocation has independent budgets and state.
        self.requests = 0
        items, repos, edges, unknown = {}, {}, [], []
        queue, queued = deque(), set()

        class Truncated(Exception):
            pass

        class RateLimited(Exception):
            pass

        retained = 0

        def admit(count=1):
            nonlocal retained
            if retained + count > self.max_nodes:
                raise Truncated()
            retained += count

        def fail(resource, reason):
            admit()
            unknown.append({"resource": resource, "reason": reason})

        def call(query, variables, resource):
            if self.requests >= self.max_requests:
                fail(resource, "request_budget")
                return None
            self.requests += 1
            args = ["graphql", "--method", "POST", "-f", f"query={query}"]
            for key, value in variables.items():
                args.extend(["-F" if key == "number" else "-f", f"{key}={value}"])
            try:
                data = self.api._call(args, resource)["data"]
                if not isinstance(data, dict):
                    raise TypeError()
                return data
            except APIError as exc:
                fail(resource, exc.category)
                if exc.category == "rate_limited":
                    raise RateLimited() from None
            except (KeyError, TypeError):
                fail(resource, "invalid_response")
            return None

        def observe(node, source):
            try:
                ident, number, state, url = node["id"], node["number"], node["state"], node["url"]
                repo = node["repository"]
                rid, name = repo["id"], repo["nameWithOwner"]
                raw_title = node.get("title")
                if (not all(isinstance(v, str) and v for v in (ident, state, url, rid, name))
                        or type(number) is not int or number < 1
                        or (raw_title is not None and not isinstance(raw_title, str))):
                    raise ValueError()
            except (KeyError, TypeError, ValueError):
                fail(source, "inaccessible_or_invalid_node")
                return None
            alias = {"repository_id": rid, "repository": name, "number": number, "url": url, "source": source}
            observation = {"state": state, **alias}
            if isinstance(raw_title, str) and raw_title.strip():
                observation["title"] = raw_title
            repo_alias = {"name": name, "source": source}
            item = items.get(ident)
            repository = repos.get(rid)
            new_observation = item is None or observation not in item["observations"]
            new_alias = repository is None or repo_alias not in repository["aliases"]
            admit(int(item is None) + int(new_observation) + int(repository is None) + int(new_alias))
            if item is None:
                item = items[ident] = {"id": ident, "observations": []}
            if new_observation:
                item["observations"].append(observation)
            if repository is None:
                repository = repos[rid] = {"id": rid, "aliases": []}
            if new_alias:
                repository["aliases"].append(repo_alias)
            return ident

        def enqueue(ident):
            if ident not in queued:
                queued.add(ident)
                queue.append(ident)

        try:
            for index, root in enumerate(islice(roots, self.max_nodes + 1)):
                if index >= self.max_nodes:
                    raise Truncated()
                try:
                    if not isinstance(root, dict):
                        raise TypeError()
                    owner, name, number = root["owner"], root["repository"], root["number"]
                    expected = root.get("expected_id")
                    if not all(isinstance(v, str) and v for v in (owner, name)) or type(number) is not int or number < 1:
                        raise ValueError()
                except (KeyError, TypeError, ValueError):
                    raise ValueError("root requires owner, repository and positive number") from None
                if expected is not None and (not isinstance(expected, str) or not expected):
                    raise ValueError("expected_id must be a nonempty string")
                resource = f"root:{index}"
                data = call(LOOKUP, {"owner": owner, "name": name, "number": number}, resource)
                if data is not None:
                    try:
                        node = data["repository"]["issue"]
                    except (KeyError, TypeError):
                        node = None
                    # A lookup at a changed location is not proof of a transfer.
                    try:
                        actual = node["repository"]["nameWithOwner"]
                        node_id = node["id"]
                        node_number = node["number"]
                        if (not isinstance(actual, str) or not actual or
                                not isinstance(node_id, str) or not node_id or
                                type(node_number) is not int or node_number < 1):
                            raise TypeError()
                        same_location = actual.casefold() == f"{owner}/{name}".casefold() and node_number == number
                        equivalent = expected is not None and expected == node_id
                        if expected is not None and not equivalent:
                            fail(resource, "identity_mismatch")
                            continue
                        if not same_location and not equivalent:
                            fail(resource, "unresolved_alias")
                            continue
                    except (AttributeError, KeyError, TypeError):
                        fail(resource, "inaccessible_or_invalid_node")
                        continue
                    ident = observe(node, resource)
                    if ident:
                        alias = {"repository": f"{owner}/{name}", "number": number, "source": resource,
                                 "evidence": "matching_node_id" if equivalent else "same_location"}
                        aliases = items[ident].get("requested_aliases", [])
                        if alias not in aliases:
                            admit()
                            items[ident].setdefault("requested_aliases", []).append(alias)
                        enqueue(ident)

            edge_observations = 0
            while queue:
                ident = queue.popleft()
                resource = f"issue:{ident}"
                data = call(NODE, {"id": ident}, resource)
                if data is None:
                    continue
                try:
                    node = data["node"]
                    if node["id"] != ident:
                        raise ValueError()
                    parent = node["parent"]
                except (KeyError, TypeError, ValueError):
                    fail(resource, "inaccessible_or_invalid_node")
                    continue
                if observe(node, resource) is None:
                    continue
                if parent is not None:
                    pid = observe(parent, resource + ":parent")
                    if pid:
                        admit()
                        edges.append({"from": ident, "to": pid, "type": "parent", "source": resource})
                        enqueue(pid)
                for relation, query in QUERIES.items():
                    cursor, seen, related_ids = None, set(), set()
                    for page in range(1, self.max_pages + 1):
                        page_resource = f"{resource}:{relation}:page:{page}"
                        variables = {"id": ident}
                        if cursor is not None:
                            variables["cursor"] = cursor
                        data = call(query, variables, page_resource)
                        if data is None:
                            break
                        try:
                            node = data["node"]
                            conn = node[relation]
                            nodes, info = conn["nodes"], conn["pageInfo"]
                            more, next_cursor = info["hasNextPage"], info["endCursor"]
                            if node["id"] != ident or not isinstance(nodes, list) or type(more) is not bool:
                                raise ValueError()
                        except (KeyError, TypeError, ValueError):
                            fail(page_resource, "invalid_page")
                            break
                        for related in nodes:
                            edge_observations += 1
                            if edge_observations > self.max_nodes:
                                raise Truncated()
                            target = observe(related, page_resource)
                            if target:
                                if target in related_ids:
                                    fail(page_resource, "duplicate_identity")
                                    continue
                                related_ids.add(target)
                                admit()
                                edges.append({"from": ident, "to": target, "type": relation, "source": page_resource})
                                enqueue(target)
                        if not more:
                            break
                        if not isinstance(next_cursor, str) or not next_cursor or next_cursor in seen:
                            fail(page_resource, "invalid_cursor")
                            break
                        seen.add(next_cursor)
                        cursor = next_cursor
                    else:
                        fail(f"{resource}:{relation}", "page_budget")
        except RateLimited:
            pass
        except Truncated:
            unknown.append({"resource": "collection", "reason": "retention_budget"})
        return {"complete": not unknown, "items": items, "repositories": repos,
                "edges": edges, "unknown": unknown, "requests": self.requests}
