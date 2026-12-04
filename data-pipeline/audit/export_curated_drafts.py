"""Export full-year curated content to a new, disposable draft staging folder."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE / "structurer"))

from compile_curated import compile_catalog
from review_reference_rubrics import review_reference_rubrics
from mapper import CHAPTERS


def compile_drafts():
    chapters = compile_catalog()
    rubric_reviews, _ = review_reference_rubrics()
    summaries, exercises = [], []
    if {item["chapter"] for item in chapters} != set(CHAPTERS):
        raise ValueError("Curated content must cover all 15 chapters")
    for item in chapters:
        number = item["chapter"]
        skill = CHAPTERS[number][1]
        library = [exercise for exercise in item["exercises"] if not exercise["evaluation_only"]]
        if len(library) < 10:
            raise ValueError(f"Chapter {number} has fewer than 10 library exercises")
        summaries.append({
            "record_id": f"curated-course-{number:02d}",
            "concept_summary_latex": item["course"],
            "chapter_ids": [number], "skill_codes": [skill],
            "source_sha256": item["source_sha256"], "publication_state": "DRAFT",
        })
        for exercise in library:
            review = rubric_reviews.get(exercise["record_id"])
            criteria = []
            for index, criterion in enumerate(exercise["criteria"]):
                authored = {**criterion, "description": criterion["scoring_guidance"],
                            "source": "AI_DRAFT"}
                if review:
                    evidence = review[index]
                    authored["applicability"] = evidence["applicability"]
                    authored["scoring_guidance"] = evidence["expected_evidence"]
                    if evidence["applicability"] == "SYMBOLIC":
                        authored["typed_verification_rule"] = evidence["rule"]
                criteria.append(authored)
            exercises.append({
                "record_id": f"curated-{exercise['record_id']}",
                "title": exercise["title"],
                "statement_latex": exercise["statement"],
                "solution_latex": exercise["worked_solution"],
                "chapter_ids": [number], "skill_codes": [skill],
                "origin": "AI_GENERATED", "in_program": True, "needs_review": True,
                "needs_solution": False, "needs_hint_authoring": True,
                "publication_state": "DRAFT", "total_points": exercise["total_points"],
                "source_url": f"workspace:curated/{exercise['source_file']}#{exercise['record_id']}",
                "source_sha256": exercise["source_sha256"],
                "generation_metadata": {"model": "GPT-6.2-Sol",
                                        "prompt_version": "phase0-curation-v1",
                                        "generated_at": None},
                "criteria": criteria,
            })
    return summaries, exercises


def export_drafts(destination: Path):
    summaries, exercises = compile_drafts()
    destination.mkdir(exist_ok=False)
    artifacts = {}
    for name, records in (("summaries.jsonl", summaries), ("exercises.jsonl", exercises)):
        raw = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in records).encode()
        (destination / name).write_bytes(raw)
        artifacts[name] = hashlib.sha256(raw).hexdigest()
    (destination / "build_manifest.json").write_text(
        json.dumps({"status": "complete", "sha256": artifacts}, sort_keys=True), encoding="utf-8")
    return len(summaries), len(exercises)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    summaries, exercises = export_drafts(args.destination)
    print(f"{summaries} course drafts and {exercises} exercise drafts exported.")
