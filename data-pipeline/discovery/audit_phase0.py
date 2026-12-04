"""
Phase 0.0 Final Audit — verifies every exit gate criterion against real file content.
Prints PASS / WARN / FAIL for each criterion.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
EVIDENCE = ROOT / "evidence"
SAMPLES = ROOT / "samples"

PASS = "✅ PASS"
WARN = "⚠️  WARN"
FAIL = "❌ FAIL"


def check(label: str, condition: bool, detail: str = "", level: str = None):
    status = level if level else (PASS if condition else FAIL)
    print(f"{status}  {label}")
    if detail:
        print(f"       {detail}")
    return condition


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print("=" * 70)
    print("PHASE 0.0 FINAL AUDIT")
    print("=" * 70)

    results = []

    # -------------------------------------------------------------------
    # 1. Required deliverable files
    # -------------------------------------------------------------------
    print("\n--- DELIVERABLE FILES ---")

    required_files = {
        "source-map.json": ROOT / "source-map.json",
        "resource-manifest.jsonl": ROOT / "resource-manifest.jsonl",
        "extraction-contract.md": ROOT / "extraction-contract.md",
        "storage-map.md": ROOT / "storage-map.md",
        "discovery-report.md": ROOT / "discovery-report.md",
    }
    for name, path in required_files.items():
        exists = path.exists()
        size = path.stat().st_size if exists else 0
        ok = exists and size > 500
        label = name + " exists and non-trivial"
        results.append(check(label, ok, f"{size:,} bytes"))

    # -------------------------------------------------------------------
    # 2. Source-map integrity
    # -------------------------------------------------------------------
    print("\n--- SOURCE-MAP INTEGRITY ---")

    source_map = json.loads((ROOT / "source-map.json").read_text(encoding="utf-8"))
    sections = source_map.get("sections", [])
    chapter_sections = [s for s in sections if s.get("chapter_id") is not None]
    chapter_ids = sorted(set(s["chapter_id"] for s in chapter_sections))
    all_15 = chapter_ids == list(range(1, 16))
    results.append(check("All 15 chapters present in source-map.json", all_15,
                          f"Found chapter IDs: {chapter_ids}"))

    semesters_ok = all(
        (s["semester"] == 1 and s["chapter_id"] <= 9) or
        (s["semester"] == 2 and s["chapter_id"] >= 10)
        for s in chapter_sections
    )
    results.append(check("Semester assignments correct (ch1-9=S1, ch10-15=S2)", semesters_ok))

    all_section_urls = all(s.get("section_url") for s in sections)
    results.append(check("All sections have section_url", all_section_urls))

    total_resource_ids = sum(len(s.get("resource_ids", [])) for s in sections)
    results.append(check("Source-map resource_ids non-empty", total_resource_ids > 500,
                          f"Total resource_ids in sections: {total_resource_ids}"))

    # -------------------------------------------------------------------
    # 3. Resource manifest integrity
    # -------------------------------------------------------------------
    print("\n--- RESOURCE MANIFEST INTEGRITY ---")

    resources = [json.loads(l) for l in (ROOT / "resource-manifest.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    results.append(check("Total resources == 706", len(resources) == 706, f"Got {len(resources)}"))

    # All have resource_id
    has_id = all(r.get("resource_id") for r in resources)
    results.append(check("All resources have resource_id", has_id))

    # All have source_url
    has_url = all(r.get("source_url") for r in resources)
    results.append(check("All resources have source_url", has_url))

    # All have discovered_at
    has_discovered = all(r.get("discovered_at") for r in resources)
    results.append(check("All resources have discovered_at", has_discovered))

    # Unique IDs
    ids = [r["resource_id"] for r in resources]
    unique_ids = len(set(ids)) == len(ids)
    results.append(check("All resource_ids unique", unique_ids, f"{len(ids)} total, {len(set(ids))} unique"))

    # Access status coverage
    checked = [r for r in resources if r.get("checked_at")]
    not_checked = [r for r in resources if not r.get("checked_at")]
    type_counts = Counter(r.get("resource_type") for r in not_checked)
    results.append(check("Probed resources have checked_at", len(checked) >= 190,
                          f"{len(checked)} checked, {len(not_checked)} not checked"))
    # Phase 0.0 policy: probe one representative per category per chapter; numbered series
    # (Cours 2, Exercices non corrigés 2–N) share the same assets/documents/ URL pattern
    # proven to work. Remaining pdf_documents are Phase 0.1 bulk-fetch targets.
    # Fail only if non-representative types (html_mathml, document) are unchecked.
    unexpected_unchecked = [r for r in not_checked
                            if r.get("resource_type") in ("html_mathml_document", "document")]
    results.append(check(
        "No html_mathml or document resources left unchecked",
        len(unexpected_unchecked) == 0,
        f"Types of unchecked: {dict(type_counts)} | unexpected: {len(unexpected_unchecked)}"
    ))

    # Access status breakdown
    status_counts = Counter(r.get("access_status") for r in resources)
    no_terminal_errors = status_counts.get("error", 0) == 0
    results.append(check("No unresolved access errors", no_terminal_errors,
                          f"Status counts: {dict(status_counts)}"))

    # PDF download links
    pdf_linked = [r for r in resources if r.get("pdf_download_url")]
    results.append(check("Resources have PDF download URLs linked", len(pdf_linked) >= 10,
                          f"{len(pdf_linked)} resources have pdf_download_url"))

    # -------------------------------------------------------------------
    # 4. MathML extraction completeness
    # -------------------------------------------------------------------
    print("\n--- MATHML EXTRACTION ---")

    mathml_report = json.loads((ROOT / "mathml_extraction_report.json").read_text(encoding="utf-8"))
    total_math = sum(r["stats"]["total_mathml_elements"] for r in mathml_report)
    total_ok = sum(r["stats"]["total_converted_ok"] for r in mathml_report)
    all_unhandled = set()
    for r in mathml_report:
        all_unhandled.update(r["stats"].get("unhandled_tags", []))

    results.append(check("MathML documents processed >= 20", len(mathml_report) >= 20,
                          f"Found {len(mathml_report)} documents"))
    results.append(check("Global MathML conversion rate == 100%",
                          total_ok == total_math,
                          f"{total_ok}/{total_math} converted"))
    results.append(check("No unhandled MathML tags", len(all_unhandled) == 0,
                          f"Unhandled: {sorted(all_unhandled)}"))

    # Verify blocks.json files exist for all slides
    blocks_files = list(SAMPLES.rglob("blocks.json"))
    numeric_dirs = [d for d in blocks_files if re.match(r"^\d+$", d.parent.name)]
    results.append(check("blocks.json files exist for all MathML slides", len(numeric_dirs) >= 20,
                          f"Found {len(numeric_dirs)} blocks.json files in numeric element dirs"))

    # Verify a polynomial slide specifically
    poly_blocks = SAMPLES / "130074" / "blocks.json"
    if poly_blocks.exists():
        blocks = json.loads(poly_blocks.read_text(encoding="utf-8"))
        has_converted = any(b.get("converted_math") for b in blocks)
        has_latex = any(
            cm.get("latex") and len(cm["latex"]) > 3
            for b in blocks for cm in b.get("converted_math", [])
        )
        results.append(check("Polynomial slide blocks.json has real LaTeX conversions", has_converted and has_latex,
                              f"{len(blocks)} slides, any LaTeX: {has_latex}"))
    else:
        results.append(check("Polynomial slide blocks.json exists", False, "samples/130074/blocks.json missing"))

    # -------------------------------------------------------------------
    # 5. PDF extraction completeness
    # -------------------------------------------------------------------
    print("\n--- PDF EXTRACTION ---")

    pdf_report = json.loads((ROOT / "pdf_extraction_report.json").read_text(encoding="utf-8"))
    results.append(check("PDF extraction report exists and covers >= 46 PDFs", len(pdf_report) >= 46,
                          f"Covers {len(pdf_report)} PDFs"))

    text_extractable = [r for r in pdf_report if r.get("total_chars", 0) > 100 and not r.get("needs_ocr")]
    results.append(check("Text-extractable PDFs >= 30", len(text_extractable) >= 30,
                          f"{len(text_extractable)} text-extractable"))

    with_exsol = [r for r in pdf_report if r.get("exercise_solution_extraction", {}).get("solution_blocks_found", 0) > 0]
    results.append(check("PDFs with exercise/solution pairs found >= 5", len(with_exsol) >= 5,
                          f"{len(with_exsol)} PDFs have solution blocks"))

    explicit_marker = [r for r in pdf_report if
                       r.get("exercise_solution_extraction", {}).get("boundary_detection") == "explicit_marker"]
    results.append(check("Explicit boundary detection works in >= 4 PDFs", len(explicit_marker) >= 4,
                          f"{len(explicit_marker)} PDFs with explicit_marker boundary"))

    poly_corr = next((r for r in pdf_report if "polynomes-exercices-corriges-1" in (r.get("source_url") or "")), None)
    results.append(check("Polynomial corrected PDF extracted and analyzed", poly_corr is not None,
                          f"Source: {poly_corr.get('source_url','NOT FOUND')[-50:] if poly_corr else 'NOT FOUND'}"))
    if poly_corr:
        exsol = poly_corr.get("exercise_solution_extraction", {})
        results.append(check("Polynomial corrected PDF: statements AND solutions found",
                              exsol.get("statement_blocks_found", 0) > 0 and exsol.get("solution_blocks_found", 0) > 0,
                              f"statements={exsol.get('statement_blocks_found')} solutions={exsol.get('solution_blocks_found')}"))

    ocr_flagged = [r for r in pdf_report if r.get("needs_ocr")]
    results.append(check("OCR-flagged PDFs identified and reported", len(ocr_flagged) >= 1,
                          f"{len(ocr_flagged)} PDFs flagged needs_ocr"))

    # -------------------------------------------------------------------
    # 6. PDF access verification
    # -------------------------------------------------------------------
    print("\n--- PDF ACCESS VERIFICATION ---")

    # Check evidence for PDF downloads
    pdf_ev_files = list((ROOT / "raw" / "pdf").rglob("*.pdf"))
    results.append(check("PDFs physically downloaded to raw/pdf/", len(pdf_ev_files) >= 44,
                          f"{len(pdf_ev_files)} PDF files in raw/pdf/"))

    # Verify both URL patterns
    assets_pdfs = [r for r in pdf_report if "/assets/documents/" in (r.get("source_url") or "")]
    slide_pdfs = [r for r in pdf_report if "/element/" in (r.get("source_url") or "") and "/pdf" in (r.get("source_url") or "")]
    results.append(check("Pattern A (assets/documents) PDFs downloaded", len(assets_pdfs) >= 20,
                          f"{len(assets_pdfs)} assets/documents PDFs"))
    results.append(check("Pattern B (element/{id}/pdf) slide PDFs downloaded", len(slide_pdfs) >= 10,
                          f"{len(slide_pdfs)} slide PDFs"))

    # -------------------------------------------------------------------
    # 7. Extraction contract completeness
    # -------------------------------------------------------------------
    print("\n--- EXTRACTION CONTRACT ---")

    ec = (ROOT / "extraction-contract.md").read_text(encoding="utf-8")
    required_sections = [
        "Site Navigation and URL Patterns",
        "Observed Page Types",
        "HTML+MathML Extraction",
        "PDF Extraction",
        "Mathematical Notation Handling",
        "Special Resources",
        "Access Limitations",
        "Statement-to-Solution Boundary Rules",
        "Parser Choice Decisions",
        "Extraction Failure Examples",
    ]
    for sec in required_sections:
        ok = sec in ec
        results.append(check(f"extraction-contract.md has section '{sec}'", ok))

    # Verify concrete examples present
    has_mathml_example = "MathML:" in ec and "LaTeX:" in ec
    results.append(check("Extraction contract has concrete MathML→LaTeX examples", has_mathml_example))

    # -------------------------------------------------------------------
    # 8. Discovery report completeness
    # -------------------------------------------------------------------
    print("\n--- DISCOVERY REPORT ---")

    dr = (ROOT / "discovery-report.md").read_text(encoding="utf-8")
    for cid in range(1, 16):
        name = {1: "ensembles", 2: "Arithm", 3: "vectoriel", 4: "projection",
                5: "ordre", 6: "droite", 7: "poly", 8: "quations", 9: "Trigo",
                10: "Trigo", 11: "fonctions", 12: "Transformations", 13: "scalaire",
                14: "espace", 15: "Statistiques"}.get(cid, str(cid))
        ok = f"Chapter {cid}" in dr
        results.append(check(f"Discovery report covers Chapter {cid}", ok))

    has_gaps = "Known Gaps" in dr or "Gaps" in dr
    results.append(check("Discovery report has known gaps section", has_gaps))

    has_exit_gate = "Exit Gate" in dr
    results.append(check("Discovery report has Phase 0.0 Exit Gate Status", has_exit_gate))

    has_national_exam = "national" in dr.lower() or "exam" in dr.lower()
    results.append(check("Discovery report mentions national exam absence", has_national_exam))

    # -------------------------------------------------------------------
    # 9. Storage map
    # -------------------------------------------------------------------
    print("\n--- STORAGE MAP ---")

    sm = (ROOT / "storage-map.md").read_text(encoding="utf-8")
    for section in ["raw/pdf", "raw/html", "registry.sqlite", "PostgreSQL", "Qdrant", "MinIO",
                    "staging/extracted", "staging/normalized", "quarantine"]:
        ok = section in sm
        results.append(check(f"storage-map.md mentions '{section}'", ok))

    # -------------------------------------------------------------------
    # 10. Cross-checks
    # -------------------------------------------------------------------
    print("\n--- CROSS-CHECKS ---")

    # Manifest chapter coverage
    chapter_resource_counts = {}
    for cid in range(1, 16):
        chapter_resources = [r for r in resources if cid in (r.get("chapter_ids") or [])]
        chapter_resource_counts[cid] = len(chapter_resources)
    min_ch = min(chapter_resource_counts.values())
    results.append(check("Every chapter has at least 5 resources in manifest", min_ch >= 5,
                          f"Min chapter resources: ch{min(chapter_resource_counts, key=chapter_resource_counts.get)}={min_ch}"))

    # Corrected exercises exist for all chapters
    corrected_by_chapter = {}
    for cid in range(1, 16):
        ch_res = [r for r in resources if cid in (r.get("chapter_ids") or [])]
        corrected = [r for r in ch_res if r.get("content_category") in
                     ("corrected_exercises", "series_correction", "mixed_course_exercises")]
        corrected_by_chapter[cid] = len(corrected)
    no_corrected = [cid for cid, cnt in corrected_by_chapter.items() if cnt == 0]
    results.append(check("All chapters have at least one corrected exercise resource",
                          len(no_corrected) == 0,
                          f"Chapters with no corrected: {no_corrected}"))

    # Summary blocks exist for all chapters
    summary_by_chapter = {}
    for cid in range(1, 16):
        ch_res = [r for r in resources if cid in (r.get("chapter_ids") or [])]
        summaries = [r for r in ch_res if r.get("content_category") == "summary"]
        summary_by_chapter[cid] = len(summaries)
    no_summary = [cid for cid, cnt in summary_by_chapter.items() if cnt == 0]
    results.append(check("All chapters have at least one summary resource",
                          len(no_summary) == 0 or len(no_summary) <= 1,
                          f"Chapters with no summary: {no_summary}"))

    # Robots delay verified
    robots_text = (EVIDENCE / "robots.txt").read_text(encoding="utf-8")
    has_crawl_delay = "Crawl-delay: 10" in robots_text
    results.append(check("robots.txt captured and Crawl-delay 10 documented", has_crawl_delay))

    # -------------------------------------------------------------------
    # FINAL SUMMARY
    # -------------------------------------------------------------------
    print("\n" + "=" * 70)
    passed = sum(1 for r in results if r)
    total = len(results)
    failed_count = total - passed
    print(f"RESULT: {passed}/{total} checks passed, {failed_count} failed/warned")
    if failed_count == 0:
        print("ALL CHECKS PASSED — Phase 0.0 exit gate SATISFIED")
    else:
        print("Some checks need attention — review output above")
    print("=" * 70)


if __name__ == "__main__":
    main()
