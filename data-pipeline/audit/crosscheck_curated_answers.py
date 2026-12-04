"""Exact arithmetic cross-checks for original French exercise answers.

These checks corroborate transcribed answer values. They do not certify every
step in a worked solution, every rubric criterion, or curricular completeness.
"""
from fractions import Fraction as F
from itertools import product
from math import gcd
from math import lcm
from statistics import median, mode
from sympy import cos, isprime, pi, sin, sqrt, tan

from check_curated_algebra import check_equations, check_polynomials


def subtract(a, b):
    return tuple(x - y for x, y in zip(a, b, strict=True))


def dot(a, b):
    return sum(x*y for x, y in zip(a, b, strict=True))


def answer_checks():
    numbers = {
        "N01-01": F("0.125") == F(1, 8) and F(2, 3).denominator == 3,
        "N01-02": F(18, 48) == F("0.375"),
        "N01-03": F("-1.075") == F(-43, 40),
        "N01-04": F(2)**5 * F(2)**-3 == 4,
        "N01-05": F("0.000072") == F("7.2") * F(10)**-5,
        "N01-06": sqrt((-9)**2) == 9 and sqrt(F(49,64)) == F(7,8),
        "N01-08": 2-5 == -3,
        "N01-09": F(27,99) == F(3,11),
        "N01-10": sqrt(6-2)/(6-3) == F(2,3),
        "A02-01": divmod(413,17) == (24,5),
        "A02-02": divmod(115,13) == (8,11),
        "A02-03": [d for d in range(10) if int(f"42{d}5")%9 == 0] == [7],
        "A02-05": bool(isprime(97)),
        "A02-06": 2**2 * 3**3 * 5 == 540,
        "A02-07": F(84,126) == F(2,3) and gcd(84,126) == 42,
        "A02-08": gcd(96,72) == 24 and (96//24,72//24)==(4,3),
        "A02-09": lcm(18,24)==72,
        "A02-10": [n for n in range(40,81) if n%7==3 and not n%5]==[45,80],
        "A02-11": next(n for n in range(51,59) if n%8==31%8)==55,
        "A02-12": sum(n%6==0 and n%9!=0 for n in range(100,201))==11,
        "A02-13": 10*8+1==81 and not 81%9,
        "A02-14": [(i,36//i) for i in range(1,7) if not 36%i]
                   == [(1,36),(2,18),(3,12),(4,9),(6,6)],
    }
    vectors = {
        "V03-01": subtract((4,1),(-2,3))==(6,-2),
        "V03-03": subtract((-2,1),(2,-1))==subtract((-3,4),(1,2)),
        "V03-04": subtract((2,4),(1,0))==subtract((5,6),(4,2)),
        "V03-05": subtract((2,-1),(-4,3))==subtract((8,-5),(2,-1)),
        "V03-06": subtract((-3,-8),(1,-2))==tuple(-2*t for t in subtract((3,1),(1,-2))),
        "V03-07": tuple(-3*t for t in (2,-3))==(-6,9),
        "V03-08": (3+2,3-2)==(5,1),
        "V03-09": tuple(a+2*b for a,b in zip(subtract((2,-1),(6,1)),
                                             subtract((8,2),(6,1))))==(0,0),
        "V03-11": subtract((5,5),(-1,2))==tuple(3*t for t in subtract((1,3),(-1,2))),
        "V03-13": (0,-2)==tuple(F(-1,2)*t for t in (0,4)) and 0*0-4*3==-12,
        "P04-01": [(x,0) for x,_ in [(-3,4),(2,0)]]==[(-3,0),(2,0)],
        "P04-02": subtract((3,-2),(7,-2))==(-4,0),
        "P04-03": subtract((-1,0),(2,6))==(-3,-6),

        "P04-07": (F(3,12)*8, (1-F(3,12))*8)==(2,6),
        "P04-09": sqrt(6**2+8**2)==10 and F(6*8,10)==F(24,5),
        "P04-10": subtract((1,0),(4,3))==(-3,-3) and abs(4-1)==3,
        "P04-11": subtract((9,0),(1,4))==(8,-4),
        "P04-12": F(2,5-2)*9==6,
    }
    order = {
        "O05-01": F(7,12)-F(5,8)==F(-1,24),
        "O05-02": tuple(-3*x for x in (2,-4))==(-6,12),
        "O05-03": sorted(x-2*y for x,y in product((1,4),(-2,3)))[::3]==[-5,8],
        "O05-04": sorted(x*y for x,y in product((-2,3),(1,4)))[::3]==[-8,12],
        "O05-05": (0**2,max((-3)**2,2**2))==(0,9),
        "O05-06": 18 < F(17,4)**2,
        "O05-07": (F(1,-2),F(1,-5))==(F(-1,2),F(-1,5)),
        "O05-08": (12-F("0.3"),12+F("0.3"))==(F("11.7"),F("12.3")),
        "O05-09": max(-2,1)==1 and 1<=4,
        "D06-01": dot((2,-3),(3,2))==0 and 2*(-3)+6==0 and -3*2+6==0,
        "D06-02": [3*x-1 for x in (1,3)]==[2,8],
        "D06-04": subtract((4,1),(1,3))==(3,-2),
        "D06-06": 5==2*3-1 and 3+5==8,
        "D06-08": 3*2+4*(-1)-2==0,
        "D06-09": [2*x+1 for x in (0,2,-1)]==[1,5,-1],
        "D06-10": 2+1==-2+5==3 and 2+2*3==8,
    }
    trig = {
        "T09-01": 150*pi/180==5*pi/6,
        "T09-02": (-3*pi/4)*180/pi==-135,
        "T09-03": 17*pi/6-2*pi==5*pi/6,
        "T09-04": (cos(5*pi/6),sin(5*pi/6))==(-sqrt(3)/2,F(1,2)),
        "T09-05": (sin(-pi/4),cos(-pi/4))==(-sqrt(2)/2,sqrt(2)/2),
        "T09-06": F(-3,5)**2+F(-4,5)**2==1 and F(-4,5)/F(-3,5)==F(4,3),
        "T09-09": cos(3*pi/2)==0 and tan(pi)==0,
        "T09-10": 2*F(3,5)**2!=1 and F(3,5)**2+F(4,5)**2==1,
        "T10-01": all(sin(x)==F(1,2) for x in (pi/6,5*pi/6)),
        "T10-02": all(cos(x)==F(-1,2) for x in (2*pi/3,-2*pi/3)),
        "T10-03": sin(-pi/2)==-1,
        "T10-04": sqrt(5)/2>1,
        "T10-05": all(tan(x)==-1 for x in (3*pi/4,7*pi/4)),
        "T10-06": cos(0)==cos(2*pi)==1,
        "T10-08": (cos(pi/3),cos(5*pi/3))==(F(1,2),F(1,2)),
        "T10-09": all(sin(2*x)==0 for x in (0,pi/2)),
        "T10-10": all(sin(x)*(2*cos(x)-1)==0 for x in (0,pi/3,pi,5*pi/3)),
    }
    geometry = {
        "F11-01": [2*x*x-3 for x in (-2,0)]==[5,-3],
        "F11-02": all(x*x-1==8 for x in (-3,3)),
        "F11-04": all(y==x*x+1 for x,y in [(2,5),(-1,2)]),
        "F11-10": [2*x-1 for x in (-2,3)]==[-5,5],
        "X12-01": subtract((-2,-2),(1,-4))==(-3,2),
        "X12-02": tuple(F(a+b,2) for a,b in zip((5,-2),(-3,8)))==(1,3),
        "X12-03": tuple(F(a+b,2) for a,b in zip((-4,3),(4,3)))==(0,3),
        "X12-04": F(1+7,2)==4,
        "X12-05": dot((4,-2),(2,4))==0 and dot((4,-2),(4,-2))==dot((2,4),(2,4)),
        "X12-06": subtract((-3,4),(1,2))==tuple(-2*n for n in subtract((3,1),(1,2))),
        "X12-07": (abs(-3)*4,(-3)**2*6)==(12,54),
        "X12-08": (-(2+3),-2+3)==(-5,1),
        "X12-10": subtract((4,-1),(0,-1))==(4,0),
        "P13-01": dot((2,-3),(4,5))==-7,
        "P13-02": dot((3,2),(2,-3))==0,
        "P13-03": dot((6,4),(2,-3))==0,
        "P13-04": sqrt(dot((-5,12),(-5,12)))==13,
        "P13-05": dot((1,0),(1,sqrt(3)))/sqrt(1+3)==cos(pi/3),
        "P13-06": dot((2,1),(-1,1))==-1,
        "P13-07": 3**2+4**2+2*(-2)==21,
        "P13-08": dot((-2,5),(1,0))==-2,
        "P13-09": 5**2+7**2-2*5*7*cos(pi/3)==39,
        "P13-10": dot(subtract((3,6),(1,2)),(4,-2))==0,
        "G14-07": sqrt(3**2+4**2+12**2)==13,
        "G14-08": (9*F(4,12))**2==9 and F(9*4,3)==12,
        "G14-09": sqrt(10**2-6**2)==8,
        "G14-10": 5**2*(18-F(48,3))==50,
        "G14-11": 8*5*3==120,
    }
    statistics = {
        "S15-01": [F(n,20) for n in (5,9,6)]==[F(25,100),F(45,100),F(30,100)],
        "S15-02": 40*F(35,100)==14,
        "S15-03": [n*360//20 for n in (2,4,6,8)]==[36,72,108,144],
        "S15-04": F(dot((8,12,16),(3,5,2)),10)==F("11.6"),
        "S15-05": median([8,3,9,3,5,10,6])==6,
        "S15-06": (median([1,2,2,5,9,12]),mode([1,2,2,5,9,12]))==(3.5,2),
        "S15-07": (F(sum([2,4,4,5,25]),5),median([2,4,4,5,25]),25-2)==(8,4,23),
        "S15-08": F(12*14+8*9,20)==12,
        "S15-09": [sum(lo<=x<lo+5 for x in (9,10,12,15,19,20))
                   for lo in (5,10,15,20)]==[1,2,2,1],
        "S15-10": 5*12-sum((8,10,12,14))==16 and median((8,10,12,14,16))==12,
    }
    return numbers | vectors | order | check_polynomials() | check_equations() | trig | geometry | statistics

