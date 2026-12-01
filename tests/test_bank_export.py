"""bank_export: deterministic, complete, honest about what is served (docs/QUESTION_BANK_DATABASE.md)."""
import json
import subprocess
import sys
from pathlib import Path

from bank_fixture import make_bank
from prepzy_check import bank_export
from prepzy_check.cartridge import load_cartridge

ROOT = Path(__file__).resolve().parent.parent


def test_export_is_deterministic(tmp_path):
    make_bank(tmp_path / "src")
    a, b = tmp_path / "a", tmp_path / "b"
    bank_export.export_all(tmp_path / "src", a, generated_at="2026-11-20")
    bank_export.export_all(tmp_path / "src", b, generated_at="2026-11-20")
    names = sorted(str(p.relative_to(a)) for p in a.rglob("*") if p.is_file())
    assert names == sorted(str(p.relative_to(b)) for p in b.rglob("*") if p.is_file())
    for n in names:
        assert (a / n).read_bytes() == (b / n).read_bytes(), n
    # the bank hash does not depend on the date
    m2 = bank_export.export_all(tmp_path / "src", tmp_path / "c", generated_at="2030-01-01")
    assert m2["bank_hash"] == json.loads((a / "manifest.json").read_text())["bank_hash"]


def test_every_item_is_exported_with_status_and_reason(tmp_path):
    root = tmp_path / "src"
    make_bank(root)
    m = bank_export.export_all(root, tmp_path / "out", generated_at="2026-11-20")
    rows = {json.loads(l)["id"]: json.loads(l) for l in (tmp_path / "out/sat_math/items.jsonl").read_text().splitlines()}
    assert m["totals"]["items"] == 29 and len(rows) == 29
    assert rows["s-002"]["serve_status"] == "served" and rows["s-002"]["tier"] == "key_proved"
    assert rows["s-001"]["difficulty"] == "hard" and rows["s-001"]["difficulty_original"] == "easy"   # level relabel
    assert rows["u-1"]["serve_status"] == "served" and rows["u-1"]["tier"] == "approved_on_record"
    assert rows["u-2"]["serve_reason"].startswith("gate: human_review_required")
    assert rows["d-1"]["serve_reason"].startswith("review_status:")
    assert rows["r-1"]["retired"] == 1 and rows["r-1"]["retired_reason"] == "level" and rows["r-1"]["serve_status"] == "withheld"
    assert rows["t-1"]["serve_reason"].startswith("gate:") and "fewer than" in rows["t-1"]["serve_reason"]
    assert rows["s-002"]["item"]["question"] and rows["s-002"]["source"] == "questions.jsonl"
    assert (tmp_path / "out/sat_math/decisions.jsonl").read_text().count("\n") == 1


def test_served_set_equals_what_the_app_loads(tmp_path):
    root = tmp_path / "src"
    folder = make_bank(root)
    bank_export.export_all(root, tmp_path / "out", generated_at="2026-11-20")
    served = {json.loads(l)["id"] for l in (tmp_path / "out/sat_math/items.jsonl").read_text().splitlines()
              if json.loads(l)["serve_status"] == "served"}
    assert served == set(load_cartridge(folder).questions) and len(served) == 23


def test_real_sat_math_served_count_matches_loader(tmp_path):
    m = bank_export.export_all(ROOT / "cartridges", tmp_path / "out", generated_at="2026-11-20", only=["sat_math"])
    c = m["cartridges"]["sat_math"]
    assert c["served"] == len(load_cartridge(ROOT / "cartridges" / "sat_math").questions)
    assert c["items"] > c["served"] > 0 and c["withheld"] == c["items"] - c["served"]


def test_cli_writes_the_package(tmp_path):
    make_bank(tmp_path / "src")
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "bank_export.py"), "--out", str(tmp_path / "o"),
                        "--cartridges", str(tmp_path / "src"), "--date", "2026-11-20"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert (tmp_path / "o" / "manifest.json").exists() and "29 items" in r.stdout
