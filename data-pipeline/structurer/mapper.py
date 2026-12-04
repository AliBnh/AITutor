"""
Mapper: raw extracted content -> normalized domain import records.

Sources consumed (from /raw and /discovery/samples):
  - 21 HTML+MathML slide docs -> course summaries + slide exercises
  - text-extractable PDFs    -> exercises (corrected/uncorrected), course, devoirs

Skill seeding: Phase 0 seeds one skill per chapter (granular skill curation is
a Professor content task; every exercise is marked needs_review for that).
Output: staging/normalized/{SCHEMA_VERSION}/*.jsonl — one file per source
family, plus chapters/skills seeds.
"""
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PIPELINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PIPELINE / "structurer"))
sys.path.insert(0, str(PIPELINE / "extractor"))
sys.path.insert(0, str(PIPELINE / "cleaner"))

from pdf_extractor import SOLUTION_MARKER, extract_pdf, split_exercise_solution, split_individual_exercises
from html_parser import parse_slide_document
from text_cleaner import clean_text, clean_statement
from difficulty_tagger import tag_difficulty
from program_tagger import is_in_program
from hint_extractor import extract_hints
from rubric_extractor import extract_rubric_candidates
from schema import DifficultyLevel

SCHEMA_VERSION = "norm-0.3"
STAGING = PIPELINE / "staging" / "normalized" / SCHEMA_VERSION

CHAPTERS = {
    1: ("Les ensembles de nombres ℕ, ℤ, ℚ, 𝔻 et ℝ", "CH1_NUMBER_SETS", 1),
    2: ("Arithmétique dans ℕ", "CH2_ARITHMETIC_N", 1),
    3: ("Calcul vectoriel dans le plan", "CH3_VECTORS", 1),
    4: ("La projection dans le plan", "CH4_PROJECTION", 1),
    5: ("L'ordre dans ℝ", "CH5_ORDER_R", 1),
    6: ("La droite dans le plan", "CH6_LINE_PLANE", 1),
    7: ("Les polynômes", "CH7_POLYNOMIALS", 1),
    8: ("Équations, inéquations et systèmes", "CH8_EQUATIONS", 1),
    9: ("Trigonométrie 1 : Règles du calcul trigonométrique", "CH9_TRIG_RULES", 1),
    10: ("Trigonométrie 2 : Équations et inéquations trigonométriques", "CH10_TRIG_EQUATIONS", 2),
    11: ("Généralités sur les fonctions", "CH11_FUNCTIONS", 2),
    12: ("Transformations du plan", "CH12_TRANSFORMATIONS", 2),
    13: ("Le produit scalaire", "CH13_DOT_PRODUCT", 2),
    14: ("Géométrie dans l'espace", "CH14_SPACE_GEOMETRY", 2),
    15: ("Statistiques", "CH15_STATISTICS", 2),
}

CAT_TO_CHAPTER = {}  # content_category hints are per-resource; chapter comes from manifest


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def rid_for(prefix: str, *parts) -> str:
    return prefix + "-" + hashlib.sha256("|".join(str(p) for p in parts).encode()).hexdigest()[:16]


# ---------------------------------------------------------------------------

def atomic_write_text(path: Path, content: str):
    from tempfile import NamedTemporaryFile

    with NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n",
                            dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(content)
            stream.close()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def write_jsonl(name: str, records: list):
    STAGING.mkdir(parents=True, exist_ok=True)
    path = STAGING / name
    atomic_write_text(path, "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records))
    return len(records)


def seed_chapters_and_skills() -> tuple:
    """The 15 chapter records + one seed skill per chapter."""
    chapters, skills = [], []
    for cid, (title, code, semester) in CHAPTERS.items():
        chapters.append({"record_type": "chapter", "title": title,
                         "semester": semester, "target_track": "TRONC_COMMUN_BIOF",
                         "order_index": cid})
        skills.append({"record_type": "skill", "code": code,
                       "name": title, "in_program": True,
                       "description": f"Seed skill for chapter {cid} (granular curation pending Professor review).",
                       "chapter_order_indices": [cid],
                       "is_seed": True})
    return chapters, skills


# ---------------------------------------------------------------------------

def map_mathml_slide(resource: dict, html_path: Path, url: str) -> list:
    """Course summary candidate + exercise candidates from one slide document."""
    parsed = parse_slide_document(html_path.read_bytes(), url)
    if parsed.get("error"):
        return []
    blocks = parsed["blocks"]
    if not blocks:
        return []

    chapter_ids = resource.get("chapter_ids") or []
    if chapter_ids:
        cid = min(chapter_ids)
        code = CHAPTERS[cid][1]
    else:
        # devoir-model / exam-bank slides: cross-chapter, not ch7
        cid = None
        code = "CROSS_CHAPTER"
    records = []

    # --- course summary: concatenate course slides (non-exercise) ---
    course_blocks = [b for b in blocks if not b["is_exercise_slide"] or b["is_solution_slide"]]
    if course_blocks:
        summary_parts = []
        for b in course_blocks:
            if len(b["ordered_text"]) > 20:
                summary_parts.append(b["ordered_text"])
        if len(" ".join(summary_parts)) > 100 and code:
            records.append({
                "record_type": "course_summary",
                "record_id": rid_for("summary", url),
                "skill_codes": [code],
                "concept_summary_latex": " ".join(summary_parts)[:20000],
                "key_theorems_latex": "",
                "worked_examples_latex": "",
                "last_updated_at": now_iso(),
                "source_url": url,
                "origin": "IMPORTED",
                "acquisition_timestamp": now_iso(),
                "extraction_version": "slide-parse-1.0",
            })

    # --- exercise slides ---
    ex_slides = [b for b in blocks if b["is_exercise_slide"] and not b["is_solution_slide"]]
    for b in ex_slides:
        statement_latex = b["ordered_text"]
        if len(statement_latex) < 15:
            continue
        # A correction beyond another exercise is ambiguous.
        nearby = []
        for following in blocks[b["slide"]:b["slide"] + 2]:
            if not following["is_solution_slide"]:
                break
            nearby.append(following)
        solution_latex = " ".join(slide["ordered_text"] for slide in nearby)
        evidence_slides = [b, *nearby]
        conversion_warnings = [warning for slide in evidence_slides
                               for math in slide["math"] for warning in math["warnings"]]
        figures = [dict(figure, slide=slide["slide"]) for slide in evidence_slides
                   for figure in slide["images"]]
        hints = extract_hints({}, solution_latex)
        records.append({
            "record_type": "exercise",
            "record_id": rid_for("ex", url, b["slide"]),
            "skill_codes": [code] if code else [],
            "title": (b["headings"][0] if b["headings"] else f"Exercice slide {b['slide']}")[:120],
            "statement_latex": statement_latex,
            "solution_latex": solution_latex,
            "figure_references": figures,
            "extraction_warnings": conversion_warnings,
            "difficulty": tag_difficulty(statement_latex, "course").value,
            "in_program": is_in_program(statement_latex),
            "needs_review": True,
            "source_url": url,
            "origin": "IMPORTED",
            "acquisition_timestamp": now_iso(),
            "chapter_ids": list(chapter_ids),
            "language": "fr",
            "needs_solution": not bool(solution_latex),
            "needs_hint_authoring": bool(hints["needs_authoring"]),
            "extracted_hints": hints["hints"],
            "criteria": extract_rubric_candidates(solution_latex) if solution_latex else [],
            "total_points": None,
            "extraction_version": "slide-parse-1.0",
            "locator": {"slide": b["slide"], "type": "html_slide"},
        })
    return records


# ---------------------------------------------------------------------------

def map_pdf(resource: dict, pdf_path: Path, url: str, chapter_ids: list) -> list:
    """Exercises/course/devoir records from one text-extractable PDF."""
    try:
        result = extract_pdf(pdf_path)
    except Exception as e:
        return [{"record_type": "quarantine_note", "source": url, "reason": f"pdf_error: {e}"}]

    if result.get("pdf_diagnostics"):
        return [{"record_type": "quarantine_note", "source": url,
                 "reason": "pdf_fidelity_warning", "diagnostics": result["pdf_diagnostics"]}]

    if result["needs_ocr"]:
        return [{"record_type": "quarantine_note", "source": url,
                 "reason": "needs_ocr", "scanned_pages": result["scanned_pages"]}]

    pages = result["pages"]
    category = result["inferred_category"]
    records = []

    # assign chapter: manifest chapter_ids, or devoir cross-chapter
    cid = min(chapter_ids) if chapter_ids else None
    cross_chapter = not chapter_ids
    if cross_chapter:
        code = "CROSS_CHAPTER"  # devoir: skill mapping deferred to question level
    else:
        code = CHAPTERS[cid][1] if cid in CHAPTERS else None
    if code is None and not cross_chapter:
        return []

    text_all = "\n".join(p["text"] for p in pages)
    cleaned = clean_text(text_all)

    # ---- course/summary PDF ----
    if category == "course_content":
        summary = clean_statement(cleaned)
        if len(summary) > 200:
            records.append({
                "record_type": "course_summary",
                "record_id": rid_for("summary", url),
                "skill_codes": [code] if code else [],
                "concept_summary_latex": summary[:30000],
                "key_theorems_latex": "",
                "worked_examples_latex": "",
                "last_updated_at": now_iso(),
                "source_url": url, "origin": "IMPORTED",
                "acquisition_timestamp": now_iso(),
                "extraction_version": "pdf-parse-1.0",
                "locator": {"pages": [p["page"] for p in pages], "type": "pdf"},
            })
        return records

    # ---- exercise-bearing PDFs ----
    split = split_exercise_solution(pages)
    individual = split_individual_exercises(pages) or []

    src_cat = "devoir_or_exam" if category == "devoir_or_exam" else (
        "corrected" if split["solutions"] else "uncorrected")

    if individual:
        # Renumber: the same "Exercice N" heading can appear twice in a PDF
        # (statement section + correction reference). Same (url, exercise_no)
        # would collide as record_id; assign sequential occurrence numbers.
        units = []
        seen_no = {}
        for u in individual:
            if u["incomplete"]:
                records.append({"record_type": "quarantine_note",
                                "reason": "scanned_exercise_continuation",
                                "pages": u["pages"]})
                continue
            n = u["exercise_no"]
            occ = seen_no.get(n, 0) + 1
            seen_no[n] = occ
            units.append({"exercise_no": n if occ == 1 else n * 100 + occ,
                          "text": u["statement_text"], "pages": u["pages"]})
    else:
        return [{"record_type": "quarantine_note", "source": url,
                 "reason": "ambiguous_pdf_exercise_boundaries"}]

    transcription_path = PIPELINE / "curated" / "pdf_transcriptions.json"
    all_transcriptions = (json.loads(transcription_path.read_text(encoding="utf-8-sig"))
                          if transcription_path.is_file() else {})
    source_hash = hashlib.sha256(pdf_path.read_bytes()).hexdigest()
    transcriptions = all_transcriptions.get(source_hash, {})
    # A reviewed snapshot can recover a heading that the layout parser lost.
    # The exact source hash and page numbers bind the recovery to the original.
    observed = {str(unit["exercise_no"]) for unit in units}
    document_pages = {page["page"] for page in pages}
    for number, transcription in transcriptions.items():
        if not transcription["pages"] or not set(transcription["pages"]) <= document_pages:
            raise ValueError("Reviewed PDF locator is outside the document")
        if number not in observed:
            units.append({"exercise_no": int(number), "text": "",
                          "pages": transcription["pages"]})
    for u in units:
        parts = SOLUTION_MARKER.split(u["text"], maxsplit=1)
        statement = clean_statement(parts[0])
        solution_latex = clean_text(parts[1]) if len(parts) == 2 else ""
        transcription = transcriptions.get(str(u["exercise_no"]))
        if transcription:
            if not set(transcription["pages"]).issubset(u["pages"]):
                raise ValueError("PDF locator differs from the reviewed transcription")
            if transcription.get("quarantine_reason"):
                records.append({"record_type": "quarantine_note",
                                "reason": transcription["quarantine_reason"],
                                "exercise_no": u["exercise_no"], "source_sha256": source_hash,
                                "pages": transcription["pages"], "evidence": transcription["review"]})
                continue
            statement = transcription["statement"]
            solution_latex = transcription["solution"]
        if not transcription and len(statement) < 30:
            continue

        hints = extract_hints({}, solution_latex)
        difficulty = tag_difficulty(statement, src_cat)
        records.append({
            "record_type": "exercise",
            "record_id": rid_for("ex", url, u["exercise_no"]),
            "skill_codes": [code] if code else [],
            "title": f"{'Devoir' if category=='devoir_or_exam' else 'Exercice'} {u['exercise_no']} — {resource.get('title','')[:60]}",
            "statement_latex": statement,
            "solution_latex": solution_latex,
            "difficulty": difficulty.value,
            "in_program": is_in_program(statement),
            "needs_review": True,
            "source_url": url, "origin": "IMPORTED",
            "acquisition_timestamp": now_iso(),
            "chapter_ids": chapter_ids or [],
            "language": result["language"],
            "needs_solution": not bool(solution_latex),
            "needs_hint_authoring": bool(hints["needs_authoring"]),
            "extracted_hints": hints["hints"],
            "criteria": extract_rubric_candidates(solution_latex) if solution_latex else [],
            "total_points": None,
            "extraction_version": "pdf-transcription-1.0" if transcription else "pdf-parse-1.0",
            "source_sha256": source_hash,
            "transcription_review": transcription["review"] if transcription else None,
            "math_applicability": transcription.get("math_applicability") if transcription else None,
            "locator": {"exercise_no": u["exercise_no"],
                        "pages": transcription["pages"] if transcription else u["pages"], "type": "pdf"},
        })
    return records

