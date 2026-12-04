"""
Phase 0.0 PDF extraction proof.
Runs on all downloaded PDFs in raw/pdf/**/*.pdf
Produces:
  - pdf_extraction_report.json   per-PDF analysis
  - samples/{sha_prefix}/page_N.json  for key PDFs (polynomes corrected, devoir, lexique)
"""
import hashlib
import json
import re
import sys
from pathlib import Path

import fitz  # PyMuPDF

ROOT = Path(__file__).resolve().parent
RAW_PDF = ROOT / "raw" / "pdf"
SAMPLES = ROOT / "samples"
EVIDENCE = ROOT / "evidence"


def sha256_of_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def classify_page(text: str, image_count: int, char_count: int) -> dict:
    """Classify a PDF page."""
    text_lower = text.lower()
    is_scanned = char_count < 50 and image_count > 0
    has_math_text = bool(re.search(r'[\+\-\=\^\(\)\[\]\/\\]|\\frac|\\sqrt|dx|dy', text))
    has_latex_markers = bool(re.search(r'\\[a-z]+\{', text))
    has_arabic = bool(re.search(r'[\u0600-\u06FF]', text))
    has_french = bool(re.search(r'\b(les|des|une|dans|pour|avec|qui|que|est)\b', text_lower))

    # Detect section types
    is_exercise = bool(re.search(r'exercice|problème|activité|application', text_lower))
    is_solution = bool(re.search(r'solution|corrigé|correction|résolution', text_lower))
    is_definition = bool(re.search(r'définition|théorème|propriété|corollaire|lemme', text_lower))
    is_example = bool(re.search(r'exemple|remarque|observation', text_lower))
    is_summary = bool(re.search(r'résumé|bilan|synthèse|récapitulatif', text_lower))
    is_devoir = bool(re.search(r'devoir|contrôle|évaluation|examen', text_lower))
    is_barème = bool(re.search(r'barème|points?|note|score|/\d+', text_lower))

    return {
        "char_count": char_count,
        "image_count": image_count,
        "is_scanned": is_scanned,
        "has_math_text": has_math_text,
        "has_latex_markers": has_latex_markers,
        "has_arabic": has_arabic,
        "has_french": has_french,
        "is_exercise_page": is_exercise,
        "is_solution_page": is_solution,
        "is_definition_page": is_definition,
        "is_example_page": is_example,
        "is_summary_page": is_summary,
        "is_devoir_page": is_devoir,
        "has_barème": is_barème,
    }


def extract_exercise_solution_pair(pages: list[dict]) -> dict:
    """
    Attempt to identify statement/solution boundaries within pages.
    Returns identified exercise blocks and solution blocks.
    """
    exercise_pages = [p for p in pages if p["classification"]["is_exercise_page"]]
    solution_pages = [p for p in pages if p["classification"]["is_solution_page"]]

    # Look for explicit section markers in text
    statement_blocks = []
    solution_blocks = []

    for p in pages:
        text = p["text"]
        # Split on "Solution" / "Corrigé" / "Correction" markers
        sol_split = re.split(r'(?i)(Solution|Corrigé|Correction)\s*[\:\.\n]', text)
        if len(sol_split) > 1:
            statement_part = sol_split[0].strip()
            solution_part = "".join(sol_split[1:]).strip()
            if len(statement_part) > 20:
                statement_blocks.append({
                    "page": p["page_num"],
                    "text": statement_part[:600],
                    "source": "before_solution_marker",
                })
            if len(solution_part) > 20:
                solution_blocks.append({
                    "page": p["page_num"],
                    "text": solution_part[:600],
                    "source": "after_solution_marker",
                })
        elif p["classification"]["is_exercise_page"] and not p["classification"]["is_solution_page"]:
            statement_blocks.append({
                "page": p["page_num"],
                "text": text[:600],
                "source": "exercise_only_page",
            })
        elif p["classification"]["is_solution_page"] and not p["classification"]["is_exercise_page"]:
            solution_blocks.append({
                "page": p["page_num"],
                "text": text[:600],
                "source": "solution_only_page",
            })

    return {
        "statement_blocks_found": len(statement_blocks),
        "solution_blocks_found": len(solution_blocks),
        "boundary_detection": "explicit_marker" if solution_blocks else "page_level_only",
        "statement_blocks": statement_blocks[:3],
        "solution_blocks": solution_blocks[:3],
    }


def analyze_pdf(pdf_path: Path, source_url: str = "") -> dict:
    """Full analysis of one PDF file."""
    sha = sha256_of_file(pdf_path)
    result = {
        "path": str(pdf_path.relative_to(ROOT)),
        "sha256": sha,
        "source_url": source_url,
        "file_bytes": pdf_path.stat().st_size,
    }

    try:
        doc = fitz.open(str(pdf_path))
        result["pdf_pages"] = len(doc)

        pages = []
        for i, page in enumerate(doc):
            text = page.get_text()
            img_count = len(page.get_images())
            char_count = len(text)
            classif = classify_page(text, img_count, char_count)

            # Extract any LaTeX-like math markers in PDF text
            math_markers = re.findall(r'[A-Za-z]+\([^)]{1,40}\)|[A-Za-z]+\^[\d\{]|\\[a-z]+', text)[:10]

            pages.append({
                "page_num": i + 1,
                "char_count": char_count,
                "image_count": img_count,
                "text": text,
                "text_excerpt": text[:800],
                "math_markers_found": math_markers,
                "classification": classif,
            })

        result["pages"] = pages

        # Document-level stats
        total_chars = sum(p["char_count"] for p in pages)
        scanned_pages = sum(1 for p in pages if p["classification"]["is_scanned"])
        result["total_chars"] = total_chars
        result["scanned_pages"] = scanned_pages
        result["is_fully_scanned"] = scanned_pages == len(pages)
        result["is_partially_scanned"] = 0 < scanned_pages < len(pages)
        result["needs_ocr"] = result["is_fully_scanned"]

        # Language detection
        all_text = " ".join(p["text"] for p in pages)
        result["has_arabic"] = bool(re.search(r'[\u0600-\u06FF]', all_text))
        result["has_french"] = bool(re.search(r'\b(les|des|une|dans|pour)\b', all_text.lower()))
        result["language"] = "ar-fr" if result["has_arabic"] and result["has_french"] else \
                             "ar" if result["has_arabic"] else "fr"

        # Document type classification
        result["has_exercises"] = any(p["classification"]["is_exercise_page"] for p in pages)
        result["has_solutions"] = any(p["classification"]["is_solution_page"] for p in pages)
        result["has_definitions"] = any(p["classification"]["is_definition_page"] for p in pages)
        result["has_barème"] = any(p["classification"]["has_barème"] for p in pages)
        result["has_devoir"] = any(p["classification"]["is_devoir_page"] for p in pages)

        # Infer document category
        if result["has_devoir"]:
            result["inferred_category"] = "devoir_or_exam"
        elif result["has_solutions"] and result["has_exercises"]:
            result["inferred_category"] = "corrected_exercises"
        elif result["has_exercises"] and not result["has_solutions"]:
            result["inferred_category"] = "uncorrected_exercises"
        elif result["has_definitions"]:
            result["inferred_category"] = "course_content"
        else:
            result["inferred_category"] = "unclassified"

        # Exercise/solution pair extraction
        result["exercise_solution_extraction"] = extract_exercise_solution_pair(pages)

        doc.close()

    except Exception as e:
        result["error"] = str(e)

    return result


def find_source_url_for_pdf(sha: str) -> str:
    """Look up the source URL for a PDF from evidence meta files."""
    for jf in EVIDENCE.glob("*.json"):
        try:
            m = json.loads(jf.read_text(encoding="utf-8"))
            if m.get("sha256") == sha:
                return m.get("resolved_url") or m.get("requested_url", "")
        except:
            pass
    return ""


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    # Find all downloaded PDFs
    pdf_files = list(RAW_PDF.rglob("*.pdf"))
    print(f"Found {len(pdf_files)} PDF files to analyze")

    if not pdf_files:
        print("No PDFs found yet. Run probe_batch.py pdfs first.")
        return

    all_reports = []
    key_pdfs = []  # PDFs to save detailed page samples for

    for pdf_path in sorted(pdf_files):
        sha = pdf_path.stem
        source_url = find_source_url_for_pdf(sha)
        print(f"\nAnalyzing {pdf_path.name[:20]} ({pdf_path.stat().st_size//1024}KB) | {source_url[-50:]}")

        report = analyze_pdf(pdf_path, source_url)
        all_reports.append(report)

        pages = report.get("pages", [])
        print(f"  Pages: {report.get('pdf_pages')} | Chars: {report.get('total_chars')} | "
              f"Scanned: {report.get('scanned_pages')} | Lang: {report.get('language')} | "
              f"Category: {report.get('inferred_category')} | needs_ocr: {report.get('needs_ocr')}")

        ex_sol = report.get("exercise_solution_extraction", {})
        if ex_sol.get("statement_blocks_found") or ex_sol.get("solution_blocks_found"):
            print(f"  Exercise/Solution: statements={ex_sol['statement_blocks_found']} solutions={ex_sol['solution_blocks_found']} boundary={ex_sol['boundary_detection']}")

        # Mark key PDFs for detailed sample saving
        url_lower = source_url.lower()
        is_key = any(k in url_lower for k in [
            "polynomes-exercices-corriges",
            "polynomes-cours-et-exercices",
            "polynomes-cours-1",
            "devoir",
            "lexique",
            "termes-et-symboles",
            "exercices-corriges-1",
        ])
        if is_key:
            key_pdfs.append((pdf_path, report, source_url))

    # Save full report
    report_path = ROOT / "pdf_extraction_report.json"
    # Remove page text from report (too large) but keep classification
    compact_reports = []
    for r in all_reports:
        compact = {k: v for k, v in r.items() if k != "pages"}
        compact["page_classifications"] = [
            {
                "page_num": p["page_num"],
                "char_count": p["char_count"],
                "image_count": p["image_count"],
                "text_excerpt": p["text_excerpt"][:300],
                "math_markers": p["math_markers_found"],
                "classification": p["classification"],
            }
            for p in r.get("pages", [])
        ]
        compact_reports.append(compact)

    report_path.write_text(json.dumps(compact_reports, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved pdf_extraction_report.json with {len(compact_reports)} PDFs")

    # Save detailed page samples for key PDFs
    for pdf_path, report, source_url in key_pdfs:
        sha = pdf_path.stem
        sample_dir = SAMPLES / f"pdf_{sha[:12]}"
        sample_dir.mkdir(parents=True, exist_ok=True)

        # Save per-page analysis
        pages = report.get("pages", [])
        for p in pages:
            page_data = {
                "page_num": p["page_num"],
                "char_count": p["char_count"],
                "text": p["text"][:2000],
                "math_markers": p["math_markers_found"],
                "classification": p["classification"],
                "extraction_note": "raw_text_extraction_pymupdf",
            }
            (sample_dir / f"page_{p['page_num']:03d}.json").write_text(
                json.dumps(page_data, ensure_ascii=False, indent=2), encoding="utf-8"
            )

        # Save exercise/solution pair if found
        ex_sol = report.get("exercise_solution_extraction", {})
        (sample_dir / "exercise_solution_extraction.json").write_text(
            json.dumps({
                "source_url": source_url,
                "sha256": sha,
                "inferred_category": report.get("inferred_category"),
                "language": report.get("language"),
                "needs_ocr": report.get("needs_ocr"),
                **ex_sol,
            }, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"\nSaved detailed samples for {source_url[-60:]}")

    # Summary stats
    print("\n=== PDF EXTRACTION SUMMARY ===")
    total = len(all_reports)
    with_errors = sum(1 for r in all_reports if "error" in r)
    needs_ocr = sum(1 for r in all_reports if r.get("needs_ocr"))
    partially_scanned = sum(1 for r in all_reports if r.get("is_partially_scanned"))
    corrected = sum(1 for r in all_reports if r.get("inferred_category") == "corrected_exercises")
    uncorrected = sum(1 for r in all_reports if r.get("inferred_category") == "uncorrected_exercises")
    course = sum(1 for r in all_reports if r.get("inferred_category") == "course_content")
    devoir = sum(1 for r in all_reports if r.get("inferred_category") == "devoir_or_exam")
    unclass = sum(1 for r in all_reports if r.get("inferred_category") == "unclassified")

    print(f"Total PDFs: {total}")
    print(f"With errors: {with_errors}")
    print(f"Needs OCR (fully scanned): {needs_ocr}")
    print(f"Partially scanned: {partially_scanned}")
    print(f"Category breakdown: corrected={corrected} uncorrected={uncorrected} course={course} devoir={devoir} unclassified={unclass}")
    print(f"Has Arabic: {sum(1 for r in all_reports if r.get('has_arabic'))}")
    print(f"Has barème: {sum(1 for r in all_reports if r.get('has_barème'))}")


if __name__ == "__main__":
    main()
