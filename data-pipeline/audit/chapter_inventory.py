"""Report chapter inventory from cached evidence without claiming publication readiness."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sqlite3

PIPELINE = Path(__file__).resolve().parents[1]
VIDEO_TYPES = {"premium_video", "youtube_video"}


def load_records(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()]


def chapter_inventory(staging):
    manifest = load_records(PIPELINE / "discovery" / "resource-manifest.jsonl")
    exercises = load_records(staging / "exercises.jsonl")
    summaries = load_records(staging / "summaries.jsonl")
    registry = (PIPELINE / "state" / "registry.sqlite3").as_uri()
    with sqlite3.connect(f"{registry}?mode=ro", uri=True) as connection:
        snapshots = connection.execute(
            "SELECT resource_id, evidence_path FROM snapshots"
        ).fetchall()
    cached = {rid for rid, path in snapshots if path and
              Path(path).suffix.lower() in {".pdf", ".html"} and
              (PIPELINE / path).is_file()}
    counts = Counter(r.get("resource_type") for r in manifest)
    chapters = []
    for number in range(1, 16):
        rows = [r for r in manifest if number in (r.get("chapter_ids") or [])
                and r.get("resource_type") not in VIDEO_TYPES]
        candidates = [r for r in exercises if number in (r.get("chapter_ids") or [])]
        chapter_summaries = [
            r for r in summaries if any(c.startswith(f"CH{number}_")
                                        for c in r.get("skill_codes", []))
        ]
        chapters.append({
            "chapter": number,
            "non_video_resources": len(rows),
            "resources_with_local_snapshot": sum(r["resource_id"] in cached for r in rows),
            "summary_candidates": len(chapter_summaries),
            "exercise_candidates": len(candidates),
            "exercise_candidates_with_solution_text": sum(
                bool(r.get("solution_latex")) for r in candidates),
        })
    return {"premium_videos_excluded": counts["premium_video"],
            "optional_youtube_references": counts["youtube_video"],
            "chapter_inventory": chapters}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path,
                        default=PIPELINE / "staging" / "normalized" / "norm-0.3")
    args = parser.parse_args()
    print(json.dumps(chapter_inventory(args.staging), indent=2))

