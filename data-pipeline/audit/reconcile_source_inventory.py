"""Reconcile every known resource with cached raw evidence and exclusions."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import sqlite3

from chapter_inventory import PIPELINE, load_records

EXPECTED_TYPES = {"pdf_document": ".pdf", "html_mathml_document": ".html"}


def reconcile():
    resources = load_records(PIPELINE / "discovery" / "resource-manifest.jsonl")
    db = (PIPELINE / "state" / "registry.sqlite3").as_uri()
    with sqlite3.connect(f"{db}?mode=ro", uri=True) as connection:
        rows = connection.execute(
            "SELECT resource_id, sha256, evidence_path FROM snapshots"
        ).fetchall()
        # A content digest can be shared by several source URLs. Fetch jobs
        # preserve each resource association even when snapshots deduplicate bytes.
        fetches = connection.execute("""
            SELECT resource_id, output_hash, output_path FROM stage_jobs
             WHERE stage = 'fetch' AND status = 'SUCCEEDED'
        """).fetchall()
    exclusions = json.loads((PIPELINE / "curated" / "source_exclusions.json")
                            .read_text(encoding="utf-8-sig"))
    snapshots = defaultdict(set)
    for resource_id, digest, name in rows + fetches:
        if resource_id and name:
            snapshots[resource_id].add((digest, PIPELINE / name))
    evidence = []
    identifiers = set()
    for resource in resources:
        identifier = resource["resource_id"]
        if identifier in identifiers:
            raise ValueError(f"Duplicate resource identifier: {identifier}")
        identifiers.add(identifier)
        kind = resource["resource_type"]
        files = []
        quarantined = []
        if kind == "premium_video":
            status = "EXCLUDED_PREMIUM_VIDEO"
        elif kind == "youtube_video":
            status = "OPTIONAL_VIDEO_REFERENCE"
        elif kind in EXPECTED_TYPES:
            for digest, file in sorted(snapshots[identifier]):
                if file.suffix.lower() != EXPECTED_TYPES[kind] or not file.is_file():
                    continue
                if hashlib.sha256(file.read_bytes()).hexdigest() == digest:
                    files.append(file.relative_to(PIPELINE).as_posix())
                    if digest in exclusions:
                        quarantined.append(exclusions[digest]["evidence"])
            status = ("RAW_HASH_VERIFIED_QUARANTINED" if quarantined
                      else "RAW_HASH_VERIFIED" if files else "PENDING_RAW_EVIDENCE")
        else:
            status = "PENDING_CLASSIFICATION"
        evidence.append({"id": identifier, "kind": kind, "status": status,
                         "source_url": resource["source_url"], "verified_files": sorted(set(files)),
                         "quarantine_evidence": sorted(set(quarantined))})
    return {"counts": dict(Counter(row["status"] for row in evidence)),
            "resources": evidence}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--summary", action="store_true")
    args = cli.parse_args()
    report = reconcile()
    print(json.dumps(report["counts"] if args.summary else report, indent=2))
