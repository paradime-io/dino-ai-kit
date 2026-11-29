#!/usr/bin/env python3
"""Walk the Discovery API `lineage` feed upstream or downstream from one node.

The feed (references/graphql/FullLineage.graphql) lists every node of the dbt
project with the ids of its direct parents. This script turns that flat list
into the answer to "what feeds this" and "what breaks if this changes".

Standard library only. It reads a file and prints text: no network, no credentials.

Usage:
    paradime_api.py graphql --query-file FullLineage.graphql \
        --variables '{"environmentSlug": "production"}' > lineage.json
    lineage_walk.py --file lineage.json --node fct_orders --direction down
    lineage_walk.py --file lineage.json --node model.shop.fct_orders --direction both --depth 2
    lineage_walk.py --file lineage.json --node stg_orders --direction down --format mermaid

Exit codes: 0 ok, 1 the node was not found or the name is ambiguous, 64 bad usage or input.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, deque
from typing import Any, Dict, List, Optional, Set, Tuple

MERMAID_NODE_LIMIT = 30


def load_nodes(text: str) -> Dict[str, Dict[str, Any]]:
    """Accept the script output ({"data": {...}}), the bare `data`, or the list itself."""
    value: Any = json.loads(text)
    for key in ("data", "environment", "applied", "lineage"):
        if isinstance(value, dict) and key in value:
            value = value[key]
    if not isinstance(value, list):
        raise ValueError("No `lineage` list found. Pass the output of the FullLineage query.")
    nodes: Dict[str, Dict[str, Any]] = {}
    for item in value:
        if isinstance(item, dict) and item.get("uniqueId"):
            nodes[item["uniqueId"]] = item
    return nodes


def build_children(nodes: Dict[str, Dict[str, Any]]) -> Dict[str, List[str]]:
    children: Dict[str, List[str]] = {unique_id: [] for unique_id in nodes}
    for unique_id, node in nodes.items():
        for parent in node.get("parentIds") or []:
            children.setdefault(parent, []).append(unique_id)
    for value in children.values():
        value.sort()
    return children


def resolve(nodes: Dict[str, Dict[str, Any]], wanted: str) -> Tuple[Optional[str], List[str]]:
    """Return (unique id, candidates). A name must match exactly one node."""
    if wanted in nodes:
        return wanted, []
    matches = sorted(uid for uid, node in nodes.items() if node.get("name") == wanted)
    if len(matches) == 1:
        return matches[0], []
    if not matches:
        lowered = wanted.lower()
        matches = sorted(uid for uid, node in nodes.items() if lowered in str(node.get("name", "")).lower())[:20]
    return None, matches


def walk(start: str, edges: Dict[str, List[str]], depth: Optional[int]) -> Dict[str, int]:
    """Breadth-first walk. Returns each reached node with its distance from the start."""
    distance: Dict[str, int] = {start: 0}
    queue = deque([start])
    while queue:
        current = queue.popleft()
        if depth is not None and distance[current] >= depth:
            continue
        for neighbour in edges.get(current, []):
            if neighbour not in distance:
                distance[neighbour] = distance[current] + 1
                queue.append(neighbour)
    return distance


def label(nodes: Dict[str, Dict[str, Any]], unique_id: str) -> str:
    node = nodes.get(unique_id)
    if not node:
        # A parent id that is not in the feed, for example a node in another project.
        return f"{unique_id} [not in this feed]"
    return f"{node.get('name') or unique_id} [{node.get('resourceType') or 'unknown'}]"


def render_tree(
    nodes: Dict[str, Dict[str, Any]],
    start: str,
    edges: Dict[str, List[str]],
    depth: Optional[int],
    keep: Optional[Set[str]],
) -> List[str]:
    lines: List[str] = []
    printed: Set[str] = set()

    def visit(unique_id: str, level: int) -> None:
        resource_type = (nodes.get(unique_id) or {}).get("resourceType")
        shown = level == 0 or keep is None or resource_type in keep
        if shown:
            repeat = " (shown above)" if unique_id in printed and level > 0 else ""
            lines.append(f"{'  ' * level}{'- ' if level else ''}{label(nodes, unique_id)}{repeat}")
        if unique_id in printed and level > 0:
            return
        printed.add(unique_id)
        if depth is not None and level >= depth:
            return
        for neighbour in edges.get(unique_id, []):
            visit(neighbour, level + 1 if shown else level)

    visit(start, 0)
    return lines


def mermaid_id(unique_id: str) -> str:
    return "n_" + re.sub(r"[^A-Za-z0-9_]", "_", unique_id)


def render_mermaid(nodes: Dict[str, Dict[str, Any]], reached: Set[str], start: str) -> List[str]:
    lines = ["flowchart LR"]
    for unique_id in sorted(reached):
        name = str((nodes.get(unique_id) or {}).get("name") or unique_id).replace('"', "'")
        kind = (nodes.get(unique_id) or {}).get("resourceType") or "unknown"
        lines.append(f'  {mermaid_id(unique_id)}["{name}<br/>{kind}"]')
    for unique_id in sorted(reached):
        for parent in sorted((nodes.get(unique_id) or {}).get("parentIds") or []):
            if parent in reached:
                lines.append(f"  {mermaid_id(parent)} --> {mermaid_id(unique_id)}")
    lines.append(f"  style {mermaid_id(start)} stroke-width:3px")
    return lines


def summarise(nodes: Dict[str, Dict[str, Any]], distance: Dict[str, int]) -> str:
    counts = Counter((nodes.get(uid) or {}).get("resourceType") or "unknown" for uid, d in distance.items() if d > 0)
    if not counts:
        return "none"
    return ", ".join(f"{count} {kind}" for kind, count in sorted(counts.items()))


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Walk the Discovery API lineage feed from one node.")
    parser.add_argument("--file", required=True, help="JSON output of the FullLineage query, or - for stdin.")
    parser.add_argument("--node", required=True, help="Unique id or exact name of the node to start from.")
    parser.add_argument("--direction", choices=("up", "down", "both"), default="down")
    parser.add_argument("--depth", type=int, help="Generations to walk. Default: all of them.")
    parser.add_argument("--types", help="Comma-separated resource types to show, for example model,exposure.")
    parser.add_argument("--format", choices=("tree", "mermaid", "json"), default="tree")
    args = parser.parse_args(argv)

    try:
        text = sys.stdin.read() if args.file == "-" else open(args.file, encoding="utf-8").read()
        nodes = load_nodes(text)
    except (OSError, ValueError) as error:
        print(f"Cannot read the lineage feed: {error}", file=sys.stderr)
        return 64
    if args.depth is not None and args.depth < 1:
        print("--depth must be 1 or more.", file=sys.stderr)
        return 64

    start, candidates = resolve(nodes, args.node)
    if not start:
        print(f"No single node matches '{args.node}'.", file=sys.stderr)
        for candidate in candidates:
            print(f"  candidate: {candidate}", file=sys.stderr)
        return 1

    keep = {t.strip() for t in args.types.split(",") if t.strip()} if args.types else None
    parents = {uid: sorted(node.get("parentIds") or []) for uid, node in nodes.items()}
    children = build_children(nodes)
    up = walk(start, parents, args.depth) if args.direction in ("up", "both") else {start: 0}
    down = walk(start, children, args.depth) if args.direction in ("down", "both") else {start: 0}

    if args.format == "json":
        def rows(distance: Dict[str, int]) -> List[Dict[str, Any]]:
            return [
                {
                    "uniqueId": uid,
                    "name": (nodes.get(uid) or {}).get("name"),
                    "resourceType": (nodes.get(uid) or {}).get("resourceType"),
                    "distance": d,
                }
                for uid, d in sorted(distance.items(), key=lambda item: (item[1], item[0]))
                if d > 0 and (keep is None or (nodes.get(uid) or {}).get("resourceType") in keep)
            ]

        print(json.dumps({"node": start, "upstream": rows(up), "downstream": rows(down)}, indent=2))
        return 0

    if args.format == "mermaid":
        reached = set(up) | set(down)
        if keep is not None:
            reached = {uid for uid in reached if uid == start or (nodes.get(uid) or {}).get("resourceType") in keep}
        if len(reached) > MERMAID_NODE_LIMIT:
            print(
                f"%% {len(reached)} nodes is too many to read as a diagram. "
                "Lower --depth, pass --types, or use --format tree.",
                file=sys.stderr,
            )
        print("\n".join(render_mermaid(nodes, reached, start)))
        return 0

    if args.direction in ("up", "both"):
        print(f"Upstream of {label(nodes, start)}: {summarise(nodes, up)}")
        print("\n".join(render_tree(nodes, start, parents, args.depth, keep)))
    if args.direction == "both":
        print()
    if args.direction in ("down", "both"):
        print(f"Downstream of {label(nodes, start)}: {summarise(nodes, down)}")
        print("\n".join(render_tree(nodes, start, children, args.depth, keep)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
