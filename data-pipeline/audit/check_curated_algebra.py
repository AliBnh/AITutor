"""Independent exact-math checks for selected original Chapter 7 and 8 answers."""
from sympy import (
    Abs, Eq, FiniteSet, Interval, Poly, Rational, S, Symbol, expand, linsolve,
    solve_univariate_inequality, solveset,
)

x = Symbol("x", real=True)


def check_polynomials():
    a, b = Symbol("a", real=True), Symbol("b", real=True)
    p = x**3 + 2*x**2 - x + 4
    q, r = divmod(Poly(p, x), Poly(x**2 + 1, x))
    return {
        "L07-01": (Poly(x**4 - 3*x + 2, x).degree() == 4
                   and Poly(5, x).degree() == 0 and (x**-1 + 1).is_polynomial(x) is False),
        "L07-02": expand((x - 2)*(x + 3)) == x*x + x - 6
                    and ((x - 2)*(x + 3)).subs(x, -1) == -6,
        "L07-03": (solveset(a - 2, a, S.Reals) == FiniteSet(2)
                    and Poly(((a - 2)*x**3 + (a + 1)*x*x - x + 4).subs(a, 2), x).degree() == 2),
        "L07-04": expand((x + 2)*(x + 3)) == x*x + 5*x + 6,
        "L07-05": Poly(x**3 - 2*x + 7, x).rem(Poly(x - 2, x)).as_expr() == 11,
        "L07-06": q.as_expr() == x + 2 and r.as_expr() == -2*x + 2,
        "L07-07": (solveset((x*x + a*x - 6).subs(x, 3), a, S.Reals) == FiniteSet(-1)
                    and expand((x - 3)*(x + 2)) == x*x - x - 6),
        "L07-08": Poly((x - 1)**2*(2*x + 6), x).sqf_list()
                    == (2, [(Poly(x + 3, x), 1), (Poly(x - 1, x), 2)]),
        "L07-09": ((x - 4)**2).subs(x, 4) != (x*x + 16).subs(x, 4)
                    and expand((x - 4)**2) == x*x - 8*x + 16,
        "L07-10": linsolve([b + a - 2, a - b - 4], (a, b)) == FiniteSet((3, -1)),
    }


def check_equations():
    y = Symbol("y", real=True)
    domain = S.Reals - FiniteSet(2)
    return {
        "E08-01": solveset(4*(x - 2) - (2*x + 6), x, S.Reals) == FiniteSet(7),
        "E08-02": solveset(0*x - 3, x, S.Reals) == S.EmptySet
                   and solveset((3 - 2)*x - (3 + 1), x, S.Reals) == FiniteSet(4),
        "E08-03": solveset((x*x - 4)/(x - 2) - 4, x, domain) == S.EmptySet,
        "E08-04": solveset((2*x + 1)*(x - 3), x, S.Reals) == FiniteSet(-Rational(1, 2), 3),
        "E08-05": solve_univariate_inequality(3 - 2*x <= 9, x, relational=False)
                   == Interval(-3, S.Infinity),
        "E08-06": solve_univariate_inequality((x + 1)/(x - 2) <= 0, x, relational=False)
                   == Interval.Ropen(-1, 2),
        "E08-07": solve_univariate_inequality(Abs(2*x - 1) <= 5, x, relational=False)
                   == Interval(-2, 3),
        "E08-08": linsolve([x + 2*y - 7, 3*x - 2*y - 1], (x, y))
                   == FiniteSet((2, Rational(5, 2))),
        "E08-09": (linsolve([2*x - y - 4, 4*x - 2*y - 8], (y, x))
                    == FiniteSet((2*x - 4, x))
                    and linsolve([2*x - y - 4, 4*x - 2*y - 9], (x, y)) == S.EmptySet),
        "E08-10": linsolve([x + y - 11, 6*x + 9*y - 81], (x, y)) == FiniteSet((6, 5)),
    }


def main():
    results = check_polynomials() | check_equations()
    for identifier, passed in results.items():
        print(f"{identifier} {'PASS' if passed else 'FAIL'}")
    return int(not all(results.values()))


if __name__ == "__main__":
    raise SystemExit(main())
