"""Independent solvers for AQuA-RAT review rows 40-99."""
from fractions import Fraction as F
import itertools, math
import sympy as sp
from .core import r, U

def run():
    r(40, F("12.50")/F("0.25"), "12.50 / 0.25")
    r(41, "4^5", "each of 5 candies goes to one of 4 children: 4^5")
    a, b = F(13, 10), F(1)
    r(42, (a*23)/(a+b), "rates 1.3 : 1; job = 1.3 x 23; time = job / 2.3")
    r(43, 100-F(4896)/(F(6400)*F(9,10))*100, "after 10%: 5760; 4896/5760 = 0.85, second discount 15%")
    r(44, "16:15" if F(4)*F(4,3) / 5 == F(16, 15) else None, "dog 4 leaps x 4/3 hare-leaps = 16/3 per unit; hare 5; ratio 16:15")
    r(45, "t/25" if F(2)/50 == F(1, 25) else None, "price 2t/50 = t/25")
    r(46, (F(490)-F("465.5"))/490*100, "(490-465.5)/490")
    r(47, F(500)/F(5, 100), "500 / 0.05")
    k = sp.symbols('k'); r(48, sp.solve(sp.Eq((6*k+15)*8, (5*k+15)*9), k)[0]*6, "(6k+15)/(5k+15)=9/8")
    r(49, (3*75) % 7, "225 mod 7")
    r(50, F(200, 100+100)*1000, "trains close at 200 mph, 200 miles: 1 hour; bee flies 1000 miles")
    goat = F(2400)*3/50; sheep = goat*30/27; pig = sheep*9/6
    r(51, pig, "elephant 2400; goat 144; sheep 160; pig 240")
    s = sp.symbols('s'); sv = sp.solve(sp.Eq(650*(s+5)+325*s, 15925), s)[0]; r(52, 2*sv+5, "gold = silver + 5")
    r(53, F(1105000+39000, 13), "(cost + profit)/13")
    r(54, F(30)*F(24)/100, "30% x 24%")
    cp = sp.symbols('cp'); r(55, sp.solve(sp.Eq(20/cp, F(2, 100)), cp)[0], "loss rises by 2 percentage points: 20/CP = 2%", "medium")
    r(56, round(F(9800)/(F("1.20")-F("0.65"))), "1.20u = 9800 + 0.65u, u = 17818.18 (rounded to nearest whole unit)", "medium")
    r(57, 2-(2-7), "7~ = -5; (-5)~ = 7")
    r(58, math.floor(F(40*30, 11)), "1200 cuts; 12 pieces need 11 cuts per roll: 109 whole rolls", "medium")
    r(59, math.factorial(3)*math.factorial(3), "men fill back row 3!; women fill front row 3!")
    r(60, "1/25" if F(sum(1 for n in range(1, 101) if round(n**(1/3))**3 == n), 100) == F(1, 25) else None, "cubes 1,8,27,64")
    d = sp.symbols('d'); r(61, sp.solve(sp.Eq(d/30-d/50, F(40, 60)), d)[0], "d/30 - d/50 = 40 min")
    first = 50*2; second = F(50*100, first); r(62, second, "HCF x LCM = product; first = 100")
    r(63, math.comb(10, 9), "choose 9 of the 10 others")
    n = next(N for N in range(1001, 10**6) if all((lambda M: M % 5 == 1)(M) for M in [N]) and _p64(N)); r(64, n, "search N>1000 satisfying 4 successive divide-by-5-remainder-1 steps")
    r(65, 30*10-(22*8+29), "total ages at 10 people minus first 9")
    r(66, F(5)/(32-12)*60, "20 extra laps/h; 5 laps takes 15 min")
    r(67, F(26-6)*3/4, "Yuvaraj now 20; Ganguly 15")
    U(68, "standard reading gives selling price 13.75, which is not among the options; statement appears garbled")
    T, G = sp.symbols('T G'); sol = sp.solve([sp.Eq(G-16, 8*(T-16)), sp.Eq(G+8, 3*(T+8))], [T, G])
    ratio = F(sol[T]-8)/F(sol[G]-8); r(69, f"{ratio.numerator}:{ratio.denominator}", "ages 25.6 and 92.8 now (non-integer but consistent); ratio 8 years ago reduced")
    r(70, min(abs(89-9*a_) for a_ in range(-100, 100)), "search integer a")
    r(71, "Rafa" if _p71() == "Rafa" else None, "enumerate who served first and win splits that fit the stated counts")
    r(72, _p72(), "least k bags such that subset sums reach every amount 1..158")
    r(73, F(250-10), "each now has 240")
    pts = {"y = x - 4": lambda x: x-4, "y = x -5": lambda x: x-5, "y = 2x -4": lambda x: 2*x-4, "y = 2x -5": lambda x: 2*x-5, "y = 3x -4": lambda x: 3*x-4}
    good = [t for t, f in pts.items() if f(10) == 5 and f(5) == 0]; r(74, good[0] if len(good) == 1 else None, "line must give 5 at x=10 and 0 at x=5")
    Q = sp.symbols('Q'); r(75, sp.solve(sp.Eq(F(26, 100)*(Q-7), F(24, 100)*Q), Q)[0], "replace 7 L of mixture by milk: water 0.26(Q-7) = 0.24Q")
    l = sp.ilcm(sp.ilcm(21, 36), 56); sq = next(m for m in range(1, 10**4) if (l*m) == int(math.isqrt(l*m))**2); r(76, l*sq, "least square multiple of lcm 504")
    r(77, [y for y in (1947, 1948, 1980, 2000, 1998) if y % 59 == 0 and y + y//59 <= 2025][0], "birth year divisible by 59 with death year in range")
    r(78, next(b_ for b_ in range(22) if 2*(21-b_)+4*b_ == 50), "2a+4b=50, a+b=21")
    r(79, F(5175)/F("1.15")/9*4, "A=4500 before raise; B = 4/9 of A")
    s_, l_ = sp.symbols('s_ l_'); sol = sp.solve([sp.Eq(3*l_-4*s_, 5), sp.Eq(s_+l_, 6*(l_-s_)+6)], [s_, l_]); r(80, f"{sol[l_]}, {sol[s_]}", "solve the two conditions (larger, smaller)")
    r(81, F(54)*F(2, 3)**3, "ball = 2/3 pad = 2/3 x 2/3 glove = (2/3)^3 bat")
    X = 3; r(82, F(1, X)*X**3-7, "evaluate Y at X=3")
    A1, B1 = sp.symbols('A1 B1'); s2 = sp.solve([sp.Eq(A1-B1, F(1, 10)), sp.Eq(A1**2-B1**2, F(1, 4))], [A1, B1]); r(83, (s2[0][0]-1)*100, "growth factors a,b: a-b=0.1, a^2-b^2=0.25")
    r(84, sum(1 for P in range(10) if int(f"18{P}6") % 8 == 0), "test P = 0..9")
    r(85, F(100)*(1-F(68, 100))/(1-F(20, 100)), "solids 32 kg are 80% of the new mass")
    U(86, "question is garbled (sum of the set has no zeros, product is not requested); cannot determine intended quantity")
    r(87, "5K/4" if F(1, 2)*10*F(1, 4) == F(5, 4) else None, "half of K per week are free: 10 x K/2 x 0.25")
    x = sp.symbols('x', positive=True); r(88, sp.solve(sp.Eq(45*x, 9*5*22), x)[0], "45x = 9 x 5 x 22")
    r(89, F(200)*(F(85)-15)/100, "200 x (85%-15%)")
    n_ = sp.symbols('n_'); r(90, sp.solve(sp.Eq(46*n_+55*4, 48*(n_+4)), n_)[0], "(46n+220)/(n+4)=48")
    x = 3
    for _ in range(30): x = 2*x-1
    r(91, x, "iterate x -> 2x-1 thirty times from 3")
    r(92, 2+F(4, 2), "2 certain heads plus expected 2 from 4 fair tosses")
    s = sp.symbols('s', positive=True); sv = sp.solve(sp.Eq((s+14)*s, 2*s**2), s)[0]; r(93, 4*sv, "perimeter of square")
    r(94, F(120*5+80*10, 200), "defective parts (5% of 120 + 10% of 80) over 200, as a percent")
    xx = sp.symbols('xx', positive=True); r(95, sp.solve(sp.Eq(12/(xx-1), 12/xx+1), xx)[0], "12/(x-1) = 12/x + 1")
    r(96, 19+6, "W avg = red+19, V avg = red-6")
    r(97, str(2*20*sp.pi), "notches meet when vt(1/50+1/12.5)=2*pi*k, so vt=20*pi*k; second meeting k=2", "medium")
    r(98, math.comb(10, 5)*5, "choose 5 members then a captain from them")
    r(99, F(62, 6)*60, "62/6 x 60")

def _p64(N):
    for _ in range(4):
        if N % 5 != 1: return False
        N = 4*(N-1)//5
    return True

def _p71():
    ok = set()
    for first in ("Rafa", "Roger"):
        server = [first if i % 2 == 0 else ("Roger" if first == "Rafa" else "Rafa") for i in range(9)]
        for winners in itertools.product(("Rafa", "Roger"), repeat=9):
            if winners.count("Rafa") == 6 and winners.count("Roger") == 3 and sum(w != s for w, s in zip(winners, server)) == 5:
                ok.add(first)
    return next(iter(ok)) if len(ok) == 1 else None

def _p72():
    for k in range(1, 20):
        # k bags totalling 158: greedy powers of two then remainder, verify all sums reachable
        bags = [2**i for i in range(k-1)]; rest = 158-sum(bags)
        if rest < 0: continue
        bags = bags+[rest]
        sums = {0}
        for b in bags: sums |= {s+b for s in sums}
        if all(v in sums for v in range(1, 159)): return k
