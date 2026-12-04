"""Build evaluation cases from explicit reference marks and draft rubrics."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from compile_curated import BASE, compile_chapter


VARIANTS = ("correct", "alternative", "partial", "incorrect", "provisional")


def build_cases(base=BASE):
    exercises = {
        exercise["record_id"]: exercise
        for path in base.glob("ch*.md")
        for exercise in compile_chapter(path)["exercises"]
    }
    references = json.loads((base / "reference_cases.json").read_text(encoding="utf-8-sig"))
    output = []
    for exercise_id, variants in sorted(references.items()):
        exercise = exercises[exercise_id]
        if Counter(case[0] for case in variants) != Counter(VARIANTS):
            raise ValueError(f"Expected one case per variant for {exercise_id}")
        rubric = exercise["criteria"]
        rubric_digest = hashlib.sha256(json.dumps(
            rubric, sort_keys=True, ensure_ascii=False
        ).encode("utf-8")).hexdigest()
        for variant, working, points in variants:
            if not working.strip() or len(points) != len(rubric):
                raise ValueError(f"Incomplete reference marks: {exercise_id}/{variant}")
            for score, criterion in zip(points, rubric, strict=True):
                if score is None and variant == "provisional":
                    continue
                if type(score) is not int or not 0 <= score <= criterion["allocated_points"]:
                    raise ValueError(f"Invalid criterion mark: {exercise_id}/{variant}")
            total = None if None in points else sum(points)
            maximum = exercise["total_points"]
            if (variant in ("correct", "alternative") and total != maximum
                    or variant == "partial" and not 0 < total < maximum
                    or variant == "incorrect" and total == maximum
                    or variant == "provisional" and total is not None):
                raise ValueError(f"Outcome disagrees with marks: {exercise_id}/{variant}")
            output.append({
                "case_id": f"{exercise_id}:{variant}",
                "group_id": exercise_id,
                "split": "held_out",
                "scope": "initial_curated_reference_set",
                "chapter": exercise["chapter"],
                "statement": exercise["statement"],
                "working": working,
                "rubric_sha256": rubric_digest,
                "source_sha256": exercise["source_sha256"],
                "expected_criteria": [
                    {"step_number": item["step_number"], "points": score}
                    for item, score in zip(rubric, points, strict=True)
                ],
                "expected_total": total,
                "expected_status": "PROVISIONAL" if variant == "provisional" else "FINAL",
            })
    extra_path = base / "reference_extra.json"
    for identifier, item in sorted(json.loads(
        extra_path.read_text(encoding="utf-8-sig")
    ).items()):
        rubric = item["criteria"]
        marks = item["marks"]
        if (identifier in exercises or len(rubric) != len(marks)
                or not rubric or not all(isinstance(label, str) and label.strip() for label in rubric)
                or not all(type(score) is int and score in (0, 1) for score in marks)
                or not 1 <= item["chapter"] <= 15):
            raise ValueError(f"Invalid standalone reference: {identifier}")
        fingerprint = " ".join(item["statement"].split()).casefold()
        if any(" ".join(record["statement"].split()).casefold() == fingerprint
               for record in exercises.values()):
            raise ValueError(f"Standalone reference duplicates library content: {identifier}")
        output.append({
            "case_id": identifier + ":standalone",
            "group_id": identifier,
            "split": "held_out", "scope": "chapter_breadth",
            "chapter": item["chapter"], "statement": item["statement"],
            "working": item["working"],
            "rubric": [{"step_number": i, "scoring_guidance": criterion,
                        "allocated_points": 1} for i, criterion in enumerate(rubric, 1)],
            "expected_criteria": [{"step_number": i, "points": score}
                                  for i, score in enumerate(marks, 1)],
            "expected_total": sum(marks), "expected_status": "FINAL",
        })
    return output


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output", type=Path)
    args = cli.parse_args()
    cases = build_cases()
    content = "".join(json.dumps(case, ensure_ascii=True) + "\\n" for case in cases)
    if args.output is not None:
        args.output.write_text(content, encoding="utf-8")
        print(f"Wrote {len(cases)} reference cases to {args.output}")
    else:
        print(content, end="")
