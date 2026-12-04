"""
Rule-based difficulty tagging — calibrated on ch7 (Les polynômes) ground truth.

Key calibration decisions (2026-12-01):
  - "montrer que" is routine TC vocabulary -> INTERMEDIATE
  - Only "démontrer"/formal proofs or early parametric signals -> ADVANCED
  - ADVANCED patterns run only on the first 500 chars: PDF bleed-through from
    later exercises in the same sheet must not corrupt earlier exercises.
  - Unicode Greek letters (α β γ) match literally and also as 'alpha'/'beta'.
  - Multi-part sub-question count handles INTERMEDIATE->ADVANCED promotion.
"""
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from schema import DifficultyLevel

FOUNDATIONAL_PAT = re.compile(
    r"\b(donner|définir|citer|rappeler|écrire)\b"
    r"|parmi (les|ces)|déterminer le degré|lequel (est|sont)",
    re.I)

INTERMEDIATE_PAT = re.compile(
    r"\b(résoudre|factoriser|développer|réduire|calculer|simplifier|déterminer)\b"
    r"|quotient|reste|division euclidienne|racine du? polyn"
    r"|montrer que|en déduire|vérifier que",
    re.I)

# Only check in the first 500 chars to avoid PDF bleed
ADVANCED_PAT_EARLY = re.compile(
    r"\b(démontrer|démonstration|prouver)\b"
    r"|soit n un entier|racine double"
    r"|tel que le polyn|en fonction du paramètre"
    r"|[αβγ\uf061\uf062\uf063]|alpha.*beta|ses racines .{0,20}et"
    r"|On note.*ses racines|ses racines.*et",
    re.I)

SUBQUESTION_SPLIT = re.compile(r"(?m)^\s*\d+[\.\)]|^\s*[a-e]\)")


def tag_difficulty(statement_latex: str, source_category: str = "",
                   step_estimate: int = 1) -> DifficultyLevel:
    cat = (source_category or "").lower()
    if cat in ("devoir_or_exam", "test_paper", "test_correction"):
        return DifficultyLevel.EXAM_CHALLENGE

    text = statement_latex or ""
    # First 150 chars: the actual exercise statement before any bleed-through.
    # PDF-extracted exercises carry trailing text from subsequent exercises.
    head = text[:150]

    n_subq = len(SUBQUESTION_SPLIT.findall(text))
    has_advanced = bool(ADVANCED_PAT_EARLY.search(head))
    has_intermediate = bool(INTERMEDIATE_PAT.search(text))
    has_foundational = bool(FOUNDATIONAL_PAT.search(text))

    if has_advanced:
        return DifficultyLevel.ADVANCED
    if has_intermediate and n_subq >= 4:
        return DifficultyLevel.ADVANCED
    if has_intermediate or n_subq >= 2 or step_estimate >= 2:
        return DifficultyLevel.INTERMEDIATE
    if has_foundational:
        return DifficultyLevel.FOUNDATIONAL
    return DifficultyLevel.FOUNDATIONAL
