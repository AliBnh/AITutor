"""Parameterized: input LaTeX -> expected canonical form."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "cleaner"))

import pytest
from latex_normalizer import normalize_latex, strip_delimiters
from text_cleaner import clean_text, fix_mojibake, clean_statement


@pytest.mark.parametrize("input_latex,expected", [
    (r"{1 \over 2}", r"\frac{1}{2}"),
    (r"{a+b \over c}", r"\frac{a+b}{c}"),
    (r"\mid x \mid", r"\left|x\right|"),
    (r"\mid x^2-1 \mid", r"\left|x^2-1\right|"),
    (r"$\frac{1}{2}$", r"$\frac{1}{2}$"),          # already canonical, unchanged
    (r"{x}^{2}", "x^{2}"),                           # brace collapse
    (r"{a}_{0}", "a_{0}"),
])
def test_normalize_latex(input_latex, expected):
    assert normalize_latex(input_latex) == expected


@pytest.mark.parametrize("wrapped,body", [
    ("$x+1$", "x+1"),
    (r"\[\frac{1}{2}\]", r"\frac{1}{2}"),
    ("plain", "plain"),
])
def test_strip_delimiters(wrapped, body):
    assert strip_delimiters(wrapped) == body


@pytest.mark.parametrize("dirty,clean", [
    ("Ã©", "é"),
    ("Ã ", "à"),
    ("cafÃ©", "café"),
    ("<b>gras</b>", "gras"),
    ("a&nbsp;b", "a b"),
    ("a  b   c", "a b c"),
])
def test_clean_text(dirty, clean):
    assert clean_text(dirty) == clean


def test_clean_statement_drops_prof_banner():
    s = "Prof/ATMANI NAJIB\n\nExercice 1 : résoudre dans ℝ l'équation suivante."
    out = clean_statement(s)
    assert "Prof/" not in out
    assert "Exercice 1" in out
