"""Independent hand-written probe of the checker (docs/55). Run: python scripts/probe_checker.py
Hand-written cases, independent of the synthetic templates.
expect: 'correct' | ('incorrect', first_wrong_line_1based or None)"""
import sys
import json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from prepzy_check.cartridge import load_all
from prepzy_check.checker import Checker, CheckRequest
ch = Checker(load_all(Path(__file__).resolve().parents[1] / "cartridges"))
C = "correct"
def I(line=None): return ("incorrect", line)
cases = [
 # ---------- correct work written in many real styles (false-alarm probes)
 ("sat-alg-001", "3x + 5 = 20\n3x = 15\nx = 5", C),
 ("sat-alg-001", "3x+5=20\n=> 3x = 20-5\n=> 3x = 15\n=> x = 15/3\n=> x = 5\nAnswer: B", C),
 ("sat-alg-001", "3x + 5 = 20\nsubtract 5 from both sides\n3x = 15\ndivide by 3\nx = 5", C),
 ("sat-alg-001", "3x + 5 = 20\nx = (20 - 5)/3\nx = 5", C),
 ("sat-alg-001", "3*5 + 5 = 20 ✓\nso x = 5", C),
 ("sat-alg-001", "3x + 5 - 5 = 20 - 5\n3x/3 = 15/3\nx = 5", C),
 ("sat-alg-001", "3x + 5 = 20\n3x = 15\n∴ x = 5", C),
 ("sat-alg-001", "3x + 5 = 20\n3x = 15\nx = 5.0", C),
 ("sat-alg-002", "x + y = 10\nx - y = 4\nadd: 2x = 14\nx = 7", C),
 ("sat-alg-002", "x + y = 10\nx - y = 4\ny = 10 - x\nx - (10 - x) = 4\n2x - 10 = 4\n2x = 14\nx = 7", C),
 ("sat-alg-004", "2x - 3 < 11\n2x < 14\nx < 7\ngreatest integer is 6", C),
 ("sat-adv-001", "x^2 - 5x - 14 = 0\n(x - 7)(x + 2) = 0\nx = 7 or x = -2\npositive: x = 7", C),
 ("sat-adv-001", "x^2 - 5x - 14 = 0\nx = (5 ± sqrt(25 + 56))/2\nx = (5 ± 9)/2\nx = 7", C),
 ("sat-adv-002", "2^(x+1) = 32\n2^(x+1) = 2^5\nx + 1 = 5\nx = 4", C),
 ("sat-adv-003", "g(-2) = (-2)^2 - 3(-2)\n= 4 + 6\n= 10", C),
 ("sat-adv-004", "x^2 - 9 = (x+3)(x-3)\nAnswer: B", C),
 ("sat-psd-001", "0.8P = 40\nP = 40/0.8\nP = 50", C),
 ("sat-psd-001", "P - 0.2P = 40\n0.8P = 40\nP = 50", C),
 ("sat-psd-001", "80% of P = $40\nP = $50", C),
 ("sat-psd-002", "speed = 150/2.5 = 60 mph\ndistance = 60 * 4 = 240 miles", C),
 ("sat-psd-002", "150/2.5 = d/4\nd = 4*150/2.5\nd = 240", C),
 ("sat-psd-003", "sum = 5*12 = 60\n10 + 14 + 8 + 15 = 47\n60 - 47 = 13", C),
 ("sat-psd-004", "P(blue) = 5/(4+5+3)\n= 5/12\n≈ 0.4167", C),
 ("sat-geo-001", "d^2 = 12^2 + 5^2\nd^2 = 169\nd = 13", C),
 ("sat-geo-001", "d = sqrt(144 + 25) = sqrt(169) = 13", C),
 ("sat-geo-002", "sin A = 3/5\nso adjacent = 4 (3-4-5 triangle)\ncos A = 4/5", C),
 ("sat-geo-003", "pi r^2 = 49pi\nr = 7\nC = 2pi r = 14pi", C),
 ("sat-geo-004", "x + 3x = 180\n4x = 180\nx = 45\nlarger = 3*45 = 135", C),
 ("sat-geo-004", "x + 3x = 180\nx = 45\n3x = 135 degrees", C),
 # ---------- flawed work (miss / localisation probes)
 ("sat-alg-001", "3x + 5 = 20\n3x = 25\nx = 25/3", I(2)),
 ("sat-alg-001", "3x + 5 = 20\n3x = 15\nx = 12", I(3)),
 ("sat-alg-001", "3x + 5 = 20\nx + 5 = 20/3\nx = 5/3", I(2)),
 ("sat-alg-001", "3x + 5 = 20\n3x = 15\nx = 45", I(3)),
 ("sat-alg-002", "x + y = 10\nx - y = 4\n2x = 6\nx = 3", I(3)),
 ("sat-alg-002", "x + y = 10\nx - y = 4\ny = 10 - x\nx - 10 - x = 4\n-10 = 4", I(4)),
 ("sat-alg-004", "2x - 3 < 11\n2x < 8\nx < 4\ngreatest integer is 3", I(2)),
 ("sat-adv-001", "x^2 - 5x - 14 = 0\n(x + 7)(x - 2) = 0\nx = 2", I(2)),
 ("sat-adv-002", "2^(x+1) = 32\nx + 1 = 16\nx = 15", I(2)),
 ("sat-adv-003", "g(-2) = (-2)^2 - 3(-2)\n= -4 + 6\n= 2", I(2)),
 ("sat-adv-003", "g(-2) = -2^2 - 3*(-2)\n= -4 + 6\n= 2", I(1)),
 ("sat-psd-001", "1.2 * 40 = 48\nP = 48", I(1)),
 ("sat-psd-001", "0.8P = 40\nP = 40 * 0.8\nP = 32", I(2)),
 ("sat-psd-002", "150/2.5 = 60\n60 * 4 = 250", I(2)),
 ("sat-psd-003", "10 + 14 + 8 + 15 = 47\n47/4 = 11.75", I(2)),
 ("sat-psd-004", "P = 5/(4+3)\n= 5/7", I(1)),
 ("sat-geo-001", "d = 12 + 5\nd = 17", I(1)),
 ("sat-geo-001", "d^2 = 12^2 + 5^2\nd^2 = 144 + 25 = 179\nd = sqrt(179)", I(2)),
 ("sat-geo-003", "pi r^2 = 49pi\nr = 7\nC = pi r^2 = 49pi", I(3)),
 ("sat-geo-004", "x + 3x = 90\n4x = 90\nx = 22.5\n3x = 67.5", I(1)),
 ("sat-geo-004", "x + 3x = 180\n3x = 180\nx = 60\n3x = 180", I(2)),
]
rows = []
for qid, work, exp in cases:
    r = ch.check(CheckRequest(cartridge="sat_math", question_id=qid, working_text=work))
    fw = r.first_wrong_step
    got_line = fw.line_number if fw else None
    basis = fw.basis if fw else None
    ok_verdict = (r.verdict == "correct") if exp == C else (r.verdict == "incorrect")
    ok_line = True if exp == C else (exp[1] is None or got_line == exp[1])
    # a correct case with a proven/possible mistake shown is an alarm even if verdict is correct
    alarm = exp == C and (r.verdict == "incorrect" or bool(r.mistakes) or bool(fw))
    rows.append(dict(q=qid, exp=exp if exp == C else f"incorrect@L{exp[1]}", verdict=r.verdict, line=got_line,
                     basis=basis, ok=ok_verdict and ok_line and not alarm, alarm=alarm,
                     work=work.replace("\n", " | ")))
bad = [x for x in rows if not x["ok"]]
print(f"{len(rows)} cases, {len(rows)-len(bad)} as expected, {len(bad)} not")
for x in bad:
    print(json.dumps(x))
n_flawed = sum(1 for _,_,e in cases if e != C)
proof = sum(1 for x in rows if x["exp"]!="correct" and x["basis"]=="proof")
print("flawed with a proof-based location:", proof, "/", n_flawed)
