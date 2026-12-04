from collections import Counter
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "audit"))

from build_reference_cases import build_cases
from compile_curated import compile_catalog


def test_gap_chapters_have_balanced_candidate_material():
    chapters = {
        chapter["chapter"]: chapter
        for chapter in compile_catalog() if chapter["chapter"] in {2, 3, 4, 14}
    }
    assert set(chapters) == {2, 3, 4, 14}
    assert all(sum(not item["evaluation_only"] for item in chapter["exercises"]) >= 10
               for chapter in chapters.values())
    assert all(chapter["course"].strip() for chapter in chapters.values())
    assert all(exercise["publication_state"] == "DRAFT"
               for chapter in chapters.values() for exercise in chapter["exercises"])


def test_initial_reference_set_is_grouped_and_provisional_has_no_total():
    cases = build_cases()
    assert len(cases) == 61
    assert len({case["case_id"] for case in cases}) == 61
    assert {item["record_id"] for chapter in compile_catalog()
            for item in chapter["exercises"] if item["evaluation_only"]} == {
        case["group_id"] for case in cases if case["scope"] == "initial_curated_reference_set"
    }
    assert Counter(case["expected_status"] for case in cases) == {
        "FINAL": 51, "PROVISIONAL": 10,
    }
    assert Counter(Counter(case["group_id"] for case in cases).values()) == {5: 10, 1: 11}
    assert {case["chapter"] for case in cases} == set(range(1, 16))
    assert all(case["expected_total"] is None
               for case in cases if case["expected_status"] == "PROVISIONAL")


def test_evaluation_items_are_excluded_from_draft_index():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ingester"))
    from qdrant_ingester import build_records

    text = "Déterminer le polynôme et justifier chaque égalité intermédiaire."
    ordinary = {"record_id": "library", "statement_latex": text}
    reserved = {**ordinary, "record_id": "reserved", "evaluation_only": True}
    summary = {"record_id": "reserved-summary", "concept_summary_latex": text,
               "evaluation_only": True}
    assert [row["point_id"] for row in build_records([summary], [ordinary, reserved])] == [
        "library"
    ]


def test_each_current_curated_problem_has_answer_evidence_but_stays_draft():
    from review_curated_inventory import review_inventory

    reviewed = review_inventory()
    assert len(reviewed) == 160
    assert Counter(row["answer_review_status"] for row in reviewed) == {
        "PASS": 131, "NOTE_RECORDED": 29,
    }
    assert all(row["criterion_verification"] == "PENDING"
               and row["publication_state"] == "DRAFT" for row in reviewed)


def test_reference_rubric_evidence_includes_numeric_and_symbolic_chapters_without_publishing(tmp_path):
    from export_curated_drafts import export_drafts
    import json

    staging = tmp_path / "staging"
    assert export_drafts(staging) == (15, 150)
    items = [json.loads(line) for line in (staging / "exercises.jsonl").read_text(
        encoding="utf-8").splitlines()]
    symbolic = Counter(item["chapter_ids"][0] for item in items
                       for criterion in item["criteria"] if criterion.get("applicability") == "SYMBOLIC")
    assert set(symbolic) == set(range(1, 16))
    assert symbolic[7] == 32 and symbolic[10] == 25
    assert all(item["publication_state"] == "DRAFT" for item in items)
    assert all(criterion.get("typed_verification_rule") for item in items
               for criterion in item["criteria"] if criterion.get("applicability") == "SYMBOLIC")
