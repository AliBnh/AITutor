"""Same exercise twice -> rejected on second run; resumption keeps state."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "cleaner"))

from dedup import Deduplicator


def test_same_exercise_rejected():
    d = Deduplicator()
    first = d.check("rec-1", 7, "Résoudre dans R l'équation $x^2 - 5x + 6 = 0$")
    assert first["is_duplicate"] is False
    second = d.check("rec-2", 7, "Résoudre dans R l'équation $x^2 - 5x + 6 = 0$")
    assert second["is_duplicate"] is True
    assert second["duplicate_of"] == "rec-1"


def test_whitespace_normalized_before_digest():
    d = Deduplicator()
    d.check("rec-1", 7, "Résoudre  dans   R   l'équation $x^2 - 5x + 6 = 0$")
    dup = d.check("rec-2", 7, "Résoudre dans R l'équation $x^2 - 5x + 6 = 0$")
    assert dup["is_duplicate"] is True


def test_different_chapter_same_statement_not_duplicate():
    d = Deduplicator()
    d.check("rec-1", 7, "Résoudre l'équation $x + 1 = 2$")
    other = d.check("rec-2", 2, "Résoudre l'équation $x + 1 = 2$")
    assert other["is_duplicate"] is False


def test_different_statement_not_duplicate():
    d = Deduplicator()
    d.check("rec-1", 7, "Résoudre $x + 1 = 2$")
    other = d.check("rec-2", 7, "Résoudre $x + 2 = 3$")
    assert other["is_duplicate"] is False


def test_state_roundtrip(tmp_path):
    state_file = tmp_path / "dedup_state.json"
    d1 = Deduplicator(store_path=state_file)
    d1.check("rec-1", 7, "Factoriser $x^2 - 1$")
    d1.save()
    d2 = Deduplicator(store_path=state_file)
    dup = d2.check("rec-9", 7, "Factoriser $x^2 - 1$")
    assert dup["is_duplicate"] is True
    assert dup["duplicate_of"] == "rec-1"
    assert len(d2.groups) == 1
