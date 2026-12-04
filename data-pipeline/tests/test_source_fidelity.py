from pathlib import Path
import sys

from bs4 import BeautifulSoup
import pytest

ROOT = Path(__file__).resolve().parents[1]
for folder in ("audit", "cleaner", "extractor", "structurer"):
    sys.path.insert(0, str(ROOT / folder))

from mathml_converter import mathml_to_latex
from pdf_extractor import classify_page, split_exercise_solution, split_individual_exercises
from polynomial_verifier import verify_quadratic
from text_cleaner import clean_text


def test_pdf_bounds_and_solution_markers():
    texts = ["Exercice1 : Énoncé A\nSuite sur la page suivante.\n",
             "Suite A\nSolution : calcul A\nExercice 2 : Énoncé B\nCorrection : calcul B\n"]
    pages = [
        {"page": number, "text": text, "classification": classify_page(text, 0)}
        for number, text in enumerate(texts, start=1)
    ]
    first, second = split_individual_exercises(pages)
    assert first["pages"] == [1, 2]
    assert "Suite A" in first["statement_text"]
    assert "Énoncé B" not in first["statement_text"]
    assert second["pages"] == [2]
    parts = split_exercise_solution([{"page": 2, "text": second["statement_text"],
                                     "classification": pages[1]["classification"]}])
    assert parts["statements"][0]["text"] == "Exercice 2 : Énoncé B"
    assert parts["solutions"][0]["text"] == "calcul B"


def test_preserves_inequality_and_half_open_interval():
    assert clean_text("<p>x < 2 et y > 3</p>") == "x < 2 et y > 3"
    math = BeautifulSoup(
        '<math><mfenced open="[" close=")"><mn>0</mn><mn>1</mn></mfenced></math>',
        "html.parser",
    ).math
    latex, _ = mathml_to_latex(math)[:2]
    assert latex == r"$\left[ 0 , 1 \right)$"


def test_source_quadratic_and_wrong_solution():
    # Alloschool element 98553, page 1, Exercice 2, verified against the rendered page.
    points = [("0", "5"), ("1", "5"), ("-2", "3")]
    assert verify_quadratic(points, ["-1/3", "1/3", "5"])
    assert not verify_quadratic(points, ["1/3", "-1/3", "5"])
    assert not verify_quadratic(points, ["0", "0", "5"])
    with pytest.raises(ValueError):
        verify_quadratic(points, ["x", "1/3", "5"])


def test_wrong_solution_is_excluded_then_corrected_version_is_visible():
    from dataclasses import replace
    from polynomial_publication_probe import QuadraticVersion, browse, eligible, retrieve

    bad = QuadraticVersion(
        exercise_id="chapter7-quadratic-interpolation", version=1,
        statement="Déterminer P de degré 2 tel que P(0)=P(1)=5 et P(-2)=3.",
        points=(("0", "5"), ("1", "5"), ("-2", "3")),
        coefficients=("1/3", "-1/3", "5"),
        rubric=(("Écrire P sous la forme ax²+bx+c et déterminer c", 1),
                ("Établir le système pour a et b", 1),
                ("Résoudre et donner le polynôme", 2)),
        total_points=4,
        source_locator="Alloschool element 98553, page 1, exercise 2",
    )
    key = bad.exercise_id
    current = {key: bad}
    assert browse(current) == []
    assert eligible(current, key) is None
    assert retrieve(current, [(key, 1)]) == []

    good = replace(bad, version=2, coefficients=("-1/3", "1/3", "5"))
    current[key] = good
    visible = eligible(current, key)
    assert visible == {"exercise_id": key, "version": 2, "statement": good.statement}
    assert retrieve(current, [(key, 1), (key, 2)]) == [visible]
    assert browse(current) == [visible]

    current[key] = replace(good, total_points=5)
    assert retrieve(current, [(key, 2)]) == []


def test_rendered_polynomial_transcription_is_bound_to_raw_bytes():
    import hashlib
    import json

    from mapper import map_pdf
    from sympy_checker import check_exercise

    digest = "f42323826835ca7aba10c7f5816f9984bfc1598cad94bd67bbc4718a1256c185"
    raw = ROOT / "raw" / "pdf" / digest[:2] / (digest + ".pdf")
    if not raw.is_file():
        pytest.skip("Requires the cached source PDF")
    assert hashlib.sha256(raw.read_bytes()).hexdigest() == digest
    records = map_pdf({"title": "Polynômes"}, raw, "https://www.alloschool.com/element/98553", [7])
    recovered = [r for r in records if r.get("extraction_version") == "pdf-transcription-1.0"]
    assert {r["locator"]["exercise_no"] for r in recovered} == set(range(1, 17))
    exercise = next(r for r in recovered if r["locator"]["exercise_no"] == 2)
    assert exercise["locator"]["exercise_no"] == 2
    snapshot = json.loads((ROOT / "curated" / "pdf_transcriptions.json")
                          .read_text(encoding="utf-8-sig"))[digest]["2"]
    assert exercise["solution_latex"] == snapshot["solution"]
    assert exercise["source_sha256"] == digest
    assert check_exercise(exercise)["sympy_parseable"] is True
    for record in recovered:
        outcome = check_exercise(record)
        assert outcome["applicability"] == "SYMBOLIC"
        assert outcome["sympy_parseable"] is True, (
            record["locator"], outcome,
        )



def test_reconstructed_polynomial_examples_correct_known_source_errors():
    from sympy import Poly, Rational, Symbol, expand

    x = Symbol("x")
    p = Poly(12*x**4 - 36*x**3 + 47*x**2 - 30*x + 7, x)
    q = Poly(2*x**2 - 3*x + 1, x)
    quotient, remainder = divmod(p, q)
    assert quotient.as_expr() == 6*x*x - 9*x + 7 and remainder.is_zero
    assert expand((x*x - 1)*(x*x + 2*x - 3)) == x**4 + 2*x**3 - 4*x*x - 2*x + 3
    assert expand((x - 1)*(x - 3)*(x + 2)) == x**3 - 2*x*x - 5*x + 6
    p14 = 2*x**3 + 3*x*x - 11*x - 6
    assert p14.subs(x, 2) == 0 and p14.subs(x, 1) == -12
    assert expand((x - 2)*(2*x + 1)*(x + 3)) == p14
    p16 = 2*x**4 - 9*x**3 + 14*x*x - 9*x + 2
    assert expand(x**4*p16.subs(x, 1/x)) == p16
    assert p16.subs(x, Rational(1, 2)) == 0
    assert expand((x - 2)*(2*x - 1)*(x - 1)**2) == p16


def test_dot_product_source_is_reconstructed_and_underdetermined_problem_quarantined():
    from mapper import map_pdf
    from sympy_checker import check_collection

    digest = "191c7fbd3ece4b816468ba5e539815553231a6bd9bf62fd5e114aff9748d5c20"
    raw = ROOT / "raw" / "pdf" / digest[:2] / (digest + ".pdf")
    if not raw.is_file():
        pytest.skip("Requires the cached dot product PDF")
    records = map_pdf({"title": "Produit scalaire"}, raw,
                      "https://www.alloschool.com/element/98639", [13])
    recovered = [r for r in records if r.get("extraction_version") == "pdf-transcription-1.0"]
    assert {r["locator"]["exercise_no"] for r in recovered} == set(range(1, 24)) - {21}
    assert any(r.get("reason") == "source_missing_geometric_hypothesis"
               and r.get("exercise_no") == 21 for r in records)
    assert check_collection(recovered)["per_chapter"][13]["rate_pct"] == 100


def test_number_sets_reconstruction_and_source_domain_quarantine():
    from mapper import map_pdf
    from sympy_checker import check_collection

    digest = "edbdbd064a11447c91581a5c534f0b27f2eb4490c6e2d1b3eb7289b048f48694"
    raw = ROOT / "raw" / "pdf" / digest[:2] / (digest + ".pdf")
    if not raw.is_file():
        pytest.skip("Requires the cached number sets PDF")
    records = map_pdf({"title": "Ensembles de nombres"}, raw,
                      "https://www.alloschool.com/element/98533", [1])
    recovered = [r for r in records if r.get("extraction_version") == "pdf-transcription-1.0"]
    assert {r["locator"]["exercise_no"] for r in recovered} == set(range(1, 17)) - {15}
    assert any(r.get("reason") == "source_insufficient_domain_hypotheses" for r in records)
    assert check_collection(recovered)["per_chapter"][1]["rate_pct"] == 100


def test_rendered_trig_source_equations_and_intervals_parse():
    from mapper import map_pdf
    from sympy_checker import check_collection

    digest = "f0f465c3189f2c9b7e01c0bdbce783850b7855e11489679955497df6ff5058ff"
    raw = ROOT / "raw" / "pdf" / digest[:2] / (digest + ".pdf")
    if not raw.is_file():
        pytest.skip("Requires the cached trigonometry PDF")
    records = map_pdf({"title": "Trigonométrie 2"}, raw,
                      "https://www.alloschool.com/element/98687", [10])
    recovered = [r for r in records if r.get("extraction_version") == "pdf-transcription-1.0"]
    assert {r["locator"]["exercise_no"] for r in recovered} == set(range(1, 16))
    assert check_collection(recovered)["per_chapter"][10]["rate_pct"] == 100


def test_reconstructed_source_numeric_corrections():
    from fractions import Fraction
    from sympy import Rational, cos, pi, sin, simplify, sqrt, tan

    assert 5*sqrt(2)/2 * 4 * cos(pi/4) == 10
    assert 15*sin(3*pi/4)/2 == 15*sqrt(2)/4
    assert 6**2 + 6**2 - 2*6**2*Rational(1, 3) == 48
    assert Fraction((-2)**3 * 8, 4**2) / (1024 * Fraction(-16)**-4) == -256
    assert simplify((3 + sqrt(11))**2 - (3 - sqrt(11))**2) == 12*sqrt(11)
    assert simplify((2 + sqrt(2)) * (2 - sqrt(2))) == 2
    assert 2 - sqrt(2) > 0
    assert tan(pi/6) == sqrt(3)/3
    assert all(sin(2*x-pi/3) == sin(pi/4-x) or
               simplify(sin(2*x-pi/3) - sin(pi/4-x)) == 0
               for x in (7*pi/36, 31*pi/36))

def test_rendered_systems_source_recovers_all_twelve_problems():
    from mapper import map_pdf
    from sympy_checker import check_collection

    digest = "477fa92138a2004befa0a72158ef04746d395c36d54424bd6e512089a202ffc2"
    raw = ROOT / "raw" / "pdf" / digest[:2] / (digest + ".pdf")
    if not raw.is_file():
        pytest.skip("Requires the cached systems PDF")
    records = map_pdf({"title": "Systèmes"}, raw,
                      "https://www.alloschool.com/element/98567", [8])
    recovered = [r for r in records if r.get("extraction_version") == "pdf-transcription-1.0"]
    assert {r["locator"]["exercise_no"] for r in recovered} == set(range(1, 13))
    assert check_collection(recovered)["per_chapter"][8]["rate_pct"] == 100


def test_rendered_statistics_source_has_all_thirteen_problems():
    from mapper import map_pdf
    from sympy_checker import check_collection

    digest = "d0b1a7c894241d220bbbe84b086f198b740100094ac125cf0049c322f5d6dc6e"
    raw = ROOT / "raw" / "pdf" / digest[:2] / (digest + ".pdf")
    if not raw.is_file():
        pytest.skip("Requires the cached statistics PDF")
    records = map_pdf({"title": "Statistiques"}, raw,
                      "https://www.alloschool.com/element/98721", [15])
    recovered = [r for r in records if r.get("extraction_version") == "pdf-transcription-1.0"]
    assert {r["locator"]["exercise_no"] for r in recovered} == set(range(1, 14))
    assert check_collection(recovered)["per_chapter"][15]["rate_pct"] == 100


@pytest.mark.parametrize("digest,chapter,resource,count", [
    ("85c5851019388accc2ea62545802435489870e39c98d6e8fab44dcdbd9a3159c", 2, "98477", 2),
    ("765813282584f97544dd0b484a351fd7f34d994e88dc2ee7d6e9d5c5886b6076", 2, "98521", 2),
    ("0797e8311b71a9894eefbe6a21357693695e584b3802086848ffd1aebd266aaa", 12, "77016", 2),
    ("5afbaf47131bf6940b3514e8a97152fb9a288d0e6cde6a82e01e0c858c98ca53", 12, "98503", 2),
])
def test_small_failed_source_groups_are_recovered(digest, chapter, resource, count):
    from mapper import map_pdf
    from sympy_checker import check_collection

    raw = ROOT / "raw" / "pdf" / digest[:2] / (digest + ".pdf")
    if not raw.is_file():
        pytest.skip("Requires the cached worksheet")
    records = map_pdf({"title": "Source"}, raw,
                      f"https://www.alloschool.com/element/{resource}", [chapter])
    recovered = [r for r in records if r.get("extraction_version") == "pdf-transcription-1.0"]
    assert len(recovered) == count
    assert check_collection(recovered)["per_chapter"][chapter]["rate_pct"] == 100


def test_repeated_number_sets_source_reuses_reviewed_content_at_its_own_locator():
    from mapper import map_pdf
    from sympy_checker import check_collection

    digest = "6a868cbe3b5b3138f5ba8b56b21beea8db52bbe2e86f0a9b13e70ca10dc5eb98"
    raw = ROOT / "raw" / "pdf" / digest[:2] / (digest + ".pdf")
    if not raw.is_file():
        pytest.skip("Requires the cached number sets course PDF")
    records = map_pdf({"title": "Ensembles de nombres — cours"}, raw,
                      "https://www.alloschool.com/element/98481", [1])
    recovered = [r for r in records if r.get("extraction_version") == "pdf-transcription-1.0"]
    assert {r["locator"]["exercise_no"] for r in recovered} == set(range(1, 12)) - {10}
    assert all(r["source_sha256"] == digest for r in recovered)
    assert check_collection(recovered)["per_chapter"][1]["rate_pct"] == 100


@pytest.mark.parametrize("digest,chapter,resource,count,narrative", [
    ("3f4e22a5cc908cd2b68d46cfd52eaaec591931932af8be0eadcadf995e9797a8", 6, "98617", 8, False),
    ("ce6d760a564542f08ebff74cacfcc627f4ed2ff697deabe915faa1c1c4009430", 5, "98541", 1, False),
    ("730866369ec67c41769e546cbc188a91bcd7c661c880bd305934fdc1e9106143", 3, "98595", 1, True),
])
def test_remaining_line_order_and_vector_examples(digest, chapter, resource, count, narrative):
    from mapper import map_pdf
    from sympy_checker import check_exercise

    raw = ROOT / "raw" / "pdf" / digest[:2] / (digest + ".pdf")
    if not raw.is_file():
        pytest.skip("Requires the cached worksheet")
    records = map_pdf({"title": "Source"}, raw,
                      f"https://www.alloschool.com/element/{resource}", [chapter])
    recovered = [r for r in records if r.get("extraction_version") == "pdf-transcription-1.0"]
    assert len(recovered) == count
    for exercise in recovered:
        result = check_exercise(exercise)
        if narrative:
            assert result["applicability"] == "NOT_APPLICABLE"
            assert "parallélogramme" in exercise["solution_latex"]
        else:
            assert result["sympy_parseable"] is True


def test_trig_ratios_source_recovers_bad_signs_and_checks_domain():
    from mapper import map_pdf
    from sympy_checker import check_collection

    digest = "b386d9550ef9a95ef93dabddf97d304d12f0325468d21d683934218e5c1aaf30"
    raw = ROOT / "raw" / "pdf" / digest[:2] / (digest + ".pdf")
    if not raw.is_file():
        pytest.skip("Requires the cached trigonometry worksheet")
    records = map_pdf({"title": "Trigonométrie"}, raw,
                      "https://www.alloschool.com/element/98709", [9])
    recovered = [r for r in records if r.get("extraction_version") == "pdf-transcription-1.0"]
    assert {r["locator"]["exercise_no"] for r in recovered} == {3, 5, 6, 8, 9, 10, 11, 12}
    assert check_collection(recovered)["per_chapter"][9]["rate_pct"] == 100


@pytest.mark.parametrize("digest,chapter,resource,ids", [
    ("6cbf743345c371e1f5e041b6b7b3ebe675236d6adb9b0700ab672663741b8dd3", 12, "98631", {2, 3}),
    ("74118f03ca19a98c324e36c5fab98c658566f1623dafad4e8133201a079d2a85", 2, "98519", {302}),
])
def test_repeated_source_exercises_keep_their_distinct_locators(digest, chapter, resource, ids):
    from mapper import map_pdf
    from sympy_checker import check_collection

    raw = ROOT / "raw" / "pdf" / digest[:2] / (digest + ".pdf")
    if not raw.is_file():
        pytest.skip("Requires the cached duplicate source")
    records = map_pdf({"title": "Source"}, raw,
                      f"https://www.alloschool.com/element/{resource}", [chapter])
    recovered = [r for r in records if r.get("extraction_version") == "pdf-transcription-1.0"]
    assert {r["locator"]["exercise_no"] for r in recovered} == ids
    assert check_collection(recovered)["per_chapter"][chapter]["rate_pct"] == 100


def test_trig_course_duplicates_are_recovered_without_reusing_wrong_page_locations():
    from mapper import map_pdf
    from sympy_checker import check_collection

    digest = "7b9bc95f7cb74f8ddbee2f02d470fe5f5236e753009a1ca5456ca46164cc24cc"
    raw = ROOT / "raw" / "pdf" / digest[:2] / (digest + ".pdf")
    if not raw.is_file():
        pytest.skip("Requires the cached trigonometry course")
    records = map_pdf({"title": "Trigonométrie"}, raw,
                      "https://www.alloschool.com/element/98705", [9])
    recovered = [r for r in records if r.get("extraction_version") == "pdf-transcription-1.0"]
    assert {r["locator"]["exercise_no"] for r in recovered} == {1, 2, 3, 4}
    assert check_collection(recovered)["per_chapter"][9]["rate_pct"] == 100


def test_function_source_preserves_domains_and_recovers_the_symbolic_subset():
    from mapper import map_pdf
    from sympy_checker import check_collection

    digest = "e998b2e7ea888a98ce7086b2752e051cd896447dc6300b5b81bab32e3697860e"
    raw = ROOT / "raw" / "pdf" / digest[:2] / (digest + ".pdf")
    if not raw.is_file():
        pytest.skip("Requires the cached functions worksheet")
    records = map_pdf({"title": "Fonctions"}, raw,
                      "https://www.alloschool.com/element/98655", [11])
    recovered = [r for r in records if r.get("extraction_version") == "pdf-transcription-1.0"]
    assert {r["locator"]["exercise_no"] for r in recovered} == {1,4,5,7,8,9,10,11,24,25,26}
    assert check_collection(recovered)["per_chapter"][11]["rate_pct"] == 100


def test_equations_and_half_planes_source_is_recovered():
    from mapper import map_pdf
    from sympy_checker import check_collection

    digest = "d1f9290c8b15b30288086d68f1c2ebabdb6941f949021e969079ca129af3e022"
    raw = ROOT / "raw" / "pdf" / digest[:2] / (digest + ".pdf")
    if not raw.is_file():
        pytest.skip("Requires the cached equations worksheet")
    records = map_pdf({"title": "Équations"}, raw,
                      "https://www.alloschool.com/element/98563", [8])
    recovered = [r for r in records if r.get("extraction_version") == "pdf-transcription-1.0"]
    assert {r["locator"]["exercise_no"] for r in recovered} == set(range(1,16))
    assert check_collection(recovered)["per_chapter"][8]["rate_pct"] == 100


def test_trig_equations_recover_symbolic_content_and_exclude_calculus():
    from mapper import map_pdf
    from sympy_checker import check_collection

    digest = "39d2d41e803fa10a8d8915c03613881ad56ede2a10c36015715a9c737b3a05ac"
    raw = ROOT / "raw" / "pdf" / digest[:2] / (digest + ".pdf")
    if not raw.is_file():
        pytest.skip("Requires the cached trigonometry worksheet")
    records = map_pdf({"title": "Trigonométrie"}, raw,
                      "https://www.alloschool.com/element/58128", [10])
    recovered = [r for r in records if r.get("extraction_version") == "pdf-transcription-1.0"]
    assert {r["locator"]["exercise_no"] for r in recovered} == {1, 2, 3, 5, 6, 8, 9, 10, 11, 13}
    assert check_collection(recovered)["per_chapter"][10]["rate_pct"] == 100
    quarantined = [r for r in records if r.get("reason") == "out_of_curriculum_calculus"]
    assert {r["exercise_no"] for r in quarantined} == set(range(18, 28))
