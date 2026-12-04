"""Parameterized: fixture HTML -> expected structured output."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "extractor"))

import pytest
from bs4 import BeautifulSoup
from html_parser import parse_slide_document, parse_landing_page
from mathml_converter import mathml_to_latex


SLIDE_FIXTURE = """
<html><body><div class="sld-marker">
  <div class="slde-content">
    <h3>I- Notion</h3>
    <p>Un polynôme s'écrit sous la forme :</p>
    <math xmlns="http://www.w3.org/1998/Math/MathML">
      <mi>P</mi><mo>(</mo><mi>x</mi><mo>)</mo><mo>=</mo>
      <msub><mi>a</mi><mn>0</mn></msub>
      <mo>+</mo><msub><mi>a</mi><mn>1</mn></msub><mi>x</mi>
    </math>
    <img src="/files/premium/maths/tc/s7/img1.jpg" alt="">
  </div>
  <div class="slde-content">
    <h3>6-1/ Exercice 1</h3>
    <p>Déterminer le degré du polynôme suivant :</p>
    <math><mi>Q</mi><mo>(</mo><mi>x</mi><mo>)</mo><mo>=</mo>
    <msup><mi>x</mi><mn>3</mn></msup><mo>-</mo><mn>2</mn><mi>x</mi></math>
  </div>
  <div class="slde-content">
    <h3>Solution</h3>
    <p>Le degré de Q est 3.</p>
  </div>
</div></body></html>
"""

LANDING_FIXTURE = """
<html><head><title>Les polynômes - Cours 1 - AlloSchool</title></head><body>
<a href="https://www.alloschool.com/assets/documents/course-434/les-polynomes-cours-1.pdf">Télécharger le document</a>
<iframe src="https://www.youtube.com/embed/abc?hd=1"></iframe>
</body></html>
"""


@pytest.mark.parametrize("mathml,expected_fragment", [
    ("<math><mfrac><mn>1</mn><mn>2</mn></mfrac></math>", r"\frac{1}{2}"),
    ("<math><msup><mi>x</mi><mn>2</mn></msup></math>", "{x}^{2}"),
    ("<math><msub><mi>a</mi><mn>0</mn></msub></math>", "{a}_{0}"),
    ("<math><mi>π</mi></math>", r"\pi"),
    ("<math><mo>≤</mo></math>", r"\leq"),
    ("<math><msqrt><mn>4</mn></msqrt></math>", r"\sqrt{4}"),
    ("<math><mfenced><mn>1</mn><mn>2</mn></mfenced></math>", r"\left("),
    ("<math><mtable><mtr><mtd><mn>1</mn></mtd></mtr></mtable></math>", r"\begin{array}"),
])
def test_mathml_to_latex(mathml, expected_fragment):
    soup = BeautifulSoup(mathml, "html.parser")
    latex, warnings = mathml_to_latex(soup.select_one("math"))
    assert expected_fragment in latex, f"{expected_fragment!r} not in {latex!r}"
    assert not any("unhandled" in w for w in warnings)


def test_slide_document_parse():
    result = parse_slide_document(SLIDE_FIXTURE.encode(), "https://example.com/element/1")
    assert result["stats"]["slides"] == 3
    assert result["stats"]["mathml"] == 2
    blocks = result["blocks"]
    assert blocks[0]["images"], "figure must be extracted"
    assert blocks[0]["images"][0]["url"].startswith("https://example.com/files/premium")
    assert blocks[1]["is_exercise_slide"] is True
    assert blocks[2]["is_solution_slide"] is True
    assert not blocks[0]["is_exercise_slide"]


def test_slide_math_converted():
    result = parse_slide_document(SLIDE_FIXTURE.encode(), "https://example.com/element/1")
    math0 = result["blocks"][0]["math"]
    assert math0 and math0[0]["success"]
    assert "a" in math0[0]["latex"]


def test_landing_page_parse():
    result = parse_landing_page(LANDING_FIXTURE.encode(), "https://example.com/element/1")
    assert result["title"].startswith("Les polynômes")
    assert any("assets/documents" in u for u in result["pdf_links"])
    assert any(e["src"] and "youtube" in e["src"] for e in result["embeds"])
    assert result["is_mathml_document"] is False


def test_text_and_formulas_remain_in_the_source_order():
    content = b"""<div class="sld-marker"><div class="slde-content">
    <p>Compare <math><mi>x</mi></math> to <math><mn>2</mn></math> before continuing.</p>
    </div></div>"""
    block = parse_slide_document(content, "https://example.com/")["blocks"][0]
    assert block["ordered_text"] == "Compare $x$ to $2$ before continuing."
