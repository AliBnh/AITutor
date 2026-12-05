from uuid import uuid4
from pathlib import Path
import sys

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import tutor
from practice import Attempt


def test_working_rejects_blank_duplicate_and_reordered_lines():
    base = dict(attemptId=uuid4(), exerciseId=uuid4(), exerciseVersion=1)
    for steps in (
        [{"lineNumber": 1, "workingLatex": "  "}],
        [{"lineNumber": 2, "workingLatex": "x"}],
        [{"lineNumber": 1, "workingLatex": "x"}, {"lineNumber": 1, "workingLatex": "y"}],
    ):
        with pytest.raises(ValidationError):
            Attempt(**base, steps=steps)
    assert Attempt(**base, steps=[{"lineNumber": 1, "workingLatex": " x "}]).steps[0].workingLatex == "x"


@pytest.mark.parametrize("status", ["OUT_OF_PROGRAM", "INSUFFICIENT_CONTEXT"])
def test_retrieval_refusal_never_reaches_generator(monkeypatch, status):
    monkeypatch.setenv("AITUTOR_RAG_URL", "http://example.test")
    monkeypatch.setenv("AITUTOR_INTERNAL_KEY", "test")
    monkeypatch.setenv("GROQ_API_KEY", "test")
    addresses = []

    def request(url, *_):
        addresses.append(url)
        return {"status": status, "items": []}

    monkeypatch.setattr(tutor, "request_json", request)
    with pytest.raises(HTTPException):
        tutor.select_hint({"statement_latex": "Équation d’une droite", "skill": "CH6_LINE_PLANE"}, 1)
    assert addresses == ["http://example.test/internal/rag/retrieve"]


def test_private_context_is_never_sent(monkeypatch):
    def fail(*_):
        pytest.fail("network called with withheld data")

    monkeypatch.setattr(tutor, "request_json", fail)
    with pytest.raises(HTTPException, match="context_withheld"):
        tutor.retrieve_context({"exercise": {"statement_latex": "Mail: student@example.test"}})


@pytest.mark.parametrize("skill", sorted(tutor.CHAPTER_HINTS))
def test_every_chapter_has_three_distinct_scaffolds(skill):
    stages = [tutor.hint_options(skill, level) for level in (1, 2, 3)]
    assert len({options[0] for options in stages}) == 3
    assert all(len(options) == 2 and all(options) for options in stages)
