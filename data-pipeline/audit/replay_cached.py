"""Repeat an offline normalization run with a disposable copy of registry state."""
import argparse
import json
from pathlib import Path
import sqlite3
import sys

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE / "structurer"))

from normalize import main as normalize


def replay(destination, chapter=None):
    destination = destination.resolve()
    # A new directory prevents overwriting prior evidence or canonical staging.
    destination.mkdir(exist_ok=False)
    registry = destination / "registry.sqlite3"
    source = PIPELINE / "state" / "registry.sqlite3"
    with sqlite3.connect(source.as_uri() + "?mode=ro", uri=True) as original:
        with sqlite3.connect(registry) as copy:
            original.backup(copy)

    staging = destination / "staging"
    manifest = staging / "build_manifest.json"
    first_stats = normalize(chapter=chapter, staging=staging, registry_path=registry)
    first = manifest.read_bytes()
    normalize(chapter=chapter, staging=staging, registry_path=registry)
    if first != manifest.read_bytes():
        raise RuntimeError("Normalized artifacts changed between equivalent runs")
    return {"replay": "PASS", "chapter_filter": chapter,
            "exercises": first_stats["exercises_final"],
            "summaries": first_stats["summaries"],
            "quarantined": first_stats["quarantined"],
            "artifact_hashes": json.loads(first)["sha256"]}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("destination", type=Path)
    cli.add_argument("--chapter", type=int, choices=range(1, 16))
    args = cli.parse_args()
    result = replay(args.destination, args.chapter)
    (args.destination / "replay_report.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
