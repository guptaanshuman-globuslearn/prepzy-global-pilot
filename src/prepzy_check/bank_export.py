"""Export the question bank to a database-ready package (docs/QUESTION_BANK_DATABASE.md).

    python scripts/bank_export.py --out bank_export/

For every cartridge `<out>/<cartridge>/` gets `cartridge.json` (the manifest), `items.jsonl` (EVERY item, served or
not, with its serve status) and `decisions.jsonl` (the review decisions); `<out>/manifest.json` holds counts and
hashes. The output is deterministic: the same files give the same bytes, except `generated_at` in manifest.json.

FILES REMAIN THE SOURCE OF TRUTH. This module only reads them; it never changes a cartridge.

serve_status is `served` or `withheld`; serve_reason is `<kind>: detail` with kind one of
  review_status   the item is not `approved` (draft / reviewed), never loaded
  retired         listed in retired/level.json, quarantine.json or blind_review.json (retired_reason names which)
  invalid         the item does not validate against its cartridge
  gate            the serve gate (serve_gate.py) does not serve it: check_failed / human_review_required / thin skill
"""

from __future__ import annotations

import hashlib
import json
from datetime import date
from pathlib import Path
from typing import Any

from prepzy_check import cartridge as cart_mod
from prepzy_check import serve_gate
from prepzy_check.cartridge import CartridgeError

SCHEMA_VERSION = 1
SERVED, WITHHELD = "served", "withheld"


def canon(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def retirement_lists(folder: Path) -> tuple[dict[str, set[str]], dict[str, str]]:
    """({id: {reasons}}, difficulty relabels) from retired/*.json, the same three files load_cartridge reads."""
    level = _read_json(folder / "retired" / "level.json")
    reasons: dict[str, set[str]] = {}
    for kind, ids in (("level", level.get("retired_ids", ())),
                      ("quarantine", _read_json(folder / "retired" / "quarantine.json").get("quarantined_ids", ())),
                      ("blind_review", _read_json(folder / "retired" / "blind_review.json").get("retired_ids", ()))):
        for i in ids:
            reasons.setdefault(i, set()).add(kind)
    return reasons, dict(level.get("difficulty", {}))


def read_decisions(folder: Path) -> list[dict]:
    path = folder / "review" / "decisions.jsonl"
    out = []
    if path.exists():
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if line.strip():
                d = json.loads(line)
                out.append({"seq": n, "id": d["id"], "decision": d.get("decision"), "reviewer": d.get("reviewer"),
                            "at": d.get("at"), "decision_json": d})
    return out


def export_cartridge(folder: Path) -> tuple[dict, list[dict], list[dict]]:
    """(cartridge record, item records, decision records) for one cartridge folder. Every item, in load order."""
    manifest = json.loads((folder / "cartridge.json").read_text(encoding="utf-8"))
    cid = manifest["id"]
    files = [folder / "questions.jsonl", *sorted((folder / "generated").glob("*.jsonl")),
             *sorted((folder / "imported").glob("*.jsonl"))]
    reasons, relabel = retirement_lists(folder)
    decisions = read_decisions(folder)
    records: list[dict] = []
    counts: dict[str, int] = {}
    for path in files:
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    qid = json.loads(line).get("id")
                    counts[qid] = counts.get(qid, 0) + 1
    for path in files:
        if not path.exists():
            continue
        rel = path.relative_to(folder).as_posix()           # the same on every OS: the db path tests '/' in it
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            item = json.loads(line)
            qid = item.get("id")
            original = item.get("difficulty")
            if qid in relabel:
                item = {**item, "difficulty": relabel[qid]}
            kind, why = None, ""
            if '"review_status"' in line and '"review_status": "approved"' not in line:
                kind, why = "review_status", f"review_status is {item.get('review_status')!r}, only approved items are served"
            elif qid in reasons:
                kind, why = "retired", ",".join(sorted(reasons[qid]))
            question = None
            try:
                question = cart_mod._question(item, manifest, f"{rel}:{n}")
            except CartridgeError as exc:
                if kind is None:
                    kind, why = "invalid", str(exc)
            # an id repeated among withheld lines (the loader skips those) gets a unique row key; a repeated LIVE id fails below
            records.append({"uid": qid if counts[qid] == 1 else f"{qid}#{rel}:{n}", "id": qid, "cartridge": cid, "skill": item.get("skill"), "content_area": item.get("content_area"),
                            "difficulty": item.get("difficulty"),
                            "difficulty_original": original if qid in relabel and original != item.get("difficulty") else None,
                            "version": manifest["version"], "source": rel, "line": n,
                            "retired": 1 if qid in reasons else 0,
                            "retired_reason": ",".join(sorted(reasons[qid])) if qid in reasons else None,
                            "_kind": kind, "_why": why, "_q": question, "item": item})
    # the gate sees exactly what load_cartridge would hand it: items that are neither retired nor unapproved nor invalid
    live: dict = {}
    for r in records:
        if r["_kind"] is None and r["_q"] is not None:
            if r["id"] in live:
                raise CartridgeError(f"{r['source']}:{r['line']}: duplicate id {r['id']}")
            live[r["id"]] = r["_q"]
    tiers: dict[str, dict] = {}
    servable: frozenset = frozenset(live)
    if cid in cart_mod._GATED:
        servable, tiers = serve_gate.decide_with(serve_gate.approvals_from_decisions([d["decision_json"] for d in decisions]), live)
    out_items = []
    for r in records:
        kind, why = r["_kind"], r["_why"]
        if kind is None and r["id"] not in servable:
            t = tiers.get(r["id"], {})
            kind, why = "gate", f"{t.get('tier', 'not_served')}: {t.get('reason', '')}"
        status = SERVED if kind is None else WITHHELD
        rec = {k: v for k, v in r.items() if not k.startswith("_")}
        rec["serve_status"] = status
        rec["serve_reason"] = None if kind is None else f"{kind}: {why}"
        rec["tier"] = tiers.get(r["id"], {}).get("tier")
        rec["content_hash"] = sha(canon({"item": rec["item"], "serve_status": status, "serve_reason": rec["serve_reason"],
                                         "retired": rec["retired"], "retired_reason": rec["retired_reason"],
                                         "difficulty_original": rec["difficulty_original"]}))
        out_items.append(rec)
    for d in decisions:
        d["cartridge"] = cid
        d["content_hash"] = sha(canon(d["decision_json"]))
    cart = {"id": cid, "name": manifest["name"], "exam": manifest["exam"], "version": manifest["version"],
            "source_note": manifest.get("source_note", ""), "skills": manifest["skills"], "manifest": manifest,
            "content_hash": sha(canon(manifest))}
    return cart, out_items, decisions


def bank_hash(cartridges: list[dict], items: list[dict], decisions: list[dict]) -> str:
    """One hash over everything a database must hold. Date-independent; the start-up check compares it."""
    parts = [canon(["c", c["id"], c["content_hash"]]) for c in cartridges]
    parts += [canon(["i", i["cartridge"], i["uid"], i["content_hash"]]) for i in items]
    parts += [canon(["d", d["cartridge"], d["seq"], d["content_hash"]]) for d in decisions]
    return sha("\n".join(sorted(parts)))


def _dump(path: Path, rows: list[dict]) -> str:
    text = "".join(canon(r) + "\n" for r in rows)
    path.write_text(text, encoding="utf-8")
    return sha(text)


def export_all(root: Path, out: Path, *, generated_at: str | None = None, only: list[str] | None = None) -> dict:
    """Write the package for every cartridge under `root` into `out`; returns manifest.json's content."""
    out.mkdir(parents=True, exist_ok=True)
    carts, all_items, all_decisions, per = [], [], [], {}
    for mf in sorted(Path(root).glob("*/cartridge.json")):
        if only and mf.parent.name not in only:
            continue
        cart, items, decisions = export_cartridge(mf.parent)
        d = out / cart["id"]
        d.mkdir(exist_ok=True)
        (d / "cartridge.json").write_text(canon(cart) + "\n", encoding="utf-8")
        ih, dh = _dump(d / "items.jsonl", items), _dump(d / "decisions.jsonl", decisions)
        served = sum(1 for i in items if i["serve_status"] == SERVED)
        per[cart["id"]] = {"version": cart["version"], "items": len(items), "served": served, "withheld": len(items) - served,
                           "retired": sum(i["retired"] for i in items), "decisions": len(decisions),
                           "items_sha256": ih, "decisions_sha256": dh, "cartridge_sha256": cart["content_hash"]}
        carts.append(cart); all_items += items; all_decisions += decisions
    manifest = {"schema_version": SCHEMA_VERSION, "generated_at": generated_at or date.today().isoformat(),
                "bank_hash": bank_hash(carts, all_items, all_decisions),
                "totals": {"cartridges": len(carts), "items": len(all_items),
                           "served": sum(v["served"] for v in per.values()),
                           "withheld": sum(v["withheld"] for v in per.values()),
                           "decisions": len(all_decisions)},
                "cartridges": per}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return manifest


def read_package(pkg: Path) -> tuple[dict, list[dict], list[dict], list[dict]]:
    """(manifest, cartridge records, item records, decision records) read back from an export folder."""
    manifest = json.loads((pkg / "manifest.json").read_text(encoding="utf-8"))
    carts, items, decisions = [], [], []
    for cid in sorted(manifest["cartridges"]):
        carts.append(json.loads((pkg / cid / "cartridge.json").read_text(encoding="utf-8")))
        for name, dest in (("items.jsonl", items), ("decisions.jsonl", decisions)):
            for line in (pkg / cid / name).read_text(encoding="utf-8").splitlines():
                if line.strip():
                    dest.append(json.loads(line))
    return manifest, carts, items, decisions
