"""Tags in_program=True/False per skill and per exercise text (§0.5)."""
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# Out-of-program markers for TC Sciences BIOF (post-MVP content)
OOP_PATTERNS = [
    re.compile(r"(?i)l['’]?\s*h[ôo]pital"),
    re.compile(r"(?i)\bint[ée]grale?\b"),
    re.compile(r"(?i)\bd[ée]riv[ée]e?s?\b"),
    re.compile(r"(?i)\blimites?\b"),
    re.compile(r"(?i)\bcontinuit[ée]\b"),
    re.compile(r"(?i)\\lim\b"),
    re.compile(r"(?i)\\int\b"),
    re.compile(r"(?i)\\frac\{d"),
    re.compile(r"(?i)\bprimitiv\w*\b"),
    re.compile(r"(?i)suites?\s*num[ée]riques?"),
    re.compile(r"(?i)logarithme\s*n[ée]p[ée]rien"),
    re.compile(r"(?i)fonction\s*exponentielle"),
    re.compile(r"(?i)nombre\s*complexe"),
    re.compile(r"(?i)matrices?"),
]


def is_in_program(text: str) -> bool:
    """False if any out-of-program marker is present."""
    return not any(p.search(text) for p in OOP_PATTERNS)
