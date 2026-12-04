"""
Pydantic v2 import DTOs aligned with the domain model (workflow §0.4)
plus the HANDOFF.md provenance requirements:
  - origin: IMPORTED | PROFESSOR_CREATED | AI_GENERATED
  - source_url + acquisition timestamp for imported material
  - needs_review / needs_solution / needs_hint_authoring flags
  - per-criterion applicability (SYMBOLIC | NARRATIVE) per AUDIT 3A
"""
import sys
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Literal, Optional

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from pydantic import BaseModel, Field, HttpUrl


class DifficultyLevel(str, Enum):
    FOUNDATIONAL = "FOUNDATIONAL"
    INTERMEDIATE = "INTERMEDIATE"
    ADVANCED = "ADVANCED"
    EXAM_CHALLENGE = "EXAM_CHALLENGE"


class HintType(str, Enum):
    CONCEPT_CLUE = "CONCEPT_CLUE"          # level 1
    METHOD_HINT = "METHOD_HINT"            # level 2
    FIRST_STEP_START = "FIRST_STEP_START"  # level 3


class ExerciseOrigin(str, Enum):
    IMPORTED = "IMPORTED"
    PROFESSOR_CREATED = "PROFESSOR_CREATED"
    AI_GENERATED = "AI_GENERATED"


class CriterionApplicability(str, Enum):
    SYMBOLIC = "SYMBOLIC"
    NARRATIVE = "NARRATIVE"


class ScrapedChapter(BaseModel):
    title: str
    semester: Literal[1, 2]
    target_track: str = "TRONC_COMMUN_BIOF"
    order_index: int = Field(ge=1, le=15)
    record_type: str = "chapter"


class ScrapedSkill(BaseModel):
    code: str = Field(pattern=r"^[A-Z][A-Z0-9_]*$")
    name: str
    in_program: bool = True
    description: str = ""
    chapter_order_indices: list[int] = Field(min_length=1)
    record_type: str = "skill"


class ScrapedCourseSummary(BaseModel):
    skill_codes: list[str] = Field(min_length=1)
    concept_summary_latex: str = Field(min_length=10)
    key_theorems_latex: str = ""
    worked_examples_latex: str = ""
    last_updated_at: datetime
    record_type: str = "course_summary"
    source_url: str = ""
    origin: ExerciseOrigin = ExerciseOrigin.IMPORTED
    acquisition_timestamp: Optional[datetime] = None


class ScrapedExercise(BaseModel):
    skill_codes: list[str] = Field(min_length=1)
    title: str = Field(min_length=3)
    statement_latex: str = Field(min_length=10)
    solution_latex: str = Field(default="", min_length=0)
    difficulty: DifficultyLevel
    in_program: bool = True
    sympy_parseable: Optional[bool] = None      # set by sympy_checker
    needs_review: bool = False
    source_url: str
    origin: ExerciseOrigin = ExerciseOrigin.IMPORTED
    acquisition_timestamp: Optional[datetime] = None
    chapter_ids: list[int] = Field(default_factory=list)  # empty = cross-chapter (devoirs, etc.)
    language: str = "fr"
    needs_solution: bool = False                 # uncorrected sheet import
    needs_hint_authoring: bool = True            # no hint bank on source
    record_type: str = "exercise"
    # rubric fields (independently authored; IMPORTED criteria are draft-only)
    total_points: Optional[float] = None
    criteria: list["ScrapedRubricStep"] = Field(default_factory=list)


class ScrapedRubricStep(BaseModel):
    step_number: int = Field(ge=1)
    description: str = ""
    expected_result_latex: str = ""
    sympy_validation_rule: Optional[str] = None  # None => NARRATIVE criterion
    applicability: CriterionApplicability = CriterionApplicability.NARRATIVE
    allocated_points: float = Field(gt=0)
    source: Literal["IMPORTED_DRAFT", "PROFESSOR", "AI_DRAFT"] = "IMPORTED_DRAFT"


class ScrapedHint(BaseModel):
    step_order: int = Field(ge=1, le=3)
    hint_type: HintType
    content_latex: str = Field(min_length=3)
    source: Literal["EXTRACTED", "AUTHORED"] = "AUTHORED"
    record_type: str = "hint"


class ScrapedFigure(BaseModel):
    figure_id: str = Field(min_length=4)          # sha256 key
    source_url: str
    alt_text: str = ""
    required: bool = True
    slide_reference: Optional[str] = None
    page_reference: Optional[int] = None
    record_type: str = "figure"


ScrapedExercise.model_rebuild()


# Difficulty rules (§0.5) as constants shared with difficulty_tagger
DIFFICULTY_RULES = {
    "FOUNDATIONAL": "single definition/theorem, 1 step",
    "INTERMEDIATE": "2-4 steps, combines >= 2 concepts",
    "ADVANCED": "multi-step proof or multi-chapter synthesis",
    "EXAM_CHALLENGE": "extracted from devoir/exam papers",
}
