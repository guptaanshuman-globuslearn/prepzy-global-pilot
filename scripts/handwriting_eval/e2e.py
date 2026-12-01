import json; import sys; import warnings; warnings.filterwarnings("ignore")
CORP = sys.argv[1]
sys.argv = [sys.argv[0], CORP]
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent)); from score import CACHE, CORPUS, REPO, align, key, latex_to_checkable, luna_first, luna_lines  # noqa: E402
from prepzy_check.cartridge import load_all
from prepzy_check.checker import Checker, CheckRequest
import logging; logging.disable(logging.CRITICAL)
ch = Checker(load_all(REPO / "cartridges"))
manifest = json.loads((CORPUS / "manifest.json").read_text())

def handoff(lines):
    return "\n".join((latex_to_checkable(t) or t) for t in lines)

def judge(e, text):
    r = ch.check(CheckRequest(cartridge="sat_math", question_id=e["question_id"], working_text=text))
    fw = r.first_wrong_step; exp = e["expected"]
    if exp == "correct":
        ok = r.verdict == "correct" and not fw; false_proof = bool(fw and fw.basis == "proof")
        return ok, false_proof, r.verdict, None
    ok = r.verdict == "incorrect" and fw is not None and fw.line_number == exp["first_wrong_line"]
    return ok, False, r.verdict, (fw.line_number, fw.basis) if fw else None

rows = {"truth (perfect reading)": [], "E + student confirms flagged lines": [], "C luna alone, no review": []}
for e in manifest:
    cache = {r: json.loads((CACHE / f"{e['image']}.{r}.json").read_text()) for r in ("mathpix_line","mathpix_word","luna_low")}
    rows["truth (perfect reading)"].append(judge(e, "\n".join(e["truth"])))
    # E: accepted lines as read; flagged lines -> the student types/chooses what they wrote (= truth line)
    lines = luna_first(cache); tk=[key(t) for t in e["truth"]]; rk=[key(t) for t,_ in lines]; pairs=align(tk,rk)
    fixed = [t if acc else (e["truth"][pairs[j]] if pairs.get(j) is not None else None) for j,(t,acc) in enumerate(lines)]
    rows["E + student confirms flagged lines"].append(judge(e, handoff([f for f in fixed if f])))
    rows["C luna alone, no review"].append(judge(e, handoff([t for t,_,_ in luna_lines(cache["luna_low"])])))
for k, v in rows.items():
    n=len(v); ok=sum(x[0] for x in v); fp=sum(x[1] for x in v)
    print(f"{k:40} verdict+line right {ok}/{n} = {100*ok/n:.1f}%   false proofs on correct work: {fp}")
bad=[(e["image"],e["question_id"],e["truth"],e["expected"],v[2],v[3]) for e,v in zip(manifest,rows["truth (perfect reading)"]) if not v[0]]
seen=set()
for b in bad:
    if str(b[2]) in seen: continue
    seen.add(str(b[2])); print("  checker miss:", b)
