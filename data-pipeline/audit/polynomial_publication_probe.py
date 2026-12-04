"""Narrow Chapter 7 publication proof. It has no live store credentials."""
from dataclasses import dataclass

from polynomial_verifier import verify_quadratic


@dataclass(frozen=True)
class QuadraticVersion:
    exercise_id: str
    version: int
    statement: str
    points: tuple[tuple[str, str], ...]
    coefficients: tuple[str, ...]
    rubric: tuple[tuple[str, int], ...]
    total_points: int
    source_locator: str


def passes_checks(candidate: QuadraticVersion) -> bool:
    try:
        return (
            bool(candidate.statement.strip())
            and bool(candidate.source_locator)
            and candidate.total_points > 0
            and bool(candidate.rubric)
            and all(label.strip() and type(points) is int and points > 0
                    for label, points in candidate.rubric)
            and sum(points for _, points in candidate.rubric) == candidate.total_points
            and verify_quadratic(candidate.points, candidate.coefficients)
        )
    except (TypeError, ValueError):
        return False


def eligible(current_versions, exercise_id, indexed_version=None):
    """Gate lookup and retrieval against the same current version."""
    candidate = current_versions.get(exercise_id)
    if candidate is None or (indexed_version is not None
                             and indexed_version != candidate.version):
        return None
    if not passes_checks(candidate):
        return None
    return {"exercise_id": candidate.exercise_id, "version": candidate.version,
            "statement": candidate.statement}


def browse(current_versions):
    return [item for key in current_versions
            if (item := eligible(current_versions, key)) is not None]


def retrieve(current_versions, hits):
    return [item for exercise_id, version in hits
            if type(version) is int
            and (item := eligible(current_versions, exercise_id, version)) is not None]

