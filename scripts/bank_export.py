"""Write the question bank as a database-ready package: python scripts/bank_export.py --out bank_export/ (docs/QUESTION_BANK_DATABASE.md)."""
import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from prepzy_check import bank_export  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=ROOT / "bank_export")
    ap.add_argument("--cartridges", type=Path, default=Path(os.environ.get("CARTRIDGES_DIR", ROOT / "cartridges")))
    ap.add_argument("--only", nargs="*", help="cartridge ids to export (default: all)")
    ap.add_argument("--date", help="generated_at for manifest.json (default: today)")
    a = ap.parse_args(argv)
    m = bank_export.export_all(a.cartridges, a.out, generated_at=a.date, only=a.only)
    t = m["totals"]
    print(f"exported {t['items']} items ({t['served']} served, {t['withheld']} withheld) in {t['cartridges']} cartridges, "
          f"{t['decisions']} decisions -> {a.out}  bank_hash={m['bank_hash']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
