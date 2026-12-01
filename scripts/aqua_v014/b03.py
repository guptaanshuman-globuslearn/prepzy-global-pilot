"""Independent solvers for AQuA-RAT review rows 170-249."""
from fractions import Fraction as F
import itertools, math
import sympy as sp
from .core import r, ra, U

def _bridge(times):
    import heapq
    start = (tuple(sorted(times)), (), True)
    pq = [(0, start)]; seen = {}
    while pq:
        t, (L, R_, tl) = heapq.heappop(pq)
        if not L: return t
        if seen.get((L, R_, tl), 10**9) <= t: continue
        seen[(L, R_, tl)] = t
        if tl:
            for a, b in itertools.combinations(range(len(L)), 2):
                nl = tuple(x for i, x in enumerate(L) if i not in (a, b)); nr = tuple(sorted(R_+(L[a], L[b])))
                heapq.heappush(pq, (t+max(L[a], L[b]), (nl, nr, False)))
        else:
            for a in range(len(R_)):
                nr = tuple(x for i, x in enumerate(R_) if i != a); nl = tuple(sorted(L+(R_[a],)))
                heapq.heappush(pq, (t+R_[a], (nl, nr, True)))

def run():
    ra(170, F(5, 2)/6*100, "sugar 2.5 L of 6 L = 41.7%, nearest option 40%")
    r(171, 100-(40+70-15), "union 95%")
    sols = [(g, f, p) for g in range(1, 8) for f in range(1, 8) for p in range(1, 8) if g+f+p == 7 and 9*g+7*f+5*p == 53]
    r(172, sols[0][0], "good/fair/poor days") if len(sols) == 1 else U(172, "9g+7f+5p=53 with 7 days has several solutions with all three day types: %s" % sols)
    m = sp.symbols('m', positive=True); sol = [s for s in sp.solve(sp.Eq(240/(m-4), 240/m+5), m) if s > 4][0]; r(173, sol-4, "240/(m-4) = 240/m + 5; students who went = m-4")
    r(174, math.factorial(4)//2, "Joey ahead of father in half of the 4! orders")
    U(175, "BC is not determined: AC=AB+BC=12 and BD=BC+CD=10 leave BC free")
    r(176, F(90-30, 10), "(90-30)/10")
    x = sp.symbols('x'); r(177, sp.solve(sp.Eq(F(3, 10)*9+F(22, 100)*x, F(26, 100)*(9+x)), x)[0], "cashew balance")
    r(178, F(12, 100)*10*2, "0.12 m x 10 m x 2 m")
    gain = F(2200)/F(11, 10)-1950; r(179, f"gains Rs. {gain}" if gain > 0 else f"loses Rs. {-gain}", "credit price discounted one year at 10% = 2000; gain over 1950")
    r(180, F(16)*12/12, "$1 per ounce")
    r(181, 2+2*2, "200% more than 2 inches is 3 x 2 = 6 inches", "medium")
    p = sp.symbols('p'); r(182, 3*sp.solve(sp.Eq((p+F(3, 2)*p+3*p)/3, 110), p)[0], "Pankaj p, Sohan 1.5p, Akhil 3p")
    U(183, "options are symbolic and the expected quantity (time to try all candidate passwords of 8, 9 and 10 digits) is not uniquely specified")
    r(184, F(30)*F(80, 100)/F(96, 100), "pure oil 24 L is 96% of the double-refined oil")
    r(185, F(53040)/F(52, 100)/F(68, 100), "male voters are 52% of 68% of all voters")
    r(186, F(16, 128)*100, "16/128")
    ra(187, (F(1, 60)-F(1, 80))*20*100, "Joseph's rate 1/240 per minute x 20 min = 8.33%, nearest option 8.4%")
    l = math.lcm(252, 308, 198); r(188, f"{l//60} minutes and {l%60} seconds", "lcm of 252, 308 and 198 seconds")
    r(189, F(400000-500000, 500000)*100, "percent change")
    r(190, F(120, 20)-F(120, 30), "round trip 120 miles")
    r(191, F(9)/12*6, "n/6 x 12 = 9")
    r(192, f"When B covers {1000-40} m, C covers {1000-64} m.", "when A has run 1000 m, B has run 960 and C 936")
    total = 7*222; top4 = 4*270; low3 = total-top4; r(193, F(low3, 3), "top four at least 270 each; remaining three at most 270, maximise the smallest by equalising")
    raj = 32-8; father = 2*(raj+4)-4; mother = 2*(raj-2)+2; r(194, father+mother, "Raj 24; father 52; mother 46")
    r(195, "1.21x", "two 10% increases: 1.1^2") if F(11, 10)**2 == F(121, 100) else None
    r(196, 26+18-1, "26+18-1")
    b = sp.symbols('b'); r(197, 49-sp.solve(sp.Eq(2*(49-b+6), 9*(b-11)), b)[0], "parts a+b=49, (a+6)/(b-11)=9/2; greater part", "medium")
    r(198, F(35-21, 35)*100, "14 of 35 not seen")
    r(199, F("218.50")/F("1.15")/F("0.95"), "price = cost x 1.15 x 0.95")
    r(200, F(36, 2), "36 = 2 x L")
    g_, t = sp.symbols('g_ t'); r(201, sp.solve(sp.Eq((g_+t)/2, t+23), g_)[0]-t, "(G+T)/2 = T+23 so G-T = 46")
    r(202, F(100)/(F(25, 100)*F(50, 100)), "12.5% of the class")
    d = sp.symbols('d', positive=True); r(203, sp.solve(sp.Eq(d/10+d/9-2*d/12, F(10, 60)), d)[0], "A's time minus B's time = 10 min")
    a, b, c = sp.symbols('a b c', positive=True); sol = sp.solve([sp.Eq(a*b, 25), sp.Eq(b*c, 50), sp.Eq(a*c, 72)], [a, b, c], dict=True)[0]; r(204, sol[a]*sol[b]*sol[c], "volume = sqrt(25 x 50 x 72)")
    r(205, F(30, 100)*F(170, 100)*100, "0.3 x 1.7")
    k = sp.symbols('k'); r(206, 3*sp.solve(sp.Eq(3*k-2*k, 6000), k)[0], "ratio 3:2, difference 6000")
    r(207, 7*sp.solve(sp.Eq(8*k-7*k, 4000), k)[0], "ratio 8:7, difference 4000")
    s = sp.symbols('s', positive=True); r(208, sp.solve(sp.Eq(sp.sqrt(3)/4*s**2, 4*sp.sqrt(3)), s)[0], "equilateral area formula")
    r(209, sum(n for n in range(21, 30, 2)), "21+23+25+27+29")
    U(210, "seating rule ('different numbers of people at each table') is not well defined")
    U(211, "units are mixed (kmph vs m/s) and the computed speed (about 16.1 m/s) matches no option")
    r(212, F(200, 4*6), "200 man-hours for 100 parcels; B supplies 24 man-hours a day")
    r(213, _bridge([1, 2, 7, 10]), "uniform-cost search over crossings")
    best = max(range(0, 40), key=lambda k_: (200+20*k_)*(F(2)-F(1, 10)*k_)); r(214, 200+20*best, "revenue (200+20k)(2-0.1k) maximised over integer k")
    r(215, F(12)*5/3, "son = 12 x 5/3")
    r(216, f"{32000*3//8},{32000*5//8}", "32000 split 3:5")
    r(217, F(3200)*F(10, 100)*F(40, 365), "simple interest, 365-day year")
    r(218, math.comb(9, 3), "stars and bars: 10 pastries, each of 4 kinds at least once")
    t = sp.symbols('t'); sol = sp.solve(sp.Eq(1-t/5, 4*(1-t/4)), t)[0]; r(219, f"{sol.p}/{sol.q} hours", "fuel fractions: 1-t/5 = 4(1-t/4)")
    r(220, 30+65-1, "finishers ahead + behind + him")
    r(221, 4*math.isqrt(25-16), "other side 3 from Pythagoras")
    water = F(2, 3)+F(3, 5)+F(4, 7); milk = F(1, 3)+F(2, 5)+F(3, 7); q = water/milk; r(222, f"{q.numerator}:{q.denominator}", "equal quantities; ratios are milk:water per mixture")
    r(223, 5*65000-315000, "5 x 65,000 minus 315,000")
    r(224, F(25)*F("1.08")**2, "growth 6.5% + 1.5% = 8% a year for 2 years")
    U(225, "stated rate is per square metre (gives 1450.80, not an option) while the keyed number uses the carpet length; transcription error suspected")
    k = sp.symbols('k'); r(226, 2*sp.solve(sp.Eq((2*k-6)/(3*k), F(2, 3)*F(2, 3)), k)[0], "(2k-6)/3k = 4/9")
    prime = lambda n: n > 1 and all(n % q != 0 for q in range(2, int(n**.5)+1))
    opts = {"I": (50, 11), "II": (50, 21), "III": (200, 89)}
    ok = [k_ for k_, (bet, n) in opts.items() if (2*bet if prime(n) else bet/2) == 100]; r(227, "I only" if ok == ["I"] else None, "evaluate winnings for each case")
    pr = [n for n in range(10, 100) if prime(n)]; found = [(A, B, C) for A in pr for B in pr for C in pr if len({A, B, C}) == 3 and B+C <= 31 and A+C < B+C and A+B <= 31 and A+B > B+C]; r(228, found[0][2] if len(found) == 1 else None, "brute-force the three clues over two-digit primes")
    r(229, F(72-36, 72)*100, "(72-36)/72")
    girls, boys = 12, 6; right = 12; left_boys = F(boys, 6); left_girls = 6-left_boys; r(230, girls-left_girls, "left-handed total 6; boys contribute 1")
    ra(231, F(130, 60), "130/60 = 2.17 h; nearest option 2.16 hr")
    U(232, "'additional 5 percent' can mean 5 points (40%) or a compounded 5% (41.75%); both appear among the options")
    r(233, 10*math.comb(6, 2), "one of 10 non-employees, two of 6 employees")
    r(234, sp.solve(sp.Eq(F(1, 2)*sp.Symbol('n')*(85+215), 180*(sp.Symbol('n')-2)), sp.Symbol('n'))[0], "assumes the degree signs were lost (85 and 215 degrees): n/2 x 300 = 180(n-2)", "medium")
    gl = sp.symbols('gl'); r(235, sp.solve(sp.Eq(4*gl-gl, 18), gl)[0], "plastic - glass = 18 = 3 x glass")
    N = sp.symbols('N'); r(236, sp.solve(sp.Eq(250*N, 290*(N-400)), N)[0], "250N = 290(N-400)")
    pr_ = F(sum(1 for a in range(1, 24) for b in range(1, 24) if a > b), 23*23); r(237, f"{pr_.numerator}/{pr_.denominator}", "count pairs (a,b) with a>b out of 23x23")
    r(238, 12-5, "12-5")
    green_mid = F(72, 2); blue_mid = F(11, 2)+F(72)*F(3, 4)/2; r(239, green_mid-blue_mid, "green crosses the middle at 36 min; blue (starting 5.5 min later, 54 min trip) at 32.5 min", "medium")
    r(240, F(13)/F(4, 100), "13 / 0.04")
    r(241, math.comb(8, 2), "C(8,2)")
    r(242, 16*24-323, "16 tickets x 24 minus savings")
    r(243, 220*6*F(10, 100), "10% of 1320")
    r(244, 100-20-20, "100% - 20% - 20%")
    r(245, 1/(F(1, 3)-F(1, 4)), "Lisa's rate 1/3 - 1/4")
    b = sp.symbols('b', positive=True); r(246, sp.solve(sp.Eq((3*b)*(3*b-1)+3*b, 900), b)[0], "each of 3b students bows to the other 3b-1 students and the teacher", "medium")
    ra(247, 1/(F(1, 6)+F(1, 4)-F(1, 13)), "net fill rate 1/6+1/4-1/13 per hour (second tap read as the hot tap): 2.94 h")
    ok = [o for o in (7, 5, 4, 2, 8) if (43-o) % 6 == 0]; r(248, ok[0] if len(ok) == 1 else None, "options leaving a multiple of 6; 1 would also work but is not offered", "medium")
    r(249, F("179.95")*2, "sale price is 50% of the regular price")
