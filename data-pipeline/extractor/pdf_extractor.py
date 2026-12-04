"""PDF extractor: per-page text, math markers, classification, exercise/solution boundaries."""
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import fitz  # PyMuPDF

SOLUTION_MARKER = re.compile(r"(?im)^\s*(?:Solution|Corrigé|Correction|Réponse)\s*[\:\.\n]")
EXERCISE_KW = re.compile(r"(?i)exercice|problème|activité|application|calculer|montrer|démontrer|déterminer|résoudre")
DEFINITION_KW = re.compile(r"(?i)définition|théorème|propriété|corollaire|lemme|proposition")
DEVOIR_KW = re.compile(r"(?i)devoir|contrôle|évaluation|examen")
BAREME_KW = re.compile(r"(?i)barème|points?|note|score|/\s*\d+")
MATH_TEXT = re.compile(r"[\+\-\=\^\(\)\[\]]|\\frac|\\sqrt|dx|dy")
LATEX_MARKERS = re.compile(r"\\[a-z]+\{")
ARABIC = re.compile(r"[\u0600-\u06FF]")
FRENCH = re.compile(r"(?i)\b(les|des|une|dans|pour|avec|qui|que|est)\b")


def classify_page(text: str, image_count: int) -> dict:
    char_count = len(text)
    text_lower = text.lower()
    return {
        "char_count": char_count,
        "image_count": image_count,
        "is_scanned": char_count < 50 and image_count > 0,
        "has_math_text": bool(MATH_TEXT.search(text)),
        "has_latex_markers": bool(LATEX_MARKERS.search(text)),
        "has_arabic": bool(ARABIC.search(text)),
        "has_french": bool(FRENCH.search(text)),
        "is_exercise_page": bool(EXERCISE_KW.search(text)),
        "is_solution_page": bool(SOLUTION_MARKER.search(text)),
        "is_definition_page": bool(DEFINITION_KW.search(text)),
        "is_devoir_page": bool(DEVOIR_KW.search(text)),
        "has_bareme": bool(BAREME_KW.search(text_lower)),
    }


def extract_pdf(pdf_path) -> dict:
    """Full per-page analysis of one PDF. Returns pages + document classification."""
    # PyMuPDF can return partial page text after recovering a corrupted
    # graphic or stream. Treat its diagnostics as missing fidelity evidence.
    fitz.TOOLS.mupdf_warnings(reset=True)
    pages = []
    with fitz.open(str(pdf_path)) as doc:
        for i, page in enumerate(doc):
            text = page.get_text()
            img_count = len(page.get_images())
            classif = classify_page(text, img_count)
            math_markers = re.findall(r"[A-Za-z]+\([^)]{1,40}\)|[A-Za-z]+\^[\d\{]|\\[a-z]+", text)[:10]
            pages.append({"page": i + 1, "text": text, "classification": classif,
                          "math_markers": math_markers})
    diagnostics = fitz.TOOLS.mupdf_warnings(reset=True).splitlines()

    all_text = " ".join(p["text"] for p in pages)
    total_chars = sum(p["classification"]["char_count"] for p in pages)
    scanned = sum(1 for p in pages if p["classification"]["is_scanned"])

    has_ex = any(p["classification"]["is_exercise_page"] for p in pages)
    has_sol = any(p["classification"]["is_solution_page"] for p in pages)
    has_def = any(p["classification"]["is_definition_page"] for p in pages)
    has_devoir = any(p["classification"]["is_devoir_page"] for p in pages)

    if has_devoir and not has_def:
        category = "devoir_or_exam"
    elif has_sol and has_ex:
        category = "corrected_exercises"
    elif has_ex and not has_sol:
        category = "uncorrected_exercises"
    elif has_def:
        category = "course_content"
    else:
        category = "unclassified"

    return {
        "pages": pages,
        "pdf_diagnostics": list(dict.fromkeys(line for line in diagnostics if line))[:20],
        "total_chars": total_chars,
        "scanned_pages": scanned,
        "needs_ocr": scanned == len(pages) and len(pages) > 0,
        "language": ("ar-fr" if ARABIC.search(all_text) and FRENCH.search(all_text)
                     else "ar" if ARABIC.search(all_text) else "fr"),
        "inferred_category": category,
        "has_bareme": any(p["classification"]["has_bareme"] for p in pages),
    }


def split_exercise_solution(pages: list) -> dict:
    """Split page text into statement/solution blocks using explicit markers."""
    statements, solutions = [], []
    for p in pages:
        text, page_no = p["text"], p["page"]
        parts = SOLUTION_MARKER.split(text, maxsplit=1)
        if len(parts) == 2 and parts[1].strip():
            if parts[0].strip():
                statements.append({"page": page_no, "text": parts[0].strip(),
                                   "source": "before_marker"})
            solutions.append({"page": page_no, "text": parts[1].strip(),
                               "source": "after_marker"})
        elif p["classification"]["is_exercise_page"] and not p["classification"]["is_solution_page"]:
            statements.append({"page": page_no, "text": text.strip(),
                               "source": "exercise_only_page"})
        elif p["classification"]["is_solution_page"] and not p["classification"]["is_exercise_page"]:
            solutions.append({"page": page_no, "text": text.strip(),
                              "source": "solution_only_page"})
    return {"statements": statements, "solutions": solutions,
            "boundary": "explicit_marker" if solutions else "page_level_only"}


def split_individual_exercises(pages: list) -> list:
    """Split at numbered headings and retain continuation pages in order."""
    exercises = []
    current = None
    heading = re.compile(r"(?im)^[^\S\n]*exercice[^\S\n]*(\d+)\b")
    for page in pages:
        if page["classification"].get("is_scanned"):
            if current is not None:
                current["incomplete"] = True
            continue
        text, number = page["text"], page["page"]
        start = 0
        for match in heading.finditer(text):
            if current is not None:
                if match.start() > start:
                    current["parts"].append(text[start:match.start()])
                    if current["pages"][-1] != number:
                        current["pages"].append(number)
                exercises.append(current)
            current = {"exercise_no": int(match[1]), "pages": [number],
                       "parts": [], "incomplete": False}
            start = match.start()
        if current is not None and text[start:].strip():
            current["parts"].append(text[start:])
            if current["pages"][-1] != number:
                current["pages"].append(number)
    if current is not None:
        exercises.append(current)
    for exercise in exercises:
        exercise["statement_text"] = "\n".join(exercise.pop("parts")).strip()
    return exercises
