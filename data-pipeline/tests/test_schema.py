"""Every Pydantic model: valid + invalid cases."""
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "structurer"))

import pytest
from pydantic import ValidationError

from schema import (ScrapedChapter, ScrapedSkill, ScrapedCourseSummary,
                    ScrapedExercise, ScrapedHint, ScrapedFigure, DifficultyLevel,
                    ExerciseOrigin)
from validator import validate_record, check_rubric_total
from difficulty_tagger import tag_difficulty
from program_tagger import is_in_program
from rubric_extractor import extract_rubric_candidates
from hint_extractor import extract_hints


NOW = datetime.now(timezone.utc)


# ---------------------------------------------------------------- chapters
def test_chapter_valid():
    ch = ScrapedChapter(title="Les polynômes", semester=1, order_index=7)
    assert ch.order_index == 7


@pytest.mark.parametrize("bad", [
    {"title": "x", "semester": 3, "order_index": 7},      # invalid semester
    {"title": "x", "semester": 1, "order_index": 16},      # out of range
    {"title": "x", "semester": 1, "order_index": 0},       # below range
    {"semester": 1, "order_index": 7},                    # missing title
])
def test_chapter_invalid(bad):
    with pytest.raises(ValidationError):
        ScrapedChapter(**bad)


# ---------------------------------------------------------------- skills
def test_skill_valid():
    sk = ScrapedSkill(code="CH7_POLYNOMIALS", name="Les polynômes",
                      chapter_order_indices=[7])
    assert sk.in_program is True


def test_skill_invalid_code():
    with pytest.raises(ValidationError):
        ScrapedSkill(code="7-poly", name="x", chapter_order_indices=[7])


def test_skill_requires_chapter():
    with pytest.raises(ValidationError):
        ScrapedSkill(code="A", name="x", chapter_order_indices=[])


# ---------------------------------------------------------------- summaries
def test_summary_valid():
    s = ScrapedCourseSummary(
        skill_codes=["CH7_POLYNOMIALS"],
        concept_summary_latex="Un polynôme de degré n s'écrit sous forme canonique.",
        last_updated_at=NOW)
    assert s.origin == ExerciseOrigin.IMPORTED


def test_summary_too_short():
    with pytest.raises(ValidationError):
        ScrapedCourseSummary(skill_codes=["A"], concept_summary_latex="x",
                             last_updated_at=NOW)


def test_summary_requires_skill():
    with pytest.raises(ValidationError):
        ScrapedCourseSummary(skill_codes=[], concept_summary_latex="long enough text here",
                             last_updated_at=NOW)


# ---------------------------------------------------------------- exercises
def _valid_exercise(**over):
    base = dict(
        skill_codes=["CH7_POLYNOMIALS"], title="Exercice 1 — factorisation",
        statement_latex="Factoriser le polynôme $x^2 - 1$",
        solution_latex="$(x-1)(x+1)$",
        difficulty=DifficultyLevel.FOUNDATIONAL,
        source_url="https://www.alloschool.com/element/1",
        chapter_ids=[7], language="fr",
    )
    base.update(over)
    return ScrapedExercise(**base)


def test_exercise_valid():
    ex = _valid_exercise()
    assert ex.in_program is True
    assert ex.origin == ExerciseOrigin.IMPORTED
    assert ex.needs_hint_authoring is True  # default: no hint bank on source


def test_exercise_empty_statement_rejected():
    with pytest.raises(ValidationError):
        _valid_exercise(statement_latex="x")


def test_exercise_short_title_rejected():
    with pytest.raises(ValidationError):
        _valid_exercise(title="ab")


def test_exercise_no_skills_rejected():
    with pytest.raises(ValidationError):
        _valid_exercise(skill_codes=[])


def test_exercise_no_chapter_ok_cross_chapter():
    # Cross-chapter exercises (devoirs) are valid with empty chapter_ids
    ex = _valid_exercise(chapter_ids=[])
    assert ex.chapter_ids == []


# ---------------------------------------------------------------- hints
def test_hint_level_ordering():
    h = ScrapedHint(step_order=2, hint_type="METHOD_HINT", content_latex="Utiliser l'identité remarquable")
    assert h.hint_type.value == "METHOD_HINT"


def test_hint_invalid_level():
    with pytest.raises(ValidationError):
        ScrapedHint(step_order=4, hint_type="FIRST_STEP_START", content_latex="x")


# ---------------------------------------------------------------- figures
def test_figure_valid():
    f = ScrapedFigure(figure_id="abc123def456", source_url="https://example.com/img.jpg",
                     required=True)
    assert f.required is True


# ---------------------------------------------------------------- tags
def test_difficulty_exam_challenge():
    assert tag_difficulty("x", "devoir_or_exam") == DifficultyLevel.EXAM_CHALLENGE


def test_difficulty_proof_is_advanced():
    assert tag_difficulty("Démontrer que le triangle est isocèle.") == DifficultyLevel.ADVANCED


def test_difficulty_simple_is_foundational():
    assert tag_difficulty("Donner le degré du polynôme suivant.") == DifficultyLevel.FOUNDATIONAL


def test_in_program_boundary():
    assert is_in_program("Résoudre $x^2 - 1 = 0$") is True
    assert is_in_program("Calculer la dérivée de f") is False
    assert is_in_program("Utiliser le théorème de l'Hôpital") is False
    assert is_in_program("Calculer l'intégrale de x") is False
    assert is_in_program("Étudier la limite en 0") is False


# ---------------------------------------------------------------- validator
def test_validate_record_known_type():
    rec = {"record_type": "chapter", "title": "t", "semester": 1, "order_index": 1}
    assert validate_record(rec)["valid"] is True


def test_validate_record_unknown_type():
    assert validate_record({"record_type": "banana"})["valid"] is False


def test_rubric_total_check():
    good = {"total_points": 10.0, "criteria": [
        {"allocated_points": 4.0}, {"allocated_points": 6.0}]}
    assert check_rubric_total(good)["valid"] is True
    bad = {"total_points": 10.0, "criteria": [
        {"allocated_points": 4.0}, {"allocated_points": 5.0}]}
    assert check_rubric_total(bad)["valid"] is False
    assert check_rubric_total(bad)["reason"] == "POINTS_MISMATCH"
    none_c = {"total_points": 5.0, "criteria": []}
    assert check_rubric_total(none_c)["valid"] is False


# ---------------------------------------------------------------- rubric drafts
def test_rubric_draft_extraction():
    criteria = extract_rubric_candidates(
        "1) On pose l'égalité des coefficients. (2 pts)\n"
        "2) On résout le système. (3 pts)\n"
        "3) Conclusion sur le degré. (5 pts)", total_points=10.0)
    assert len(criteria) == 3
    assert criteria[0]["source"] == "IMPORTED_DRAFT"
    assert criteria[0]["applicability"] == "NARRATIVE"
    assert sum(c["allocated_points"] for c in criteria) == pytest.approx(10.0)


def test_rubric_draft_points_from_source_flag():
    criteria = extract_rubric_candidates("1) étape une (2 pts)\n2) étape deux", total_points=10.0)
    assert criteria[0]["points_from_source"] is True
    assert criteria[1]["points_from_source"] is False


# ---------------------------------------------------------------- hints
def test_hint_extraction_from_solution():
    out = extract_hints({}, "D'après la définition d'un polynôme. "
                            "On utilise la méthode des coefficients indéterminés. "
                            "On a P(0) = 5 donc c = 5.")
    assert 1 in out["levels_found"] or 2 in out["levels_found"]
    assert all(h["source"] == "EXTRACTED" for h in out["hints"])


def test_hint_extraction_empty_solution():
    out = extract_hints({}, "")
    assert out["hints"] == []
    assert out["needs_authoring"] == [1, 2, 3]
