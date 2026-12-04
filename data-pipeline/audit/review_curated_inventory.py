"""Audit exact answer and reasoning evidence without granting publication."""
import json

from compile_curated import BASE, compile_catalog
from crosscheck_curated_answers import answer_checks


def review_inventory():
    readings = json.loads((BASE / "solution_reviews.json").read_text(encoding="utf-8-sig"))
    checks = answer_checks()
    if checks.keys() & readings.keys():
        raise ValueError("Duplicate review type for a problem")
    catalog = compile_catalog()
    reviewed = json.loads((BASE / "review_sources.json").read_text(encoding="utf-8"))
    if {str(item["chapter"]): item["source_sha256"] for item in catalog} != reviewed:
        raise ValueError("Curated source changed after review. Revalidate the affected chapters.")
    ids = {record["record_id"] for chapter in catalog for record in chapter["exercises"]}
    if set(checks) | set(readings) != ids:
        raise ValueError("Problem and review inventories differ")
    rows = []
    for chapter in catalog:
        for problem in chapter["exercises"]:
            key = problem["record_id"]
            rows.append({
                "record_id": key, "chapter": chapter["chapter"],
                "evaluation_only": problem["evaluation_only"],
                "check": "exact_answer" if key in checks else "reasoning_note",
                "answer_review_status": ("PASS" if checks[key] else "FAIL")
                                        if key in checks else "NOTE_RECORDED",
                "notes": readings.get(key),
                "source_sha256": problem["source_sha256"],
                "criterion_verification": "PENDING",
                "publication_state": "DRAFT",
            })
    return rows


if __name__ == "__main__":
    rows = review_inventory()
    print(json.dumps(rows, ensure_ascii=True, indent=2))
    raise SystemExit(int(any(row["answer_review_status"] == "FAIL" for row in rows)))
