"""
SymPy parseability checker.

Per AUDIT.md 3A: the >=90% gate applies to algebraic/symbolic criteria and
chapters; pure geometry/proof criteria are NOT_APPLICABLE with explicit
narrative guidance. A failed parse or undecidable check is INCONCLUSIVE —
never treated as wrong.
"""
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import sympy
from sympy.parsing.latex import parse_latex

# symbols we allow implicitly in TC exercises
ALLOWED_SYMBOLS = {s.name for s in [
    sympy.Symbol(x) for x in
    "x y z t a b c n m k p q u v s d e f".split()
]}

GEOMETRY_MARKERS = re.compile(
    r"(?i)(triangle|droite \(|cercle|cercle de|médiatrice|bissectrice|"
    r"parallèl|perpendicul|angle|aigu|obtus|rectangle en|sommet|"
    r"plan \(|espace|solide|pyramide|cône|sphère|cylindre|pavé)")
PROOF_MARKERS = re.compile(r"(?i)(démontrer que|montrer que|prouver que|démonstration)")

MATH_EXTRACT = re.compile(r"\$([^$]+)\$")
# Also catch plain LaTeX-like expressions without delimiters (PDF extraction artifact)
PLAIN_LATEX = re.compile(
    r"(?<!\w)([A-Za-z]*\s*[\^_]\s*\{[^}]+\}[^.;,\n]{0,80}|"
    r"\\frac\{[^}]+\}\{[^}]+\}|"
    r"\\sqrt\{[^}]+\}|"
    r"\d+(?:[,\.]\d+)?\s*[=<>]\s*[^.;,\n]{3,80}|"
    r"[a-z]\s*[=<>]\s*[^.;,\n]{2,60})"
)


def extract_math_blocks(text: str) -> list:
    """Extract LaTeX math from $...$ delimiters first, then plain-text LaTeX patterns."""
    if not text:
        return []
    # Prefer delimited
    delimited = MATH_EXTRACT.findall(text or "")
    if delimited:
        return delimited
    # Fallback: plain LaTeX-like expressions from PDF text
    plain = PLAIN_LATEX.findall(text or "")
    # Filter: must contain at least one math operator or command
    math_re = re.compile(r"[=<>^_\\+\-*/]|\\[a-z]|\d")
    return [p.strip() for p in plain if math_re.search(p) and len(p.strip()) >= 3]


def classify_exercise(exercise: dict) -> str:
    """SYMBOLIC | NARRATIVE applicability for an exercise."""
    explicit = exercise.get("math_applicability")
    if explicit in {"SYMBOLIC", "NARRATIVE"}:
        return explicit
    st = (exercise.get("statement_latex") or "") + (exercise.get("solution_latex") or "")
    if GEOMETRY_MARKERS.search(st) and not re.search(r"(?i)calculer|résoudre", st):
        return "NARRATIVE"
    if PROOF_MARKERS.search(exercise.get("statement_latex") or ""):
        return "NARRATIVE"
    return "SYMBOLIC"


ORDER_OPERATORS = {
    "=": sympy.Eq, "<": sympy.Lt, ">": sympy.Gt, "<=": sympy.Le, ">=": sympy.Ge,
    r"\leq": sympy.Le, r"\geq": sympy.Ge,
}
ORDER_SPLIT = re.compile(r"(<=|>=|\\leq(?![a-z])|\\geq(?![a-z])|<|>|=)")


def parse_tuple(latex_expr):
    math = latex_expr.strip()
    if not (math.startswith("(") and math.endswith(")")):
        return None
    depth = 0
    parts = []
    start = 1
    for index, char in enumerate(math[1:-1], 1):
        if char in "([{":
            depth += 1
        elif char in ")]}":
            depth -= 1
            if depth < 0:
                return None
        elif char == "," and depth == 0:
            parts.append(math[start:index])
            start = index + 1
    if not parts or depth != 0 or len(parts) > 7:
        return None
    parts.append(math[start:-1])
    if any(not part.strip() for part in parts):
        return None
    return sympy.Tuple(*(parse_latex(part.strip(), strict=True) for part in parts))


def parse_math(latex_expr):
    if "," in latex_expr:
        parsed_tuple = parse_tuple(latex_expr)
        if parsed_tuple is not None:
            return parsed_tuple
        sides = latex_expr.split("=")
        if len(sides) == 2:
            left, right = (parse_tuple(side) for side in sides)
            if left is not None and right is not None and len(left) == len(right):
                return sympy.Eq(left, right, evaluate=False)
            if right is not None and re.fullmatch(r"[A-Za-z]", sides[0].strip()):
                return sympy.Eq(sympy.Symbol(sides[0].strip()), right, evaluate=False)
            if left is not None and re.fullmatch(r"[A-Za-z]", sides[1].strip()):
                return sympy.Eq(left, sympy.Symbol(sides[1].strip()), evaluate=False)
    try:
        return parse_latex(latex_expr, strict=True)
    except Exception as original_error:
        parts = ORDER_SPLIT.split(latex_expr)
        if len(parts) < 5 or len(parts) > 17 or any(not part.strip() for part in parts):
            raise original_error
        # The strict parser accepts single relations but not chains. Verify
        # every operand and link separately without deleting any inequality.
        expressions = [parse_latex(part.strip(), strict=True) for part in parts[::2]]
        return sympy.And(*(ORDER_OPERATORS[operator](left, right, evaluate=False)
                          for left, operator, right in
                          zip(expressions[:-1], parts[1::2], expressions[1:], strict=True)))


def try_parse(latex_expr: str) -> dict:
    """Try parsing one LaTeX expression with SymPy. Never raises."""
    latex_expr = (latex_expr or "").strip()
    if not latex_expr or len(latex_expr) > 2000:
        return {"outcome": "INCONCLUSIVE", "reason": "empty_or_oversized"}
    try:
        expr = parse_math(latex_expr)
        # force evaluation to surface structural issues
        _ = expr.free_symbols
        return {"outcome": "PARSEABLE", "expr": str(expr)[:200]}
    except Exception as e:
        msg = str(e)[:150]
        if "I don't understand" in msg or "Syntax" in msg or "parse" in msg.lower():
            return {"outcome": "PARSE_ERROR", "reason": msg}
        return {"outcome": "INCONCLUSIVE", "reason": msg}


def check_exercise(exercise: dict) -> dict:
    """
    Full check for one exercise:
      applicability (SYMBOLIC/NARRATIVE), parse of solution math blocks,
      sympy_parseable flag for the schema.
    """
    applicability = classify_exercise(exercise)
    if applicability == "NARRATIVE":
        return {
            "record_id": exercise.get("record_id"),
            "applicability": "NOT_APPLICABLE",
            "reason": "geometry/proof content — narrative rubric guidance required",
            "sympy_parseable": None,
        }

    blocks = extract_math_blocks(exercise.get("solution_latex") or "")
    if not blocks:
        # no inline math recovered from PDF text — that itself is a finding
        return {
            "record_id": exercise.get("record_id"),
            "applicability": "SYMBOLIC",
            "blocks_checked": 0,
            "parseable": 0,
            "outcome": "INCONCLUSIVE",
            "reason": "no math blocks recovered from solution text",
            "sympy_parseable": False,
        }

    results = [try_parse(b) for b in blocks]
    parseable = sum(1 for r in results if r["outcome"] == "PARSEABLE")
    return {
        "record_id": exercise.get("record_id"),
        "applicability": "SYMBOLIC",
        "blocks_checked": len(results),
        "parseable": parseable,
        "parse_rate": round(100 * parseable / len(results), 1),
        "outcome": "PARSEABLE" if parseable == len(results) else
                   ("PARTIAL" if parseable > 0 else "PARSE_ERROR"),
        "sympy_parseable": parseable == len(results),
    }


def check_collection(exercises: list) -> dict:
    """Run over all exercises; return per-chapter parse rates + gate verdict.
    Per AUDIT 3A: gate applies to algebraic exercises that HAVE solutions.
    Exercises with needs_solution=True are excluded (no solution to parse)."""
    per_chapter = {}
    results = []
    for ex in exercises:
        # skip exercises without solutions — gate cannot apply
        if ex.get("needs_solution") or not ex.get("solution_latex"):
            continue
        r = check_exercise(ex)
        r["chapter_ids"] = ex.get("chapter_ids") or []
        results.append(r)
        for cid in r["chapter_ids"]:
            per_chapter.setdefault(cid, {"symbolic": 0, "symbolic_ok": 0,
                                         "not_applicable": 0})
            bucket = per_chapter[cid]
            if r["applicability"] == "NOT_APPLICABLE":
                bucket["not_applicable"] += 1
            else:
                bucket["symbolic"] += 1
                if r.get("sympy_parseable"):
                    bucket["symbolic_ok"] += 1

    chapter_rates = {}
    gate_pass = any(bucket["symbolic"] for bucket in per_chapter.values())
    for cid, bucket in sorted(per_chapter.items()):
        if not bucket["symbolic"]:
            chapter_rates[cid] = {**bucket, "gate": "NO_SYMBOLIC_CONTENT"}
            continue
        rate = 100 * bucket["symbolic_ok"] / bucket["symbolic"]
        chapter_rates[cid] = {
            **bucket,
            "rate_pct": round(rate, 1),
            "gate": "PASS" if rate >= 90 else "FAIL",
        }
        gate_pass = gate_pass and rate >= 90

    return {"per_chapter": chapter_rates, "gate_pass": gate_pass,
            "total": len(results)}

