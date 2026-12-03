"""Tests for the MOC diff pipeline."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
S = ROOT / "scripts"
EX = ROOT / "examples/plant-a"


def run(script, *args, check=True):
    return subprocess.run([sys.executable, str(S / script), *map(str, args)],
                          capture_output=True, text=True, check=check)


def diff(tmp_path):
    out = tmp_path / "diff.jsonld"
    md = tmp_path / "review.md"
    run("moc_diff.py", "--old", EX / "v1.csv", "--new", EX / "v2.csv",
        "--hazop", EX / "hazop.csv", "-o", out, "--md", md)
    return out, md


def test_detects_added_removed_and_edges(tmp_path):
    out, _ = diff(tmp_path)
    meta = json.loads(out.read_text(encoding="utf-8"))["meta"]
    assert "TT-102" in meta["added"]
    assert "FIC-101" in meta["removed"]
    assert ["P-101", "TT-102"] in meta["edges_added"]
    assert ["FIC-101", "V-101"] in meta["edges_removed"]
    assert meta["impacted_hazop_rows"] == 4


def test_every_change_has_review(tmp_path):
    out, _ = diff(tmp_path)
    res = run("validate_moc.py", out)
    assert "OK" in res.stdout


def test_missing_review_fails(tmp_path):
    out, _ = diff(tmp_path)
    doc = json.loads(out.read_text(encoding="utf-8"))
    doc["@graph"] = [g for g in doc["@graph"]
                     if not (g["@type"] == "moc:Review" and g["node"] == "TT-102")]
    out.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    res = run("validate_moc.py", out, check=False)
    assert res.returncode == 1
    assert "missing review: TT-102" in res.stdout


def test_markdown_lists_changes(tmp_path):
    _, md = diff(tmp_path)
    text = md.read_text(encoding="utf-8")
    assert "TT-102" in text and "FIC-101" in text
    assert "Чек-лист пересмотра" in text


def test_gen_lean_counts(tmp_path):
    out, _ = diff(tmp_path)
    lean = tmp_path / "MocData.lean"
    run("gen_lean.py", out, "-o", lean)
    text = lean.read_text(encoding="utf-8")
    assert "import MocInvariants" in text
    assert "changed: 5, reviews: 5" in text
    assert "example : check model = true := by decide" in text
