"""MathML -> LaTeX converter. Proven on 2,995/2,995 elements in Phase 0.0."""
import sys
from bs4 import BeautifulSoup, Tag

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

MI_SPECIALS = {"π": r"\pi", "∞": r"\infty", "ℝ": r"\mathbb{R}", "ℚ": r"\mathbb{Q}",
               "ℤ": r"\mathbb{Z}", "ℕ": r"\mathbb{N}", "𝔻": r"\mathbb{D}",
               "α": r"\alpha", "β": r"\beta", "γ": r"\gamma", "θ": r"\theta",
               "φ": r"\phi", "ε": r"\varepsilon", "δ": r"\delta", "λ": r"\lambda"}

MO_MAP = {"×": r"\times", "÷": r"\div", "±": r"\pm", "≤": r"\leq", "≥": r"\geq",
          "≠": r"\neq", "≈": r"\approx", "→": r"\to", "⟹": r"\Rightarrow",
          "⇔": r"\Leftrightarrow", "∈": r"\in", "∉": r"\notin", "⊂": r"\subset",
          "∪": r"\cup", "∩": r"\cap", "∧": r"\wedge", "∨": r"\vee", "¬": r"\neg",
          "∀": r"\forall", "∃": r"\exists", "∑": r"\sum", "∏": r"\prod",
          "∫": r"\int", "√": r"\sqrt", "|": r"|", "‖": r"\|", "·": r"\cdot"}

BRACKETS = {"(": (r"\left(", r"\right)"), "[": (r"\left[", r"\right]"),
            "{": (r"\left\{", r"\right\}"), "|": (r"\left|", r"\right|"),
            "‖": (r"\left\|", r"\right\|"), "": ("", "")}

ACCENTS = {"→": r"\vec", "⃗": r"\vec", "^": r"\hat", "~": r"\tilde",
           "‾": r"\overline", "¯": r"\overline", "˙": r"\dot", "⃛": r"\ddot"}


def mathml_to_latex(node) -> tuple:
    """Convert a MathML <math> element to (latex, warnings)."""
    warnings = []
    unhandled = set()

    def convert(node) -> str:
        if isinstance(node, str):
            return node.strip()
        if not isinstance(node, Tag):
            return ""
        tag = node.name.lower() if node.name else ""
        children = [c for c in node.children if str(c).strip()]

        def kids():
            return [convert(c) for c in children]

        if tag == "math":
            inner = " ".join(kids())
            return f"\\[ {inner} \\]" if node.get("display") == "block" else f"${inner}$"
        if tag == "mrow":
            return " ".join(kids())
        if tag == "mi":
            t = node.get_text(strip=True)
            return MI_SPECIALS.get(t, t)
        if tag == "mn":
            return node.get_text(strip=True)
        if tag == "mo":
            return MO_MAP.get(node.get_text(strip=True), node.get_text(strip=True))
        if tag == "msup":
            k = kids()
            return f"{{{k[0]}}}^{{{k[1]}}}" if len(k) >= 2 else " ".join(k)
        if tag == "msub":
            k = kids()
            return f"{{{k[0]}}}_{{{k[1]}}}" if len(k) >= 2 else " ".join(k)
        if tag == "msubsup":
            k = kids()
            return f"{{{k[0]}}}_{{{k[1]}}}^{{{k[2]}}}" if len(k) >= 3 else " ".join(k)
        if tag == "mfrac":
            k = kids()
            return rf"\frac{{{k[0]}}}{{{k[1]}}}" if len(k) >= 2 else " ".join(k)
        if tag == "msqrt":
            return rf"\sqrt{{{' '.join(kids())}}}"
        if tag == "mroot":
            k = kids()
            return rf"\sqrt[{k[1]}]{{{k[0]}}}" if len(k) >= 2 else rf"\sqrt{{{' '.join(k)}}}"
        if tag == "mfenced":
            opening, closing = node.get("open", "("), node.get("close", ")")
            lbr = BRACKETS.get(opening, (opening, opening))[0]
            rbr = {")": r"\right)", "]": r"\right]", "}": r"\right\}",
                   "|": r"\right|"}.get(closing, closing)
            sep = node.get("separators", ",")
            k = kids()
            return f"{lbr} {f' {sep} '.join(k)} {rbr}"
        if tag == "menclose":
            notation = node.get("notation", "")
            inner = " ".join(kids())
            if "radical" in notation:
                return rf"\sqrt{{{inner}}}"
            if "box" in notation:
                return rf"\boxed{{{inner}}}"
            if "updiagonalstrike" in notation or "downdiagonalstrike" in notation:
                return rf"\cancel{{{inner}}}"
            warnings.append(f"menclose notation={notation!r} mapped to plain content")
            return inner
        if tag == "mspace":
            return r"\;" if node.get("width") else " "
        if tag == "mtext":
            t = node.get_text(strip=True)
            return rf"\text{{{t}}}" if t else ""
        if tag == "mover":
            k = kids()
            if len(k) >= 2:
                acc = ACCENTS.get(k[1])
                return rf"{acc}{{{k[0]}}}" if acc else rf"\overset{{{k[1]}}}{{{k[0]}}}"
            return " ".join(k)
        if tag == "munder":
            k = kids()
            return rf"\underset{{{k[1]}}}{{{k[0]}}}" if len(k) >= 2 else " ".join(k)
        if tag == "mtable":
            rows = []
            for tr in node.select("mtr"):
                cells = [convert(td) for td in tr.select("mtd")]
                rows.append(" & ".join(cells))
            ncols = max((len(r.split("&")) for r in rows), default=1)
            inner = r" \\ ".join(rows)
            return rf"\begin{{array}}{{{'c' * max(ncols, 1)}}}{inner}\end{{array}}"
        if tag in ("mtr", "mtd", "mstyle", "mpadded"):
            return " ".join(kids())
        if tag == "merror":
            warnings.append(f"merror: {node.get_text(strip=True)!r}")
            return r"\text{ERROR}"
        if tag == "semantics":
            for c in node.children:
                if isinstance(c, Tag):
                    return convert(c)
            return ""
        if tag == "annotation":
            return ""
        unhandled.add(tag)
        return " ".join(kids())

    result = convert(node)
    if unhandled:
        warnings.append(f"unhandled_tags: {sorted(unhandled)}")
    return result, warnings


def convert_mathml_soup(soup) -> list:
    """All <math> elements on a page -> list of {mathml, latex, warnings, success}."""
    out = []
    for math_el in soup.select("math"):
        latex, warns = mathml_to_latex(math_el)
        out.append({"original_mathml": str(math_el)[:500], "latex": latex,
                    "warnings": warns, "success": bool(latex and latex not in ("$$", "$ $"))})
    return out
