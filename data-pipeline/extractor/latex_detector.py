"""Detect and preserve LaTeX markers in extracted text ($...$, \\[...\\], \\begin{...})."""
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

INLINE_DOLLAR = re.compile(r"\$([^$]+)\$")
DISPLAY_BRACKET = re.compile(r"\\\[([^\]]+)\\\]")
ENVIRONMENTS = re.compile(r"\\begin\{([a-z*]+)\}(.*?)\\end\{\1\}", re.S)

LATEX_COMMANDS = re.compile(r"\\(?:frac|sqrt|left|right|cdot|times|leq|geq|neq|"
                             r"pi|infty|mathbb|vec|hat|overline|sum|prod|int|to|in)")


def detect_latex(text: str) -> dict:
    """Report which LaTeX constructs are present in a text block."""
    inline = INLINE_DOLLAR.findall(text)
    display = DISPLAY_BRACKET.findall(text)
    envs = [m.group(1) for m in ENVIRONMENTS.finditer(text)]
    bare_cmds = LATEX_COMMANDS.findall(text)
    return {
        "inline_math": len(inline),
        "display_math": len(display),
        "environments": envs,
        "bare_commands": len(bare_cmds),
        "has_any_latex": bool(inline or display or envs or bare_cmds),
        "inline_samples": inline[:5],
    }


def preserve_latex_blocks(text: str) -> list:
    """Extract LaTeX content blocks with their raw delimiters intact."""
    blocks = []
    for m in INLINE_DOLLAR.finditer(text):
        blocks.append({"type": "inline", "latex": m.group(1), "raw": m.group(0)})
    for m in DISPLAY_BRACKET.finditer(text):
        blocks.append({"type": "display", "latex": m.group(1), "raw": m.group(0)})
    for m in ENVIRONMENTS.finditer(text):
        blocks.append({"type": "environment", "env": m.group(1),
                       "latex": m.group(2), "raw": m.group(0)})
    return blocks
