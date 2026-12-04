"""LaTeX canonicalization: {a \\over b} -> \\frac{a}{b}, \\mid x \\mid -> \\left|x\\right|."""
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

OVER_FRACTION = re.compile(r"\{([^{}]+?)\s*\\over\s*([^{}]+?)\}")
MID_ABS = re.compile(r"\\mid\s*(.+?)\s*\\mid")
TRIPLESPACE = re.compile(r"\s{3,}")
EXTRA_BRACES = re.compile(r"\{(\s*)\}")


NBSP = re.compile(r"[\u00a0\u2007\u202f]")


def normalize_latex(latex: str) -> str:
    """Canonical form for a LaTeX math string."""
    if not latex:
        return ""
    # 1. normalize non-breaking spaces first
    latex = NBSP.sub(" ", latex)
    # 2. collapse single-char decorative base braces: {x}^{2} -> x^{2}
    #    (exponent braces like ^{2} are canonical and must be kept)
    latex = re.sub(r"\{([A-Za-z0-9])\}(?=[\^_])", r"\1", latex)
    # 3. {a \over b} -> \frac{a}{b}  (may repeat for nested)
    prev = None
    while prev != latex:
        prev = latex
        latex = OVER_FRACTION.sub(r"\\frac{\1}{\2}", latex)
    # 4. \mid x \mid -> \left|x\right|
    latex = MID_ABS.sub(r"\\left|\1\\right|", latex)
    # 5. canonical spacing
    latex = latex.replace("  ", " ")
    latex = TRIPLESPACE.sub("  ", latex)
    latex = EXTRA_BRACES.sub("", latex)
    return latex.strip()


def strip_delimiters(latex: str) -> str:
    """Remove $...$ / \\[...\\] wrappers, keep the body."""
    if latex.startswith("$") and latex.endswith("$"):
        return latex[1:-1].strip()
    if latex.startswith("\\[") and latex.endswith("\\]"):
        return latex[2:-2].strip()
    return latex
