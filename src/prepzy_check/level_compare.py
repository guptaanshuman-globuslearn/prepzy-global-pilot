"""Independent level audit, step 2: compare reviewer results with the key and with each other, from code only.

Review file schema. `reviews/<reviewer>/batch_NN.json` (one per blind batch) is a JSON list with one record per item:

    {"id": "Q-1a2b3c4d",          blind id from blind/batch_NN.json (not the bank id)
     "my_answer": "B",            the reviewer's own answer, solved cold: letters ("A, C") or a number ("3/4")
     "key_right": true,           filled by CODE (`level-compare --fill`); the reviewer leaves null. Compare recomputes it
     "level": "at",               "below" | "at" | "above": the item's level against the real exam it is served for
     "ambiguity": false,          true when the stem allows more than one defensible answer or reading
     "grammar_ok": true,          false for a stem, option or wording error
     "note": ""}                  free text

A second judge (a dated model, same schema) sits in another reviewer folder or in one JSON file.
Numbers in the report come from this module; nothing is typed by hand.
"""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from prepzy_check.level_sample import BANKS

LEVELS = ("below", "at", "above")
CONFIDENCE = 0.95
HARD_MIN, EASY_MAX = 0.30, 0.25          # D14: hard at least 30%, easy at most 25% per skill
START, END = "<!-- independent-audit:start -->", "<!-- independent-audit:end -->"
FAMILY_FLAG_SHARE, FAMILY_MIN = 0.5, 2


# ------------------------------------------------------------------ statistics
def clopper_pearson_upper(k: int, n: int, confidence: float = CONFIDENCE) -> float | None:
    """One-sided upper confidence bound for a proportion (exact binomial)."""
    if n <= 0:
        return None
    if k >= n:
        return 1.0
    from scipy.stats import beta
    return float(beta.ppf(confidence, k + 1, n - k))


def cohen_kappa(a: list, b: list) -> float | None:
    n = len(a)
    if n == 0 or n != len(b):
        return None
    cats = sorted(set(a) | set(b), key=str)
    po = sum(x == y for x, y in zip(a, b)) / n
    pe = sum((a.count(c) / n) * (b.count(c) / n) for c in cats)
    return None if pe >= 1 else round((po - pe) / (1 - pe), 4)


def _share(k: int, n: int) -> dict[str, Any]:
    ub = clopper_pearson_upper(k, n)
    return {"k": k, "n": n, "share": round(k / n, 4) if n else None, "upper95": round(ub, 4) if ub is not None else None}


# ------------------------------------------------------------------ grading against the key
_LETTERS = re.compile(r"\b[A-Ha-h]\b")


def grade(entry: dict, my_answer: Any) -> bool:
    """Is the reviewer's answer the key? Decided by code. A value given for a choice item counts as the choice with
    that value (the student may type 3/4 instead of the letter)."""
    text = "" if my_answer is None else str(my_answer).strip()
    key = entry["key"]
    if not text:
        return False
    from prepzy_check.answers import same_value, to_value
    if key["kind"] == "choice":
        letters = {m.upper() for m in _LETTERS.findall(text)}
        return bool(letters) and letters == set(key["letters"])
    want = to_value(key["value"] or "")
    got = to_value(text)
    if want is not None and got is not None:
        return any(same_value(got, k, key.get("tolerance") or 0.0)
                   for k in [want, *(v for v in (to_value(a) for a in key.get("accept", [])) if v is not None)])
    return text.lower() == str(key["value"]).strip().lower()


# ------------------------------------------------------------------ loading
def load_key(path: str | Path) -> dict[str, dict]:
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    return {r["blind_id"]: r for r in doc["items"]}


def load_reviews(where: str | Path) -> list[dict]:
    p = Path(where)
    files = sorted(p.glob("batch_*.json")) if p.is_dir() else [p]
    out: list[dict] = []
    for f in files:
        data = json.loads(f.read_text(encoding="utf-8"))
        out += data["items"] if isinstance(data, dict) else data
    return out


def validate(reviews: list[dict], key: dict[str, dict]) -> dict[str, Any]:
    seen = Counter(r.get("id") for r in reviews)
    bad = [r.get("id") for r in reviews if r.get("level") not in LEVELS or not isinstance(r.get("ambiguity"), bool)
           or not isinstance(r.get("grammar_ok"), bool)]
    return {"records": len(reviews), "duplicates": sorted(i for i, c in seen.items() if c > 1),
            "unknown_ids": sorted(i for i in seen if i not in key), "malformed": sorted(map(str, bad)),
            "missing": sorted(set(key) - set(seen))}


def fill_key_right(review_dir: str | Path, key: dict[str, dict]) -> int:
    """Write key_right (by code) into every record of a reviewer's batch files. Returns records filled."""
    n = 0
    for f in sorted(Path(review_dir).glob("batch_*.json")):
        recs = json.loads(f.read_text(encoding="utf-8"))
        for r in recs:
            if r.get("id") in key:
                r["key_right"] = grade(key[r["id"]], r.get("my_answer"))
                n += 1
        f.write_text(json.dumps(recs, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return n


def _by_id(reviews: list[dict], key: dict[str, dict]) -> dict[str, dict]:
    out = {}
    for r in reviews:
        e = key.get(r.get("id"))
        if e is None or r.get("level") not in LEVELS:
            continue
        out[r["id"]] = {**r, "key_right_code": grade(e, r.get("my_answer"))}
    return out


# ------------------------------------------------------------------ metrics
def _rates(recs: list[dict], weights: dict[str, float] | None = None) -> dict[str, Any]:
    n = len(recs)
    below = sum(r["level"] == "below" for r in recs)
    wrong = sum(not r["key_right_code"] for r in recs)
    out = {"n": n, "below": _share(below, n), "above": round(sum(r["level"] == "above" for r in recs) / n, 4) if n else None,
           "key_wrong": _share(wrong, n), "ambiguity": _share(sum(r["ambiguity"] for r in recs), n),
           "grammar_not_ok": _share(sum(not r["grammar_ok"] for r in recs), n)}
    if weights and n:
        w = sum(weights[r["id"]] for r in recs)
        out["weighted_below_share"] = round(sum(weights[r["id"]] for r in recs if r["level"] == "below") / w, 4)
        out["weighted_key_wrong_share"] = round(sum(weights[r["id"]] for r in recs if not r["key_right_code"]) / w, 4)
    return out


def _flags(r: dict, other: dict | None) -> list[str]:
    f = []
    if r["level"] == "below" and (other is None or other["level"] == "below"):
        f.append("below")
    if not r["key_right_code"] and (other is None or not other["key_right_code"]):
        f.append("key_wrong")
    if r["ambiguity"] and (other is None or other["ambiguity"]):
        f.append("ambiguous")
    if not r["grammar_ok"] and (other is None or not other["grammar_ok"]):
        f.append("grammar")
    return f


def difficulty_mix(carts: dict) -> dict[str, Any]:
    """D14 over the whole SERVED bank (not the sample): per skill, hard >= 30% and easy <= 25%."""
    out: dict[str, Any] = {}
    for cid in BANKS:
        by: dict[str, Counter] = defaultdict(Counter)
        for q in carts[cid].questions.values():
            by[q.skill][q.difficulty or "unlabelled"] += 1
        skills = {}
        for s, c in sorted(by.items()):
            n = sum(c.values())
            hard, easy = c["hard"] / n, c["easy"] / n
            skills[s] = {"items": n, "easy": c["easy"], "medium": c["medium"], "hard": c["hard"],
                         "hard_share": round(hard, 4), "easy_share": round(easy, 4),
                         "passes": hard >= HARD_MIN and easy <= EASY_MAX}
        tot = Counter(d for c in by.values() for d in c.elements())
        n = sum(tot.values())
        out[cid] = {"items": n, "hard_share": round(tot["hard"] / n, 4), "easy_share": round(tot["easy"] / n, 4),
                    "skills_passing": sum(v["passes"] for v in skills.values()), "skills": skills,
                    "passes": all(v["passes"] for v in skills.values())}
    return out


def compare(key: dict[str, dict], primary: list[dict], second: list[dict] | None = None) -> dict[str, Any]:
    a = _by_id(primary, key)
    b = _by_id(second, key) if second is not None else None
    weights = {k: float(e.get("weight") or 1.0) for k, e in key.items()}
    res: dict[str, Any] = {"validation": {"primary": validate(primary, key)}, "banks": {}, "judges": 2 if b is not None else 1}
    if b is not None:
        res["validation"]["second"] = validate(second, key)
    common = sorted(set(a) & set(b)) if b is not None else sorted(a)
    if b is not None:
        la_, lb = [a[i]["level"] for i in common], [b[i]["level"] for i in common]
        ka, kb = [a[i]["key_right_code"] for i in common], [b[i]["key_right_code"] for i in common]
        aa, ab = [a[i]["ambiguity"] for i in common], [b[i]["ambiguity"] for i in common]
        res["agreement"] = {"n": len(common), "level_agree": round(sum(x == y for x, y in zip(la_, lb)) / len(common), 4)
                            if common else None, "level_kappa": cohen_kappa(la_, lb),
                            "key_right_agree": round(sum(x == y for x, y in zip(ka, kb)) / len(common), 4) if common else None,
                            "key_right_kappa": cohen_kappa(ka, kb), "ambiguity_kappa": cohen_kappa(aa, ab),
                            "same_answer_when_both_disagree_with_key": sum(
                                1 for i in common if not a[i]["key_right_code"] and not b[i]["key_right_code"]
                                and _norm(a[i].get("my_answer")) == _norm(b[i].get("my_answer")))}
    flagged: dict[str, list[dict]] = defaultdict(list)
    for cid, exam in BANKS.items():
        ids = [i for i in common if key[i]["bank"] == cid]
        info: dict[str, Any] = {"exam": exam, "sampled": len([i for i in key if key[i]["bank"] == cid]),
                                "reviewed": len(ids), "primary": _rates([a[i] for i in ids], weights)}
        if b is not None:
            info["second"] = _rates([b[i] for i in ids], weights)
            info["both_below"] = _share(sum(a[i]["level"] == "below" and b[i]["level"] == "below" for i in ids), len(ids))
            info["either_below"] = _share(sum(a[i]["level"] == "below" or b[i]["level"] == "below" for i in ids), len(ids))
            info["key_wrong_confirmed_by_both"] = _share(
                sum(not a[i]["key_right_code"] and not b[i]["key_right_code"] for i in ids), len(ids))
        for dim in ("origin", "family", "skill", "difficulty"):
            groups: dict[str, list[str]] = defaultdict(list)
            for i in ids:
                groups[str(key[i][dim])].append(i)
            info[f"by_{dim}"] = {g: {"n": len(v), "below": sum(a[i]["level"] == "below" for i in v),
                                     "key_wrong": sum(not a[i]["key_right_code"] for i in v),
                                     "ambiguous": sum(a[i]["ambiguity"] for i in v),
                                     "grammar_not_ok": sum(not a[i]["grammar_ok"] for i in v)}
                                 for g, v in sorted(groups.items())}
        qc_ids = [i for i in ids if key[i].get("qc")]
        if qc_ids:
            info["quantitative_comparison"] = _rates([a[i] for i in qc_ids], weights)
        res["banks"][cid] = info
        for i in ids:
            fl = _flags(a[i], b[i] if b is not None else None)
            if fl:
                flagged[f"{cid}|{key[i]['family']}"].append({"id": i, "item": key[i]["id"], "flags": fl})
    res["failing_families"] = _failing(key, common, flagged)
    return res


def _norm(x: Any) -> str:
    return re.sub(r"\s+", "", str(x or "")).lower()


def _failing(key: dict[str, dict], common: list[str], flagged: dict[str, list[dict]]) -> list[dict]:
    n_by = Counter(f"{key[i]['bank']}|{key[i]['family']}" for i in common)
    out = []
    for fam, rows in sorted(flagged.items()):
        n = n_by[fam]
        kinds = Counter(f for r in rows for f in r["flags"])
        share = len(rows) / n
        if kinds["key_wrong"] or (n >= FAMILY_MIN and len(rows) >= FAMILY_MIN and share >= FAMILY_FLAG_SHARE):
            bank, family = fam.split("|", 1)
            action = ("retire and regenerate" if kinds["key_wrong"] else
                      "retire or regenerate at exam level" if kinds["below"] >= max(kinds["ambiguous"], kinds["grammar"])
                      else "rewrite stems")
            out.append({"bank": bank, "family": family, "sampled": n, "flagged": len(rows), "flags": dict(kinds),
                        "items": [r["item"] for r in rows], "action": action})
    return out


# ------------------------------------------------------------------ report
def _pct(x) -> str:
    return "n/a" if x is None else f"{x:.1%}"


def render_section(key_doc: dict[str, Any], mix: dict[str, Any], result: dict[str, Any] | None,
                   primary: str = "", second: str = "") -> str:
    comp = key_doc["composition"]
    L = ["## Independent audit", "", START, "",
         f"Generated by `python -m prepzy_check.tools level-compare` (sample `{key_doc['version']}`, seed "
         f"{key_doc['seed']}). Every number is computed by code from `reports/level_audit/independent/`. No human "
         "subject-expert review has taken place; reviewers are models and are named below.", "",
         "### Sample composition (served items)", "",
         "| Bank | Items | Skills drawn / served | Easy / medium / hard | Spec family / template / imported / hand | "
         "Quantitative comparison |", "|---|---|---|---|---|---|"]
    for cid, c in comp.items():
        d, o, m = c["by_difficulty"], c["by_origin"], key_doc["meta"][cid]
        L.append(f"| {BANKS[cid]} | {c['items']} | {m['skills_drawn']} / {m['skills_served']} | "
                 f"{d.get('easy', 0)} / {d.get('medium', 0)} / {d.get('hard', 0)} | "
                 f"{o.get('spec_family', 0)} / {o.get('template', 0)} / {o.get('imported', 0)} / {o.get('hand', 0)} | "
                 f"{c['qc']} |")
    L += ["", "GRE quantitative comparison is oversampled on purpose (at least 15 items, about 2.5% of the served bank) "
          "so it can be judged on its own; weighted shares below undo that.", "",
          "### D14 difficulty mix over the whole served bank (hard at least 30%, easy at most 25%, per skill)", "",
          "| Bank | Items | Hard | Easy | Skills passing | Skills failing |", "|---|---|---|---|---|---|"]
    for cid, m in mix.items():
        bad = [s for s, v in m["skills"].items() if not v["passes"]]
        L.append(f"| {BANKS[cid]} | {m['items']} | {_pct(m['hard_share'])} | {_pct(m['easy_share'])} | "
                 f"{m['skills_passing']} / {len(m['skills'])} | {', '.join(f'`{s}`' for s in bad) or 'none'} |")
    L.append("")
    if result is None:
        L += ["### Review results", "", "Not yet run: no reviewer files were found in "
              "`reports/level_audit/independent/reviews/`. Re-run `level-compare` once reviewers have returned "
              "their batches; this section is then filled in.", ""]
    else:
        L += _results_md(result, primary, second)
    L += [END, ""]
    return "\n".join(L)


def _results_md(r: dict[str, Any], primary: str, second: str) -> list[str]:
    L = ["### Review results", "", f"Reviewer: `{primary}`" + (f"; second judge: `{second}`" if second else "") +
         ". Upper bounds are one-sided 95% Clopper-Pearson on the unweighted sample. 'Key wrong' means the reviewer's "
         "independent answer did not match the key (graded by code); it is a disagreement to adjudicate, not yet a "
         "proven wrong key unless both judges agree.", "",
         "| Bank | Reviewed | Below level (upper 95%) | Key wrong (upper 95%) | Ambiguous | Grammar not OK |",
         "|---|---|---|---|---|---|"]
    for _cid, b in r["banks"].items():
        p = b["primary"]
        f = lambda s: f"{s['k']}/{s['n']} = {_pct(s['share'])} (<= {_pct(s['upper95'])})"
        L.append(f"| {b['exam']} | {b['reviewed']} | {f(p['below'])} | {f(p['key_wrong'])} | "
                 f"{f(p['ambiguity'])} | {_pct(p['grammar_not_ok']['share'])} |")
    if r["judges"] == 2:
        ag = r["agreement"]
        L += ["", f"Second judge agreement on {ag['n']} items: level agreement {_pct(ag['level_agree'])}, Cohen's kappa "
              f"{ag['level_kappa']}; key-right kappa {ag['key_right_kappa']}; ambiguity kappa {ag['ambiguity_kappa']}.", "",
              "| Bank | Below, both judges | Below, either judge (upper 95%) | Key wrong, both judges (upper 95%) |",
              "|---|---|---|---|"]
        for _cid, b in r["banks"].items():
            s = lambda x: f"{x['k']}/{x['n']} (<= {_pct(x['upper95'])})"
            L.append(f"| {b['exam']} | {s(b['both_below'])} | {s(b['either_below'])} | {s(b['key_wrong_confirmed_by_both'])} |")
    qc = r["banks"].get("gre_quant", {}).get("quantitative_comparison")
    if qc:
        L += ["", f"GRE quantitative comparison alone: {qc['n']} items, below level {qc['below']['k']} "
              f"(<= {_pct(qc['below']['upper95'])}), key disagreements {qc['key_wrong']['k']}, "
              f"ambiguous {qc['ambiguity']['k']}."]
    for dim, title in (("origin", "origin"), ("family", "family")):
        L += ["", f"Flagged by {title} (primary reviewer; below / key wrong / ambiguous / grammar, of items sampled):", ""]
        for _cid, b in r["banks"].items():
            rows = {g: v for g, v in b[f"by_{dim}"].items() if v["below"] or v["key_wrong"] or v["ambiguous"] or v["grammar_not_ok"]}
            if dim == "origin":
                rows = b["by_origin"]
            L += [f"- {b['exam']}: " + ("; ".join(f"`{g}` {v['below']}/{v['key_wrong']}/{v['ambiguous']}/{v['grammar_not_ok']} of {v['n']}"
                                                   for g, v in rows.items()) or "none")]
    L += ["", "### Families to retire or regenerate", ""]
    if r["failing_families"]:
        L += ["| Bank | Family | Sampled | Flagged | Flags | Action |", "|---|---|---|---|---|---|"]
        L += [f"| {BANKS[x['bank']]} | `{x['family']}` | {x['sampled']} | {x['flagged']} | "
              f"{', '.join(f'{k} {v}' for k, v in x['flags'].items())} | {x['action']} |" for x in r["failing_families"]]
    else:
        L.append("None met the rule (a key-wrong item, or at least 2 flagged items and at least half of the family's sample).")
    return L + [""]


def write_section(doc_path: str | Path, section: str) -> None:
    """Append the section to the doc, or replace our own previous one; everything else is left as it is."""
    p = Path(doc_path)
    text = p.read_text(encoding="utf-8")
    pat = re.compile(r"\n*## Independent audit\n+" + re.escape(START) + r".*?" + re.escape(END) + r"\n?", re.S)
    if pat.search(text):
        text = pat.sub("\n\n" + section.rstrip("\n") + "\n", text)
    else:
        text = text.rstrip("\n") + "\n\n" + section
    p.write_text(text, encoding="utf-8")
