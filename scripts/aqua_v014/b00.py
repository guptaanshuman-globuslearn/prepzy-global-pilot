"""Independent solvers for AQuA-RAT review rows 0-39 (from the question text only; never the rationale)."""
from fractions import Fraction as F
import itertools
import sympy as sp
from .core import r, U

def run():
    r(0, F(900)*F(6,10)/60, "900 km/h x 0.6 = 540 mi/h; 540/60 = 9 mi/min")
    x, y = sp.symbols('x y', positive=True)
    s = sp.solve([sp.Eq(x/y, 60), sp.Eq((x+750)/240, y)], [x, y], dict=True)[0]
    r(1, s[x], "length x, speed y: x/y=60 and (x+750)/240=y")
    short_area, width = 12, 2
    short = F(short_area, width); long_ = 3*short
    r(2, short+long_, "shorter length 6, longer 3x = 18, original 24")
    pts = {"(1,1)":(1,1),"(0,3)":(0,3),"(2,0)":(2,0),"(3,6)":(3,6),"(6,3)":(6,3)}
    ok = [k for k,(px,py) in pts.items() if all(k_*px+2*py == 6 for k_ in range(-5,6))]
    r(3, ok[0] if len(ok)==1 else None, "test each point against kx+2y=6 for k=-5..5; exactly one holds for every k")
    r(4, F(5000,200)+1-12, "break-even is 25 tickets; profit needs 26; minus 12 signed up")
    r(5, 3*820-850-705, "3x820 minus the two known commissions")
    r(6, F(1200)*F(85,100)/5, "1200 x 0.85 / 5")
    U(7, "triangle problem does not fix where F lies on CA; underdetermined as stated")
    r(8, 8*240-3*120, "total 8x240 minus outdoor 3x120")
    water = 50*F(95,100)/F(90,100)-F(5,2)*0  # remaining solution mass = salt/0.10
    r(9, F(50)*F(5,100)/F(10,100)-F(50)*F(5,100), "salt 2.5 L fixed; solution 25 L at 10%; water 22.5 L")
    r(10, [o for o in (15,27,14,12,20) if all(v % o == 0 for v in range(9, 400, 9))] or "none", "x multiple of lcm(3,9)=9 only; test options on multiples of 9")
    cones = 2*sp.factorial(3)*sp.factorial(3)
    r(11, int(cones), "alternating colours: 2 patterns x 3! x 3! with distinguishable cones", "medium")
    r(12, F(3)*3, "spirit 3k, water 2k, k=3: spirit = 9")
    r(13, F(330)/40+F(330)/50, "each leg 330 miles; 330/40 + 330/50", "medium")
    r(14, F(24,10)/(F(6,10)*F(4,10)), "24% of fund >= 2.4 million")
    r(15, (F(7272,100)-2)/F(104,100), "(72.72-2)/1.04")
    U(16, "Grace's budget is not stated to equal Alex's; options do not contain the Alex-based value 24")
    r(17, F(45000)*F(30,100)*F(80,100), "13,500 responded; 80% did not prefer A")
    r(18, F(100000+500, 2)/1000, "A=(100000+500)/2 votes = 50.25%")
    r(19, F("0.95")*44/(F(44)/F("1.1"))*100-100, "cost 40; sells at 41.8; gain 4.5%")
    r(20, F(216)/(F(8)*F(15,100)), "216 / (8 x 0.15)")
    r(21, 1500+600-400-1300, "1500+600-400-1300")
    f = sp.symbols('f'); r(22, sp.solve(sp.Eq(F(8,10)*f+96, f), f)[0], "0.8F + 96 = F")
    r(23, "5 times every 18 years" if F(1,6)+F(1,9) == F(5,18) else None, "combined rate 1/6+1/9 = 5/18 trips per year")
    r(24, F(30*6, 5), "stock picks: 5N = 30 x 6")
    r(25, "3hours" if 3*60 > 175 else "175 minutes", "180 min vs 175 min")
    xs = sp.symbols('xs'); sol = sp.solve(sp.Eq(15/(xs**2-4)-2/(xs-2), 1), xs)
    r(26, "-5 and 3" if set(sol) == {-5, 3} else None, "solve 15/(x^2-4)-2/(x-2)=1 with sympy")
    r(27, F(6*4*120, 4*5), "field = 6x4x120 ha; divide by 4 tractors x 5 days")
    r(28, F(24*10, 240), "24x10=240 children; columns of 240 give 1 column")
    p = F(56000, 7)*3; s_ = F(56000, 7)*4; k = F(56000, 7)*2
    r(29, s_+1+1, "after raise Prakash = Sanjay+1; Kiran must demand Prakash+1")
    L = F(19)/F(95, 100); r(30, F(19)-L*F(80,100), "list 20, retailer cost 16, sale 19")
    r(31, (36*2/12)**3*56, "side 72 in = 6 ft; volume 216 ft^3 x 56 lb")
    v = sp.symbols('v', positive=True); r(32, sp.solve(sp.Eq(50/(v/2)-50/v, 2), v)[0], "extra time 50/v = 2 h")
    r(33, "II & III", "closed cylinder touches sphere on the equator circle and at the two poles", "medium")
    r(34, 100-F(60)*F(3,2), "left-handed L: both = 2L/3 = 60 so L = 90%; not-left = 10%")
    kids = list(itertools.product("BG", repeat=2)); atl = [c for c in kids if "G" in c]
    r(35, F(sum(c == ("G","G") for c in atl), len(atl)), "enumerate 2 children, condition on at least one girl")
    r(36, F((2*16000+5*40000)*52)/10**6, "weekly total x 52 weeks")
    day = next(d for d in range(1, 100) if (20*((d+1)//2) - 15*(d//2)) >= 60)
    r(37, f"on the {day}th day" if day % 10 not in (1,2,3) or day in (11,12,13) else f"on the {day}{'st' if day%10==1 else 'nd' if day%10==2 else 'rd'} day", "simulate day by day")
    best = min(a+b for a in range(0,30) for b in range(0,30) if 500*a-300*b == 1200)
    r(38, best, "search 500a-300b=1200 for min a+b")
    ys = [y_ for y_ in range(1, 200) if 16 % y_ == 3]; r(39, sum(ys), "y values with 16 mod y = 3")
