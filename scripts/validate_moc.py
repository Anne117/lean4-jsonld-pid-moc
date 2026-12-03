#!/usr/bin/env python3
"""Validate a MOC review model: every changed node has a complete review item.

Exit: 0 ok, 1 violations, 2 unreadable input.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("diff", type=Path)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    try:
        doc = json.loads(args.diff.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    graph = doc.get("@graph", [])
    changed = set(doc.get("meta", {}).get("changed_nodes", []))
    reviews = [g for g in graph if g.get("@type") == "moc:Review"]

    problems: list[str] = []
    seen: set[str] = set()
    for r in reviews:
        node, action, expected = r.get("node", ""), r.get("action", ""), r.get("expected", "")
        if node not in changed:
            problems.append(f"review for unchanged node: {node}")
        if node in seen:
            problems.append(f"duplicate review: {node}")
        seen.add(node)
        if not action.strip():
            problems.append(f"empty action: {node}")
        if not expected.strip():
            problems.append(f"empty expected: {node}")
    for node in sorted(changed - seen):
        problems.append(f"missing review: {node}")

    report = {"changed": len(changed), "reviews": len(reviews),
              "covered": len(seen.intersection(changed)), "violations": problems,
              "ok": not problems}
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"changed: {report['changed']}  reviews: {report['reviews']}  "
              f"covered: {report['covered']}/{report['changed']}")
        for p in problems:
            print(f"  FAIL {p}")
        if not problems:
            print("  OK every change has a complete review item")
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
