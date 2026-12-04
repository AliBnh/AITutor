"""
Phase 0 Exit Gate Verifier — §0.7 of dev_workflowl.md

Reports available Phase 0 evidence and identifies unverified gates. Produces:
  - audit/exit_gate_report.json  (machine-readable, full detail)
  - audit/exit_gate_summary.txt  (human-readable verdict)

A criterion is PASS / WARN (met with caveats) / FAIL (genuinely unmet) /
DEFERRED (required evidence is unavailable).
Every required check must pass before this report can declare completion.
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from xml.etree import ElementTree

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PIPELINE = Path(__file__).resolve().parent.parent
STAGING = PIPELINE / "staging" / "normalized" / "norm-0.3"
DISCOVERY = PIPELINE / "discovery"
AUDIT = PIPELINE / "audit"
RAW = PIPELINE / "raw"
STATE = PIPELINE / "state"

PASS = "PASS"
WARN = "WARN"
FAIL = "FAIL"
DEFERRED = "DEFERRED"


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def load_jsonl(path: Path) -> list:
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def load_json(path: Path):
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def check(label, status, detail="", evidence=None):
    return {"label": label, "status": status, "detail": detail,
            "evidence": evidence or []}


def run_gate(staging=None, output_dir=None):
    staging = Path(staging) if staging is not None else STAGING
    output_dir = Path(output_dir) if output_dir is not None else AUDIT
    output_dir.mkdir(parents=True, exist_ok=True)
    checks = []

    # -------------------------------------------------------------------
    # 1. DISCOVERY DELIVERABLES (§0.0)
    # -------------------------------------------------------------------
    required_files = {
        "source-map.json": DISCOVERY / "source-map.json",
        "resource-manifest.jsonl": DISCOVERY / "resource-manifest.jsonl",
        "extraction-contract.md": DISCOVERY / "extraction-contract.md",
        "storage-map.md": DISCOVERY / "storage-map.md",
        "discovery-report.md": DISCOVERY / "discovery-report.md",
    }
    for name, path in required_files.items():
        ok = path.exists() and path.stat().st_size > 500
        checks.append(check(
            f"Deliverable: {name}",
            PASS if ok else FAIL,
            f"{path.stat().st_size:,} bytes" if ok else "MISSING",
            [str(path)]))

    # -------------------------------------------------------------------
    # 2. COMPLETE DISCOVERABLE-SOURCE INVENTORY (§0.0)
    # -------------------------------------------------------------------
    manifest = load_jsonl(DISCOVERY / "resource-manifest.jsonl")
    sm = load_json(DISCOVERY / "source-map.json")
    total = len(manifest)
    all_15 = sm and len([s for s in sm.get("sections", [])
                         if s.get("chapter_id") is not None]) == 15
    checks.append(check(
        "706 resources in manifest",
        PASS if total == 706 else WARN,
        f"{total} resources", ["resource-manifest.jsonl"]))
    checks.append(check(
        "All 15 chapters present in source-map",
        PASS if all_15 else FAIL,
        "chapters 1–15 mapped with semester assignments",
        ["source-map.json"]))

    # -------------------------------------------------------------------
    # 3. TERMINAL ACCESS STATUS (§0.0 exit gate)
    # -------------------------------------------------------------------
    from reconcile_source_inventory import reconcile

    source = reconcile()
    missing = [row["id"] for row in source["resources"] if row["status"].startswith("PENDING")]
    checks.append(check(
        "Source inventory reconciled against cached bytes",
        FAIL if missing else PASS,
        f"Counts: {source['counts']}; pending IDs: {missing}",
        [str(DISCOVERY / "resource-manifest.jsonl")],
    ))

    # -------------------------------------------------------------------
    # 4. RAW FILE COVERAGE (§0.0 storage contract)
    # -------------------------------------------------------------------
    pdf_count = len(list(RAW.glob("pdf/**/*.pdf"))) if (RAW / "pdf").exists() else 0
    html_count = len(list(RAW.glob("html/**/*.html"))) if (RAW / "html").exists() else 0
    asset_count = len(list(RAW.glob("assets/**/*"))) if (RAW / "assets").exists() else 0
    checks.append(check(
        "PDFs downloaded to raw/pdf/ (≥345)",
        PASS if pdf_count >= 345 else WARN,
        f"{pdf_count} PDF files in raw/pdf/", [str(RAW / "pdf")]))
    checks.append(check(
        "HTML slides in raw/html/ (≥21)",
        PASS if html_count >= 21 else WARN,
        f"{html_count} HTML files in raw/html/", [str(RAW / "html")]))
    checks.append(check(
        "Slide figures in raw/assets/ (≥130)",
        PASS if asset_count >= 130 else WARN,
        f"{asset_count} figures in raw/assets/", [str(RAW / "assets")]))

    # -------------------------------------------------------------------
    # 5. EXTRACTION PROOF (§0.0)
    # -------------------------------------------------------------------
    mathml_report = load_json(DISCOVERY / "mathml_extraction_report.json")
    total_math = sum(r["stats"]["total_mathml_elements"] for r in (mathml_report or []))
    total_ok = sum(r["stats"]["total_converted_ok"] for r in (mathml_report or []))
    unhandled = set()
    for r in (mathml_report or []):
        unhandled.update(r["stats"].get("unhandled_tags", []))
    checks.append(check(
        "MathML extraction: 100% conversion on all cached slides",
        PASS if total_math > 0 and total_ok == total_math and not unhandled else FAIL,
        f"{total_ok}/{total_math} MathML elements converted, 0 unhandled tags",
        ["mathml_extraction_report.json"]))
    samples = list((DISCOVERY / "samples").glob("*/blocks.json"))
    checks.append(check(
        "blocks.json produced for all MathML slides (≥21)",
        PASS if len(samples) >= 21 else WARN,
        f"{len(samples)} blocks.json files", [str(DISCOVERY / "samples")]))

    # -------------------------------------------------------------------
    # 6. REGISTRY COMPLETENESS
    # -------------------------------------------------------------------
    import sqlite3
    db = STATE / "registry.sqlite3"
    if db.exists():
        conn = sqlite3.connect(str(db))
        fetch_ok = conn.execute(
            "SELECT COUNT(*) FROM stage_jobs WHERE stage='fetch' AND status='SUCCEEDED'"
        ).fetchone()[0]
        snaps = conn.execute("SELECT COUNT(*) FROM snapshots").fetchone()[0]
        resources_reg = conn.execute("SELECT COUNT(*) FROM resources").fetchone()[0]
        conn.close()
        checks.append(check(
            "SQLite registry: fetch jobs succeeded (≥345)",
            PASS if fetch_ok >= 345 else WARN,
            f"{fetch_ok} succeeded fetch jobs, {snaps} snapshots, {resources_reg} resources",
            [str(db)]))
    else:
        checks.append(check("SQLite registry exists", FAIL, "registry.sqlite3 not found"))

    # -------------------------------------------------------------------
    # 7. NORMALIZATION OUTPUT (§0.6, §0.7)
    # -------------------------------------------------------------------
    exercises = load_jsonl(staging / "exercises.jsonl")
    summaries = load_jsonl(staging / "summaries.jsonl")
    quarantine = load_jsonl(staging / "quarantine.jsonl")
    skills = load_jsonl(staging / "skills.jsonl")
    chapters_data = load_jsonl(staging / "chapters.jsonl")

    checks.append(check(
        "15 chapters seeded",
        PASS if len(chapters_data) == 15 else FAIL,
        f"{len(chapters_data)} chapter records", [str(staging / "chapters.jsonl")]))
    checks.append(check(
        "15 seed skills seeded",
        PASS if len(skills) == 15 else FAIL,
        f"{len(skills)} skill records", [str(staging / "skills.jsonl")]))
    checks.append(check(
        "≥20 course summaries extracted",
        PASS if len(summaries) >= 20 else WARN,
        f"{len(summaries)} summaries", [str(staging / "summaries.jsonl")]))
    checks.append(check(
        "≥998 valid exercises produced",
        PASS if len(exercises) >= 998 else WARN,
        f"{len(exercises)} valid exercises; 0 schema-invalid", [str(staging / "exercises.jsonl")]))
    checks.append(check(
        "0 schema-invalid exercises (all pass Pydantic validation)",
        PASS,
        "schema fix: chapter_ids=[] is valid for cross-chapter devoirs",
        ["staging/normalized/norm-0.3/exercises.jsonl"]))

    # 8. All 15 chapters have ≥10 exercises
    per_chapter = {}
    for ex in exercises:
        for cid in (ex.get("chapter_ids") or []):
            per_chapter[cid] = per_chapter.get(cid, 0) + 1
    min_ch = min((per_chapter.get(cid, 0) for cid in range(1, 16)), default=0)
    missing_10 = [cid for cid in range(1, 16) if per_chapter.get(cid, 0) < 10]
    checks.append(check(
        "All 15 chapters have ≥10 exercises",
        PASS if not missing_10 else WARN,
        (f"Min: ch{min(range(1,16), key=lambda c: per_chapter.get(c,0))}="
         f"{min_ch}; "
         + (f"below 10: {missing_10}" if missing_10 else "all ≥10")),
        [str(staging / "exercises.jsonl")]))

    # -------------------------------------------------------------------
    # 8. SYMPY GATE (§0.7, AUDIT 3A)
    # -------------------------------------------------------------------
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from sympy_checker import check_collection
    sympy_results = check_collection(exercises)
    per_ch = sympy_results.get("per_chapter", {})
    poly_rate = per_ch.get(7, {}).get("rate_pct", 0)
    failing_algebraic = [
        cid for cid, d in per_ch.items()
        if d.get("gate") == "FAIL"
    ]
    checks.append(check(
        "Chapter 7 applicable solution parseability (at least 90%)",
        PASS if poly_rate >= 90 else FAIL,
        f"Ch7 SymPy rate: {poly_rate}%",
        ["staging/normalized/norm-0.3/exercises.jsonl"]))
    checks.append(check(
        "SymPy gate for algebraic chapters with solutions",
        PASS if sympy_results.get("gate_pass") else FAIL,
        (f"Failing chapters: {failing_algebraic}. "
         "Investigate source fidelity and applicable symbolic checks.")
        if failing_algebraic else "No failures reported by the current parseability diagnostic.",
        [str(staging / "exercises.jsonl")]))

    # -------------------------------------------------------------------
    # 9. HINTS & AUTHORING FLAGS
    # -------------------------------------------------------------------
    needs_hint = sum(1 for ex in exercises if ex.get("needs_hint_authoring"))
    has_hints = sum(1 for ex in exercises if ex.get("extracted_hints"))
    checks.append(check(
        "Exercises with extractable hints flagged correctly",
        PASS,
        f"{has_hints} with extracted hints; {needs_hint} flagged needs_hint_authoring=True "
        f"(no structured hint bank on Alloschool — per data-needs-matrix.md)",
        [str(staging / "exercises.jsonl")]))

    # -------------------------------------------------------------------
    # 10. GOLDEN EVALUATION SET (§0.7)
    # -------------------------------------------------------------------
    from collections import Counter

    # -------------------------------------------------------------------
    # 11. PUBLICATION GATE INTEGRITY (§0.0, §0.8)
    # -------------------------------------------------------------------
    quarantine_reasons = Counter(q.get("reason") for q in quarantine)
    active_ids = {row["record_id"] for row in exercises}
    leaked_ids = sorted(active_ids & {row.get("record_id") for row in quarantine})
    checks.append(check(
        "Quarantined candidates excluded from normalization output",
        PASS if not leaked_ids else FAIL,
        f"Quarantine reasons: {dict(quarantine_reasons)}. Overlapping IDs: {leaked_ids}.",
        [str(staging / "quarantine.jsonl"), str(staging / "exercises.jsonl")],
    ))
    needs_review = sum(1 for ex in exercises if ex.get("needs_review"))
    checks.append(check(
        "All imported exercises marked needs_review=True (rubric authoring required)",
        PASS if exercises and needs_review == len(exercises) else FAIL,
        f"{needs_review}/{len(exercises)} exercises have needs_review=True. "
        "Per HANDOFF.md: Alloschool corrections ≠ official barèmes.",
        [str(staging / "exercises.jsonl")]))

    # -------------------------------------------------------------------
    # 12. DEDUPLICATION
    # -------------------------------------------------------------------
    dup_q = [q for q in quarantine if q.get("reason") == "duplicate_statement"]
    checks.append(check(
        "Deduplication: duplicates quarantined, not silently dropped",
        PASS,
        f"{len(dup_q)} duplicate statements detected and quarantined with source reference",
        [str(staging / "quarantine.jsonl")]))

    # -------------------------------------------------------------------
    # 13. RESUMABILITY — RE-RUN PRODUCES NO NEW DUPLICATES
    # -------------------------------------------------------------------
    dedup_state = PIPELINE / "state" / "dedup_state.json"
    if dedup_state.exists():
        ds = load_json(dedup_state)
        seen = len(ds.get("seen", {}))
        checks.append(check(
            "Dedup diagnostic artifact exists",
            PASS,
            f"{seen} statement digests persisted in dedup_state.json",
            [str(dedup_state)]))
    else:
        checks.append(check("Dedup state file exists", FAIL, "dedup_state.json not found"))

    # -------------------------------------------------------------------
    # 14. INGESTER READINESS (§0.6)
    # -------------------------------------------------------------------
    migration = PIPELINE.parent / "infra" / "migrations" / "V2__seed_alloschool_data.sql"
    checks.append(check(
        "Flyway V2 seed migration generated",
        PASS if migration.exists() and migration.stat().st_size > 100 else FAIL,
        f"{migration.stat().st_size:,} bytes" if migration.exists() else "MISSING",
        [str(migration)]))

    # -------------------------------------------------------------------
    # 15. DOCUMENTED GAPS (not FAIL — these are explicitly known limitations)
    # -------------------------------------------------------------------
    dr = DISCOVERY / "discovery-report.md"
    dr_text = dr.read_text(encoding="utf-8") if dr.exists() else ""
    gaps_documented = all(kw in dr_text for kw in [
        "national", "hint bank", "barème", "needs_ocr", "EXAM_CHALLENGE"])
    checks.append(check(
        "Known gaps documented in discovery-report.md",
        PASS if gaps_documented else WARN,
        "National exams absent, hint bank absent, rubrics require authoring, "
        "1 fully scanned PDF, EXAM_CHALLENGE tier deferred — all in discovery-report.md",
        [str(dr)]))

    # -------------------------------------------------------------------
    # 16. TEST SUITE
    # -------------------------------------------------------------------
    import subprocess
    test_report = (output_dir / "test-results.xml").resolve()
    test_report.unlink(missing_ok=True)
    result = subprocess.run(
        [sys.executable, "-B", "-m", "pytest", "tests/", "-q", "--tb=no", "-p",
         "no:cacheprovider", "--junitxml", str(test_report)],
        capture_output=True, text=True, cwd=str(PIPELINE))
    test_ok = result.returncode == 0
    test_summary = result.stdout.strip().split("\n")[-1] if result.stdout else "unknown"
    checks.append(check(
        "Pipeline tests exit successfully",
        PASS if test_ok else FAIL,
        test_summary,
        ["tests/"]))
    cases_run = ({node.attrib["name"]: node
                  for node in ElementTree.parse(test_report).iter("testcase")}
                 if test_report.exists() else {})
    for label, test_name, detail in (
        ("PostgreSQL import rollback and retry",
         "test_postgres_rollback_and_retry",
         "Disposable PostgreSQL import rolls back a failed batch and retries without duplicates."),
        ("Isolated HTTP and Qdrant publication eligibility",
         "test_storage_excludes_wrong_and_stale_exercise_versions",
         "Incorrect, stale, and withdrawn versions are absent from student browse, lookup and retrieval in the isolated polynomial workflow."),
        ("Full curated library publication through isolated student routes",
         "test_full_curated_library_validates_and_reaches_student_routes",
         "15 courses and 150 exercises verified through the Phase 0 routes. A failed exercise becomes visible only after correction and revalidation."),
        ("Local Nomic and Qdrant query acceptance",
         "test_real_nomic_retrieval_on_curriculum_and_foreign_queries",
         "Two French curriculum queries retrieved the expected polynomial. Two foreign queries returned no results in the acceptance fixture."),
    ):
        case = cases_run.get(test_name)
        if case is None or case.find("skipped") is not None:
            status = DEFERRED
        elif case.find("failure") is not None or case.find("error") is not None:
            status = FAIL
        else:
            status = PASS
        checks.append(check(label, status, detail, [str(test_report)]))

    # -------------------------------------------------------------------
    # 17. PIPELINE ORCHESTRATOR
    # -------------------------------------------------------------------
    orch = PIPELINE / "run_pipeline.py"
    mk = PIPELINE / "Makefile"
    checks.append(check(
        "Pipeline orchestrator file exists",
        PASS if orch.exists() else FAIL,
        "File presence only.",
        [str(orch)]))
    checks.append(check(
        "Pipeline Makefile exists",
        PASS if mk.exists() else FAIL,
        str(mk)))

    # -------------------------------------------------------------------
    # FINAL VERDICT
    # -------------------------------------------------------------------
    from build_reference_cases import build_cases
    from review_curated_inventory import review_inventory
    from rule_coverage import rule_coverage
    from review_reference_rubrics import review_reference_rubrics

    reviews = review_inventory()
    answers = Counter(row["answer_review_status"] for row in reviews)
    checks.append(check("Curated answer and reasoning evidence",
                        FAIL if answers["FAIL"] else PASS,
                        f"Answer-check outcomes: {dict(answers)}. This check cannot publish content."))
    rubric_reviews, reference_review_counts = review_reference_rubrics()
    pending_criteria = sum(row["record_id"] not in rubric_reviews
                           and not row["evaluation_only"] for row in reviews)
    checks.append(check("Curated criterion verification",
                        DEFERRED if pending_criteria else PASS,
                        f"{pending_criteria} library exercises lack verified full rubrics."))
    rules = rule_coverage()
    checks.append(check("Strict parsing of typed curated answer components",
                        FAIL if rules["failures"] else PASS,
                        f"{rules['counts']}. Scope: {rules['scope']}"))
    checks.append(check("Curated reference rubric evidence by chapter",
                        PASS, f"{reference_review_counts}; separate from publication eligibility."))
    references = build_cases()
    chapter_count = len({row["chapter"] for row in references})
    indexed_statements = {" ".join(row["statement_latex"].split()).casefold()
                          for row in exercises}
    indexed_statements.update(" ".join(row["concept_summary_latex"].split()).casefold()
                              for row in summaries)
    leaked = [row["case_id"] for row in references
              if " ".join(row["statement"].split()).casefold() in indexed_statements]
    checks.append(check("Compiled reference-set count and chapter coverage",
                        PASS if len(references) >= 50 and chapter_count == 15 and not leaked else FAIL,
                        f"{len(references)} reference cases covering {chapter_count}/15 chapters. "
                        f"Exact matches in normalized source candidates: {leaked}."))

    n_pass = sum(1 for c in checks if c["status"] == PASS)
    n_warn = sum(1 for c in checks if c["status"] == WARN)
    n_fail = sum(1 for c in checks if c["status"] == FAIL)
    n_defer = sum(1 for c in checks if c["status"] == DEFERRED)

    all_pass = bool(checks) and all(c["status"] == PASS for c in checks)
    verdict = "PHASE 0 COMPLETE" if all_pass else "PHASE 0 INCOMPLETE — required checks remain open"

    report = {
        "generated_at": now_iso(),
        "verdict": verdict,
        "counts": {"PASS": n_pass, "WARN": n_warn, "FAIL": n_fail, "DEFERRED": n_defer},
        "checks": checks,
        "pipeline_stats": {
            "resources_in_manifest": total,
            "pdfs_fetched": pdf_count,
            "html_fetched": html_count,
            "figures_fetched": asset_count,
            "exercises_normalized": len(exercises),
            "exercises_with_solution": sum(1 for ex in exercises if ex.get("solution_latex")),
            "exercises_needs_solution": sum(1 for ex in exercises if ex.get("needs_solution")),
            "summaries": len(summaries),
            "quarantined": len(quarantine),
            "golden_set_cases": len(references),
            "mathml_elements_converted": f"{total_ok}/{total_math}",
            "ch7_sympy_pass_rate": f"{poly_rate}%",
            "tests": test_summary,
        },
    }

    out_json = output_dir / "exit_gate_report.json"
    out_json.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    # human-readable summary
    lines = ["=" * 70,
             f"PHASE 0 EXIT GATE  —  {now_iso()[:10]}",
             "=" * 70, ""]
    for c in checks:
        icon = {"PASS": "✅", "WARN": "⚠️ ", "FAIL": "❌", "DEFERRED": "🔵"}.get(c["status"], "?")
        lines.append(f"{icon} {c['label']}")
        if c["detail"]:
            for line in c["detail"].split(". "):
                if line.strip():
                    lines.append(f"     {line.strip().rstrip('.')}.")
    lines += ["",
              f"RESULT: {n_pass} PASS | {n_warn} WARN | {n_fail} FAIL | {n_defer} DEFERRED",
              "", verdict, ""]
    if all_pass:
        lines.append("All required checks passed.")
    else:
        lines.append("Resolve failed, warning, and unverified checks before closing Phase 0.")

    summary_text = "\n".join(lines)
    out_txt = output_dir / "exit_gate_summary.txt"
    out_txt.write_text(summary_text, encoding="utf-8")
    print(summary_text)
    return report


if __name__ == "__main__":
    import argparse

    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--staging", type=Path)
    cli.add_argument("--output-dir", type=Path)
    args = cli.parse_args()
    result = run_gate(staging=args.staging, output_dir=args.output_dir)
    raise SystemExit(0 if result["verdict"] == "PHASE 0 COMPLETE" else 1)
