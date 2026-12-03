---
name: pid-moc-diff
description: "Diff two P&ID revisions and prove every change was reviewed."
version: 0.1.0
author: Anne (Anne117), Hermes Agent
license: MIT
platforms: [linux, macos]
metadata:
  hermes:
    editorial_name: P&ID MOC Diff
    editorial_description: Compare two P&ID revisions, list impacted HAZOP rows, and certify that every change has a review item in Lean 4.
    tags: [lean4, json-ld, pid, moc, change-management]
    related_skills: [pid-hazop-proof, pid-operator-rounds]
    requires_tools: [terminal, read_file, write_file, patch]
    requires_toolsets: [terminal, files]
---

# P&ID MOC Diff Skill

Compare two revisions of a P&ID, list what changed, show which HAZOP rows are
affected, and prove in Lean 4 that every changed node has a review item.

This is the management-of-change gate: no drawing revision goes into the plant
without a checklist that provably covers every added, removed, retyped or
re-connected node.

## When to Use

- A P&ID revision arrives and the HAZOP/round sheets may be stale.
- MOC procedure requires evidence that every change was reviewed.
- An auditor asks "what exactly changed and where is the review?".
- Don't use for: approving the change, risk ranking, or replacing the MOC committee.

## How to Run

```bash
python3 scripts/moc_diff.py --old examples/plant-a/v1.csv \
  --new examples/plant-a/v2.csv --hazop examples/plant-a/hazop.csv \
  -o out/diff.jsonld --md out/review.md --pretty

python3 scripts/validate_moc.py out/diff.jsonld
python3 scripts/gen_lean.py out/diff.jsonld -o lean/MocData.lean
cd lean && lake build
```

## Procedure

1. **Export both revisions** to `tag,kind,src,dst` CSV. Completion: both parse.
2. **Diff.** `moc_diff.py` reports added/removed nodes, kind changes, added/removed
   connections, and impacted HAZOP rows. Completion: counts match the drawing.
3. **Validate.** `validate_moc.py` checks one complete review item per changed node.
   Completion: exit 0, `covered N/N`.
4. **Prove.** `gen_lean.py` + `lake build`. Completion: `#eval check model` → `true`.
5. **Review.** The MOC committee fills in decisions; re-run steps 3–4 after edits.

## Invariants

| Check | Meaning |
|---|---|
| `covered` | every changed node has a review item |
| `complete` | review item has action and expected result |
| `noExtra` | no review for an unchanged node |
| `noDuplicates` | one review per node |

## Pitfalls

- **Edge-only changes count.** A node whose connections changed gets a review item
  even if its tag and kind are the same — that is where HAZOP assumptions break.
- **Renames look like add+remove.** Renaming a tag produces two changes; review both.
- **HAZOP impact is tag-based.** Rows are matched by node tag, not by semantics.
- **Lean is optional for steps 1–3.** Never claim "proved" without `lake build`.

## Verification

- `validate_moc.py` exits 0 on the example and 1 when a review is removed.
- `lake build` prints `true`; a tampered model fails with `decide proved ... is false`.
- `pytest tests/` passes.
