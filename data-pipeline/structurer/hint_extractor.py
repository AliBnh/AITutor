"""
Extract 3-level hints from worked examples / solution structure.

Per HANDOFF.md 1A: static pre-authored hints first, AI fallback later.
Per workflow 0.0: never invent hints. If a solution's structure does not
support derivation of a level, the exercise is flagged needs_hint_authoring.
"""
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from schema import ScrapedHint, HintType

SOLUTION_STEPS = re.compile(r"(?im)^\s*(?:Étape|Etape|Step|1\)|2\)|3\)|a\)|b\))\s*(.+)$")
DEF_KEYWORDS = re.compile(r"(?i)(définition|théorème|propriété|règle|formule|identité)")
METHOD_KEYWORDS = re.compile(r"(?i)(méthode|on utilise|on applique|posons|d'après le)")
FIRST_OP = re.compile(r"(?im)^\s*(?:On a|Soit|Considérons|Vérifions|Calculons|Puisque)")


def extract_hints(exercise: dict, solution_latex: str) -> dict:
    """
    Attempt to derive hints from the solution text.
    Returns {hints: [...], levels_found: [1,2,3], needs_authoring: [levels]}.
    Extracted hints are marked source=EXTRACTED; anything missing stays
    for Professor authoring (needs_hint_authoring flag upstream).
    """
    hints = []
    levels_found = []

    if solution_latex:
        # Level 1: concept clue — which definition/theorem the solution leans on
        defs = DEF_KEYWORDS.findall(solution_latex)
        if defs:
            # first sentence mentioning a definition/theorem
            m = re.search(r"(?is)(.{0,120}?(?:définition|théorème|propriété|règle)[^.]*\.)",
                          solution_latex)
            if m:
                hints.append(ScrapedHint(
                    step_order=1, hint_type=HintType.CONCEPT_CLUE,
                    content_latex=m.group(1).strip()[:300],
                    source="EXTRACTED").model_dump())
                levels_found.append(1)

        # Level 2: method hint — which method the solution applies
        m = re.search(r"(?is)(.{0,120}?(?:méthode|on utilise|on applique|"
                      r"posons|d'après)[^.]*\.)", solution_latex)
        if m:
            hints.append(ScrapedHint(
                step_order=2, hint_type=HintType.METHOD_HINT,
                content_latex=m.group(1).strip()[:300],
                source="EXTRACTED").model_dump())
            levels_found.append(2)

        # Level 3: first step start — the opening move of the solution
        m = FIRST_OP.search(solution_latex)
        if m:
            snippet = solution_latex[m.start():m.start() + 200].strip()
            hints.append(ScrapedHint(
                step_order=3, hint_type=HintType.FIRST_STEP_START,
                content_latex=snippet,
                source="EXTRACTED").model_dump())
            levels_found.append(3)

    all_levels = {1, 2, 3}
    missing = sorted(all_levels - set(levels_found))
    return {"hints": hints, "levels_found": levels_found,
            "needs_authoring": missing}
