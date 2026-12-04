"""
Normalize driver: runs extraction + structuring over all raw content.

Stage order (per storage-map): raw -> extracted -> normalized.
Every source goes through: clean -> structure -> tag -> dedup -> validate.
Valid records land in staging/normalized/; failures in quarantine/.
Each run rebuilds normalized records from the manifest and raw snapshots.
"""
import hashlib
from datetime import datetime, timezone
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PIPELINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PIPELINE / "structurer"))
sys.path.insert(0, str(PIPELINE / "cleaner"))
sys.path.insert(0, str(PIPELINE / "state"))

from mapper import (SCHEMA_VERSION, STAGING, CHAPTERS, map_mathml_slide,
                    map_pdf, seed_chapters_and_skills, write_jsonl, atomic_write_text, now_iso)
from dedup import Deduplicator
from validator import validate_record

EXTRACT_VERSION = "extract-1.0"
NORM_VERSION = SCHEMA_VERSION
RAW = PIPELINE / "raw"
QUARANTINE = PIPELINE / "quarantine"
QUARANTINE.mkdir(parents=True, exist_ok=True)

from url_registry import Registry


def load_manifest():
    return [json.loads(l) for l in (PIPELINE / "discovery" / "resource-manifest.jsonl")
            .read_text(encoding="utf-8").splitlines() if l.strip()]


def snapshot_by_resource(reg: Registry) -> dict:
    """Map resource and file type to the latest snapshot for that type."""
    rows = reg.conn.execute(
        """SELECT s.resource_id, s.evidence_path, s.sha256, s.fetched_at
           FROM snapshots s
           WHERE s.resource_id IS NOT NULL
           ORDER BY s.fetched_at, s.sha256"""
    ).fetchall()
    out = {}
    for r in rows:
        if r["evidence_path"]:
            key = (r["resource_id"], Path(r["evidence_path"]).suffix.lower())
            out[key] = {"path": r["evidence_path"], "sha": r["sha256"]}
    return out


def set_source_metadata(records, path, registry):
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    snapshot = registry.conn.execute(
        "SELECT fetched_at FROM snapshots WHERE sha256 = ?", (digest,)
    ).fetchone()
    source_time = snapshot["fetched_at"] if snapshot else datetime.fromtimestamp(
        path.stat().st_mtime, timezone.utc
    ).isoformat()
    for record in records:
        if record.get("record_type") in {"course_summary", "exercise"}:
            record["acquisition_timestamp"] = source_time
            record["source_sha256"] = digest
        if record.get("record_type") == "course_summary":
            record["last_updated_at"] = source_time


def main(*, chapter=None, staging=None, registry_path=None):
    if chapter is not None and (chapter not in CHAPTERS or staging is None):
        raise ValueError("Chapter builds require a chapter in 1..15 and a separate staging directory")
    if staging is not None:
        staging = Path(staging).resolve()
        if staging == STAGING.resolve():
            raise ValueError("Explicit staging must be separate from the canonical build")
        staging.mkdir(parents=True, exist_ok=True)
    stage_dir = staging if staging is not None else STAGING

    def write_records(name, records):
        if staging is None:
            return write_jsonl(name, records)
        atomic_write_text(stage_dir / name, "".join(
            json.dumps(record, ensure_ascii=False) + "\n" for record in records
        ))

    reg = Registry(registry_path) if registry_path is not None else Registry()
    manifest = sorted(load_manifest(), key=lambda resource: resource["resource_id"])
    if chapter is not None:
        manifest = [row for row in manifest if chapter in (row.get("chapter_ids") or [])]
    snaps = snapshot_by_resource(reg)
    exclusions_path = Path(__file__).resolve().parents[1] / "curated" / "source_exclusions.json"
    exclusions = json.loads(exclusions_path.read_text(encoding="utf-8-sig")) \
        if exclusions_path.exists() else {}
    excluded_resources = {rid: reason for reason in exclusions.values()
                          for rid in reason["resources"]}
    print(f"Resources with snapshots: {len(snaps)}")

    # ---------------------------------------------------------------
    # 1. Seeds: chapters + skills
    # ---------------------------------------------------------------
    chapters, skills = seed_chapters_and_skills()
    print(f"Seeded {len(chapters)} chapters, {len(skills)} skills")

    # ---------------------------------------------------------------
    # 2. HTML MathML slides -> summaries + exercises
    # ---------------------------------------------------------------
    all_summaries, all_exercises, all_quarantine = [], [], []
    slides = [r for r in manifest if r.get("resource_type") == "html_mathml_document"]
    print(f"Mapping {len(slides)} MathML slide documents...")
    for r in slides:
        rid = r["resource_id"]
        snap = snaps.get((rid, ".html"))
        html_path = PIPELINE / snap["path"] if snap else None
        if html_path is None or not html_path.exists():
            # fallback to discovery/evidence cache
            import hashlib as _h
            key = _h.sha256(r["source_url"].encode()).hexdigest()[:20]
            alt = PIPELINE / "discovery" / "evidence" / f"{key}.html"
            if alt.exists():
                html_path = alt
            else:
                all_quarantine.append({"resource_id": rid, "reason": "no_raw_html"})
                continue
        records = map_mathml_slide(r, html_path, r["source_url"])
        set_source_metadata(records, html_path, reg)
        for rec in records:
            if rec.get("record_type") == "course_summary":
                all_summaries.append(rec)
            elif rec.get("record_type") == "exercise":
                all_exercises.append(rec)

    print(f"  slide summaries: {len(all_summaries)}, slide exercises: {len(all_exercises)}")

    # ---------------------------------------------------------------
    # 3. PDFs -> exercises / summaries / devoirs
    # ---------------------------------------------------------------
    pdfs = [r for r in manifest if r.get("resource_type") == "pdf_document"]
    mapped_pdfs = 0
    pdf_exercises = []
    print(f"Mapping {len(pdfs)} PDF resources...")
    for r in pdfs:
        rid = r["resource_id"]
        snap = snaps.get((rid, ".pdf"))
        exclusion = exclusions.get(snap["sha"]) if snap else excluded_resources.get(rid)
        if exclusion:
            all_quarantine.append({"resource_id": rid, "reason": exclusion["reason"],
                                   "evidence": exclusion["evidence"]})
            continue
        pdf_path = PIPELINE / snap["path"] if snap else None
        if pdf_path is None or not pdf_path.is_file():
            all_quarantine.append({"resource_id": rid, "reason": "no_raw_pdf"})
            continue
        mapped_pdfs += 1
        try:
            records = map_pdf(r, pdf_path, r["source_url"],
                              r.get("chapter_ids") or [])
        except Exception as e:
            all_quarantine.append({"resource_id": rid, "reason": f"map_error: {str(e)[:200]}"})
            continue
        set_source_metadata(records, pdf_path, reg)
        for rec in records:
            if rec.get("record_type") == "course_summary":
                all_summaries.append(rec)
            elif rec.get("record_type") == "exercise":
                pdf_exercises.append(rec)
            elif rec.get("record_type") == "quarantine_note":
                all_quarantine.append({"resource_id": rid, **{k: v for k, v in rec.items()
                                                               if k != "record_type"}})
    print(f"  PDFs mapped: {mapped_pdfs}, PDF exercises: {len(pdf_exercises)}")
    all_exercises.extend(pdf_exercises)

    # ---------------------------------------------------------------
    # 4. Dedup + validate + finalize
    # ---------------------------------------------------------------
    dedup = Deduplicator()
    final_exercises = []
    dup_count = invalid_count = 0
    for ex in all_exercises:
        v = validate_record(ex)
        if not v["valid"]:
            invalid_count += 1
            all_quarantine.append({"record_id": ex["record_id"],
                                   "reason": v.get("quarantine_reason"),
                                   "errors": v["errors"]})
            reg.record_finding(ex["record_id"], "exercise", "schema_validation",
                               "FAIL", json.dumps(v["errors"], ensure_ascii=False)[:500])
            continue
        primary_chapter = (ex.get("chapter_ids") or [0])[0]
        d = dedup.check(ex["record_id"], primary_chapter, ex.get("statement_latex", ""))
        if d["is_duplicate"]:
            dup_count += 1
            all_quarantine.append({"record_id": ex["record_id"],
                                   "reason": "duplicate_statement",
                                   "duplicate_of": d["duplicate_of"],
                                   "source_url": ex.get("source_url"),
                                   "source_sha256": ex.get("source_sha256"),
                                   "locator": ex.get("locator")})
            continue
        reg.record_finding(ex["record_id"], "exercise", "schema_validation", "PASS")
        final_exercises.append(ex)

    # summaries: validate only (no dedup — one per source is intended)
    final_summaries = []
    for s in all_summaries:
        v = validate_record(s)
        if v["valid"]:
            final_summaries.append(s)
        else:
            invalid_count += 1
            all_quarantine.append({"record_id": s.get("record_id"),
                                   "reason": v.get("quarantine_reason"),
                                   "errors": v["errors"]})

    # skill_codes repair: exercises from cross-chapter devoirs get all skills? No —
    # they stay unmapped until question-level curation; mark needs_review
    for ex in final_exercises:
        if not ex.get("skill_codes"):
            ex["skill_codes"] = ["CROSS_CHAPTER"]
            ex["needs_review"] = True

    completion = stage_dir / "build_manifest.json"
    atomic_write_text(completion, '{"status":"writing"}')
    write_records("chapters.jsonl", chapters)
    write_records("skills.jsonl", skills)
    write_records("exercises.jsonl", final_exercises)
    write_records("summaries.jsonl", final_summaries)
    write_records("quarantine.jsonl", all_quarantine)
    dedup_path = stage_dir / "dedup_state.json" if staging is not None else PIPELINE / "state" / "dedup_state.json"
    atomic_write_text(dedup_path,
                      json.dumps({"seen": dedup.seen, "groups": dedup.groups},
                                 ensure_ascii=False, indent=2))

    # audit finding counts per chapter
    by_chapter = {}
    for ex in final_exercises:
        for cid in ex.get("chapter_ids") or ["cross"]:
            by_chapter[cid] = by_chapter.get(cid, 0) + 1

    stats = {
        "timestamp": now_iso(),
        "schema_version": SCHEMA_VERSION,
        "chapters_seeded": len(chapters),
        "skills_seeded": len(skills),
        "summaries": len(final_summaries),
        "exercises_total_extracted": len(all_exercises),
        "exercises_duplicates": dup_count,
        "exercises_invalid": invalid_count,
        "exercises_final": len(final_exercises),
        "quarantined": len(all_quarantine),
        "exercises_per_chapter": by_chapter,
    }
    (stage_dir / "normalize_stats.json").write_text(
        json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    artifacts = ("chapters.jsonl", "skills.jsonl", "exercises.jsonl",
                 "summaries.jsonl", "quarantine.jsonl")
    atomic_write_text(completion, json.dumps({
        "status": "complete",
        "chapter_filter": chapter,
        "sha256": {name: hashlib.sha256((stage_dir / name).read_bytes()).hexdigest()
                   for name in artifacts},
    }, sort_keys=True))
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    reg.close()
    return stats


if __name__ == "__main__":
    import argparse

    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--chapter", type=int, choices=range(1, 16))
    cli.add_argument("--staging", type=Path)
    cli.add_argument("--registry", type=Path)
    args = cli.parse_args()
    if args.chapter is not None and args.staging is None:
        cli.error("--chapter requires --staging")
    main(chapter=args.chapter, staging=args.staging, registry_path=args.registry)
