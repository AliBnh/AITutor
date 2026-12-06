"""Bounded arithmetic grammar for learner evidence, with no Python evaluation."""
import ast
import re
from fractions import Fraction

from sympy import Rational

from pipeline import PIPELINE  # noqa: F401
from typed_math_rules import multiply

_FRACTION = re.compile(r"\\(?:d?frac)\{(-?\d{1,10})\}\{([1-9]\d{0,9})\}")
_EXPRESSION = re.compile(r"[0-9x+*/(). \-^]{1,160}", re.ASCII)


def _bounded(poly):
    if len(poly) > 16 or any(n.numerator.bit_length() > 96 or n.denominator.bit_length() > 96 for n in poly):
        raise ValueError("expression outside exact arithmetic bounds")
    while len(poly) > 1 and not poly[-1]:
        poly.pop()
    return poly


def _terms(node):
    if isinstance(node, ast.Constant) and type(node.value) is int and abs(node.value) < 10**12:
        return [Fraction(node.value)]
    if isinstance(node, ast.Name) and node.id == "x":
        return [Fraction(0), Fraction(1)]
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        sign = -1 if isinstance(node.op, ast.USub) else 1
        return [sign * value for value in _terms(node.operand)]
    if not isinstance(node, ast.BinOp):
        raise ValueError("unsupported expression")
    left, right = _terms(node.left), _terms(node.right)
    if isinstance(node.op, (ast.Add, ast.Sub)):
        sign = -1 if isinstance(node.op, ast.Sub) else 1
        result = [Fraction(0)] * max(len(left), len(right))
        for i, term in enumerate(left):
            result[i] += term
        for i, term in enumerate(right):
            result[i] += sign * term
        return _bounded(result)
    if isinstance(node.op, ast.Mult):
        return _bounded(multiply(left, right))
    if isinstance(node.op, ast.Div) and len(right) == 1:
        return _bounded([value / right[0] for value in left])
    if isinstance(node.op, ast.Pow) and len(right) == 1 and right[0].denominator == 1 and 0 <= right[0] <= 8:
        if not any(left) and not right[0]:
            raise ValueError("ambiguous zero power")
        product = [Fraction(1)]
        for _ in range(right[0].numerator):
            product = _bounded(multiply(product, left))
        return product
    raise ValueError("unsupported operation")


def coefficients(value):
    if not isinstance(value, str):
        raise ValueError("expected written expression")
    value = _FRACTION.sub(r"(\1/\2)", value)
    value = (value.replace(r"\cdot", "*").replace(r"\times", "*").replace("×", "*")
             .replace("−", "-").replace("÷", "/").replace("²", "^2").replace("³", "^3")
             .replace("^", "**"))
    value = re.sub(r"(?<=[0-9)])(?=x|\()", "*", value)
    value = re.sub(r"(?<=x)(?=\()", "*", value)
    if not _EXPRESSION.fullmatch(value):
        raise ValueError("unsupported notation")
    try:
        parsed = ast.parse(value, mode="eval")
    except SyntaxError as exc:
        raise ValueError("unsupported notation") from exc
    if sum(1 for _ in ast.walk(parsed)) > 65:
        raise ValueError("expression too complex")
    return _bounded(_terms(parsed.body))


def exact_rational(value):
    terms = coefficients(value)
    if len(terms) != 1:
        raise ValueError("expected a constant")
    term = terms[0]
    return Rational(term.numerator, term.denominator)


def verified_chain(value, evaluate):
    """Check every expression on an equality line before using its conclusion."""
    if not isinstance(value, str) or len(value) > 1000:
        raise ValueError("expected a bounded written equality")
    expressions = value.split("=")
    if len(expressions) > 6:
        raise ValueError("too many transformations on one line")
    first = evaluate(expressions[0].strip())
    for expression in expressions[1:]:
        if evaluate(expression.strip()) != first:
            raise ValueError("an equality in the calculation does not hold")
    return first
