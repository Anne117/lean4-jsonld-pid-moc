#!/usr/bin/env python3
"""Compare two P&ID revisions and produce a management-of-change review.

Outputs a JSON-LD model with change records and review items, plus a markdown
checklist. Every added, removed or kind-changed node gets a review item; nodes
incident to changed connections get one too.

Usage:
  moc_diff.py --old v1.csv --new v2.csv [--hazop hazop.csv] -o diff.jsonld --md review.md
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

KINDS = {"sensor", "controller", "valve", "pump", "pipe", "other"}
ACTION = {
    "added": ("Пересмотреть HAZOP, инструкции и обходы для нового узла",
              "узел добавлен в HAZOP, обходы и схему"),
    "removed": ("Проверить, что узел удалён из HAZOP, обходов и схемы; оценить влияние на контуры",
                "узел исключён из документов, влияние оценено"),
    "kind_changed": ("Пересмотреть HAZOP и обходы: изменился тип оборудования",
                     "строки HAZOP и действия обхода обновлены под новый тип"),
    "connections_changed": ("Пересмотреть HAZOP: изменились связи узла",
                            "влияние на отклонения и защиту оценено"),
}


def norm(v: str) -> str:
    return " ".join((v or "").split())


def read_pid(path: Path) -> tuple[dict[str, str], set[tuple[str, str]]]:
    nodes: dict[str, str] = {}
    edges: set[tuple[str, str]] = set()
    with path.open(newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        need = {"tag", "kind", "src", "dst"}
        missing = need - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"{path.name}: missing columns {', '.join(sorted(missing))}")
        for line, row in enumerate(reader, 2):
            tag, kind = norm(row["tag"]), norm(row["kind"]).lower()
            if tag:
                if kind not in KINDS:
                    raise ValueError(f"{path.name} line {line}: bad kind {kind!r}")
                nodes[tag] = kind
            src, dst = norm(row["src"]), norm(row["dst"])
            if src or dst:
                if not (src and dst):
                    raise ValueError(f"{path.name} line {line}: edge needs src and dst")
                edges.add((src, dst))
    return nodes, edges


def read_hazop(path: Path | None) -> list[dict[str, str]]:
    if not path:
        return []
    with path.open(newline="", encoding="utf-8-sig") as fh:
        return [{k: norm(r.get(k, "")) for k in
                 ("node", "guide_word", "cause", "consequence", "safeguard")}
                for r in csv.DictReader(fh)]


def build(old_nodes, old_edges, new_nodes, new_edges, hazop) -> dict:
    added = sorted(set(new_nodes) - set(old_nodes))
    removed = sorted(set(old_nodes) - set(new_nodes))
    kind_changed = sorted(t for t in set(old_nodes) & set(new_nodes)
                          if old_nodes[t] != new_nodes[t])
    edges_added = sorted(new_edges - old_edges)
    edges_removed = sorted(old_edges - new_edges)

    changed: dict[str, str] = {}
    for t in added:
        changed[t] = "added"
    for t in removed:
        changed[t] = "removed"
    for t in kind_changed:
        changed[t] = "kind_changed"
    touched = {t for e in (edges_added + edges_removed) for t in e}
    for t in sorted(touched):
        if t in new_nodes and t not in changed:
            changed[t] = "connections_changed"

    graph = []
    for t, kind in changed.items():
        graph.append({"@id": f"urn:moc:change:{t}", "@type": "moc:Change",
                      "node": t, "change": kind})
    for t, kind in changed.items():
        action, expected = ACTION[kind]
        graph.append({"@id": f"urn:moc:review:{t}", "@type": "moc:Review",
                      "node": t, "action": action, "expected": expected,
                      "frequency": "при изменении"})

    impacted = [h for h in hazop if h["node"] in changed]
    return {
        "@context": {"@version": 1.1,
                     "moc": "https://example.org/moc#",
                     "action": "moc:action", "expected": "moc:expected",
                     "frequency": "moc:frequency", "node": "moc:node"},
        "@graph": graph,
        "meta": {
            "added": added, "removed": removed, "kind_changed": kind_changed,
            "edges_added": [list(e) for e in edges_added],
            "edges_removed": [list(e) for e in edges_removed],
            "changed_nodes": sorted(changed), "reviews": len(changed),
            "impacted_hazop_rows": len(impacted),
        },
    }


def to_markdown(doc: dict, impacted: list[dict[str, str]]) -> str:
    m = doc["meta"]
    lines = ["# Отчёт об изменении схемы (MOC)", "",
             f"- добавлено узлов: {len(m['added'])}",
             f"- удалено узлов: {len(m['removed'])}",
             f"- изменён тип: {len(m['kind_changed'])}",
             f"- добавлено связей: {len(m['edges_added'])}",
             f"- удалено связей: {len(m['edges_removed'])}", ""]
    if m["added"] or m["removed"] or m["kind_changed"]:
        lines += ["## Изменённые узлы", "", "| Узел | Что изменилось |", "|---|---|"]
        changes = {g["node"]: g["change"] for g in doc["@graph"] if g["@type"] == "moc:Change"}
        for t in m["changed_nodes"]:
            lines.append(f"| {t} | {changes.get(t, '')} |")
        lines.append("")
    lines += ["## Чек-лист пересмотра", "", "| № | Узел | Действие | Ожидаемый результат |",
              "|---|---|---|---|"]
    reviews = [g for g in doc["@graph"] if g["@type"] == "moc:Review"]
    for i, r in enumerate(reviews, 1):
        lines.append(f"| {i} | {r['node']} | {r['action']} | {r['expected']} |")
    lines.append("")
    if impacted:
        lines += ["## Затронутые строки HAZOP", "", "| Узел | Гайдворд | Причина |", "|---|---|---|"]
        for h in impacted:
            lines.append(f"| {h['node']} | {h['guide_word']} | {h['cause']} |")
        lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--old", required=True, type=Path)
    ap.add_argument("--new", required=True, type=Path)
    ap.add_argument("--hazop", type=Path, default=None)
    ap.add_argument("-o", "--output", type=Path, default=Path("diff.jsonld"))
    ap.add_argument("--md", type=Path, default=None)
    ap.add_argument("--pretty", action="store_true")
    args = ap.parse_args(argv)

    try:
        old_nodes, old_edges = read_pid(args.old)
        new_nodes, new_edges = read_pid(args.new)
        hazop = read_hazop(args.hazop)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    doc = build(old_nodes, old_edges, new_nodes, new_edges, hazop)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(doc, ensure_ascii=False, indent=2 if args.pretty else None),
                           encoding="utf-8")
    print(f"wrote {args.output}: {len(doc['meta']['changed_nodes'])} changed nodes, "
          f"{doc['meta']['impacted_hazop_rows']} impacted HAZOP rows")
    if args.md:
        impacted = [h for h in hazop if h["node"] in set(doc["meta"]["changed_nodes"])]
        args.md.write_text(to_markdown(doc, impacted), encoding="utf-8")
        print(f"wrote {args.md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
