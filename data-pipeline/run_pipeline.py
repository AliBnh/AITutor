"""
Phase 0 pipeline orchestrator: discovery verification -> fetch -> extract ->
normalize -> validate -> ingest -> index -> audit, with dry-run, chapter
filter, resume, and per-stage forced reprocessing.

Usage:
  python run_pipeline.py --dry-run
  python run_pipeline.py --stage fetch
  python run_pipeline.py --stage normalize
  python run_pipeline.py --chapter 7 --stage normalize --staging staging/chapter-07
  python run_pipeline.py --stage audit
  python run_pipeline.py --all
"""
import argparse
import subprocess
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PIPELINE = Path(__file__).resolve().parent
PY = sys.executable


def sh(cmd: list, cwd: Path = PIPELINE) -> int:
    print(f"$ {' '.join(str(c) for c in cmd)}", flush=True)
    return subprocess.call([str(c) for c in cmd], cwd=str(cwd))


def stage_discovery(dry: bool) -> int:
    if dry:
        print("[dry-run] would reconcile source inventory against cached hashes")
        return 0
    return sh([PY, "audit/reconcile_source_inventory.py", "--summary"])


def stage_fetch(dry: bool, chapter=None, force=False) -> int:
    """Bulk fetch of all PDFs + figures (resumable via registry)."""
    if dry:
        from scraper.url_map import load_manifest
        n = sum(1 for r in load_manifest()
                if r.get("resource_type") == "pdf_document"
                and (chapter is None or chapter in (r.get("chapter_ids") or [])))
        print(f"[dry-run] {n} PDF manifest entries and cached slide figure references; "
              f"force refresh={force}")
        return 0
    cmd = [PY, "scraper/bulk_fetch.py"]
    if chapter is not None:
        cmd.extend(["--chapter", chapter])
    if force:
        cmd.append("--force")
    return sh(cmd)


def stage_normalize(dry: bool, chapter=None, staging=None, registry=None) -> int:
    """Extraction + structuring + deduplication into staging."""
    cmd = [PY, "structurer/normalize.py"]
    if chapter is not None:
        cmd.extend(["--chapter", chapter])
    if staging is not None:
        cmd.extend(["--staging", staging])
    if registry is not None:
        cmd.extend(["--registry", registry])
    if dry:
        print(f"[dry-run] {' '.join(map(str, cmd))}")
        return 0
    return sh(cmd)


def stage_sympy(dry: bool) -> int:
    """SymPy gate over normalized exercises."""
    if dry:
        print("[dry-run] would run audit/sympy gate over staging/normalized/exercises.jsonl")
        return 0
    return sh([PY, "audit/audit_report.py"])  # includes sympy gate + coverage


def stage_golden(dry: bool) -> int:
    if dry:
        print("[dry-run] would build the criterion-marked set from isolated reference data")
        return 0
    return sh([PY, "audit/build_reference_cases.py",
               "--output", "audit/curated_reference_set.jsonl"])


def stage_ingest(dry: bool) -> int:
    """PostgreSQL seed SQL + live ingest when DATABASE_URL is set."""
    if dry:
        print("[dry-run] would generate V2__seed_alloschool_data.sql "
              "and ingest into PostgreSQL if DATABASE_URL is set")
        return 0
    return sh([PY, "ingester/db_ingester.py"])


def stage_index(dry: bool) -> int:
    """Qdrant indexing (fails closed without an embedder)."""
    if dry:
        print("[dry-run] would rebuild the Qdrant draft-preview collection "
              "(requires the embedding model)")
        return 0
    return sh([PY, "ingester/qdrant_ingester.py"])


def stage_minio(dry: bool) -> int:
    if dry:
        print("[dry-run] would upload raw objects to MinIO")
        return 0
    return sh([PY, "ingester/minio_ingester.py"])


def stage_audit(dry: bool) -> int:
    if dry:
        print("[dry-run] would produce audit/exit_gate_report.json and verify the Phase 0 gate")
        return 0
    return sh([PY, "audit/exit_gate.py"])


STAGES = {
    "discovery": stage_discovery,
    "fetch": stage_fetch,
    "normalize": stage_normalize,
    "sympy": stage_sympy,
    "golden": stage_golden,
    "ingest": stage_ingest,
    "index": stage_index,
    "minio": stage_minio,
    "audit": stage_audit,
}


def main():
    ap = argparse.ArgumentParser(description="Phase 0 data pipeline orchestrator")
    ap.add_argument("--stage", choices=list(STAGES) + ["all"], default=None)
    ap.add_argument("--all", action="store_true", dest="run_all")
    ap.add_argument("--resume-from", choices=list(STAGES),
                    help="continue the ordered pipeline from an explicitly chosen stage")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--chapter", type=int, choices=range(1, 16))
    ap.add_argument("--staging", type=Path, help="separate output for the normalize stage")
    ap.add_argument("--registry", type=Path, help="alternate registry for the normalize stage")
    ap.add_argument("--force-stage", action="store_true",
                    help="re-run even if registry says SUCCEEDED (fetch stage)")
    args = ap.parse_args()

    if not args.stage and not args.run_all and args.resume_from is None:
        ap.print_help()
        return 1

    order = ["discovery", "fetch", "normalize", "sympy", "golden", "ingest", "index", "minio", "audit"]

    if args.resume_from is not None and (args.stage is not None or args.run_all):
        ap.error("--resume-from cannot be combined with --stage or --all")
    all_stages = args.run_all or args.stage == "all" or args.resume_from is not None
    if args.chapter is not None and (all_stages or args.stage not in {"fetch", "normalize"}):
        ap.error("--chapter is supported for the fetch and normalize stages")
    if (args.staging is not None or args.registry is not None) and (all_stages or args.stage != "normalize"):
        ap.error("--staging and --registry are supported for the normalize stage")
    if args.chapter is not None and args.stage == "normalize" and args.staging is None:
        ap.error("chapter normalization requires a separate --staging directory")
    if args.force_stage and (all_stages or args.stage != "fetch"):
        ap.error("--force-stage is supported only for the fetch stage")

    selected = order[order.index(args.resume_from):] if args.resume_from else (
        order if all_stages else [args.stage]
    )
    for name in selected:
        if all_stages:
            print(f"\n===== STAGE {name.upper()} =====")
        if name == "fetch":
            rc = stage_fetch(args.dry_run, args.chapter, args.force_stage)
        elif name == "normalize":
            rc = stage_normalize(args.dry_run, args.chapter, args.staging, args.registry)
        else:
            rc = STAGES[name](args.dry_run)
        if rc:
            print(f"Stage {name} stopped with status {rc}.")
            return rc
    return 0


if __name__ == "__main__":
    sys.exit(main())
