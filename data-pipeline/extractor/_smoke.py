import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, "extractor")
from mathml_converter import mathml_to_latex
from bs4 import BeautifulSoup
import fitz
from pathlib import Path

html = '<math xmlns="http://www.w3.org/1998/Math/MathML"><mfrac><mn>1</mn><mn>2</mn></mfrac></math>'
latex, w = mathml_to_latex(BeautifulSoup(html, "html.parser").select_one("math"))
print("frac:", latex, w)

html2 = "<math><msup><mi>x</mi><mn>2</mn></msup><mo>+</mo><mfrac><mn>1</mn><mn>2</mn></mfrac></math>"
latex2, w2 = mathml_to_latex(BeautifulSoup(html2, "html.parser").select_one("math"))
print("sup+frac:", latex2, w2)

from pdf_extractor import extract_pdf
pdfs = sorted(Path("raw/pdf").rglob("*.pdf"))
if pdfs:
    result = extract_pdf(pdfs[0])
    print("pdf:", pdfs[0].name[:20], "pages:", len(result["pages"]),
          "category:", result["inferred_category"])

from latex_detector import detect_latex
t = r"Soit $f(x) = x^2$ avec \\frac{1}{2} et \\begin{array}{c}a\\\\b\\end{array}"
print("latex detect:", detect_latex(t)["has_any_latex"], detect_latex(t)["inline_samples"])

from html_parser import parse_slide_document
from pathlib import Path
# test on a cached slide
ev = Path("discovery/evidence")
import hashlib
url = "https://www.alloschool.com/element/130074"
key = hashlib.sha256(url.encode()).hexdigest()[:20]
html_file = ev / f"{key}.html"
if html_file.exists():
    result = parse_slide_document(html_file.read_bytes(), url)
    print("slides:", result["stats"])
