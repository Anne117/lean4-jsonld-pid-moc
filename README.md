# P&ID MOC Diff

Compare two P&ID revisions, list impacted HAZOP rows, and prove that every change has a review item.

```
old P&ID + new P&ID  →  change graph (JSON-LD) + review checklist  →  Lean 4 proof
```

## Why

Every drawing revision quietly invalidates part of the HAZOP and the round sheets.
The question MOC committees must answer is simple: *did we review every change?*
This tool derives the change set from the two drawings and certifies, in Lean 4, that
each added, removed, retyped or re-connected node has a complete review item.

## Quickstart

```bash
git clone https://github.com/Anne117/lean4-jsonld-pid-moc
cd lean4-jsonld-pid-moc

python3 scripts/moc_diff.py --old examples/plant-a/v1.csv \
  --new examples/plant-a/v2.csv --hazop examples/plant-a/hazop.csv \
  -o out/diff.jsonld --md out/review.md --pretty

python3 scripts/validate_moc.py out/diff.jsonld
python3 scripts/gen_lean.py out/diff.jsonld -o lean/MocData.lean

export PATH="$HOME/.elan/bin:$PATH"
cd lean && lake build
```

## Output

`review.md` lists changed nodes, a review checklist and impacted HAZOP rows.

Detected change classes:

| Class | Example |
|---|---|
| added node | new sensor `TT-102` |
| removed node | controller `FIC-101` deleted |
| kind changed | valve retyped as controller |
| connections changed | node kept, edges rewired |

Edge-only changes matter: a node whose connections changed gets its own review item,
because that is where HAZOP assumptions break.

## Invariants

| Check | Python | Lean |
|---|---|---|
| every changed node has a review | ✓ | ✓ |
| review action and expected non-empty | ✓ | ✓ |
| no review for unchanged node | ✓ | — |
| one review per node | ✓ | — |

## Tests

```bash
python3 -m pytest tests -q
```

Covers detection of added/removed nodes and edges, impacted HAZOP rows, markdown
output, missing-review detection, and Lean code generation.

## Limitations

- Tag-based matching: a rename shows up as add + remove.
- No semantic diff of process intent; the committee decides impact.
- Structural certificate only, no risk ranking.
- `decide` needs `set_option maxRecDepth` on larger plants (emitted by the generator).

## Кратко по-русски

Сравнивает две версии схемы, показывает добавленные, удалённые и изменённые узлы с затронутыми строками HAZOP и требует пункт пересмотра на каждое изменение.

## License

MIT © 2026 Anne (Anne117)
